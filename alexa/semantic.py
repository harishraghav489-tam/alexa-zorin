"""Local text ingestion and extractive retrieval with an Alexa-owned Chroma store."""

from contextlib import contextmanager
import fcntl
from itertools import islice
import os
from pathlib import Path
import stat

from .index import MetadataIndex
from .retrieval import Passage, fuse


MODEL = Path.home() / ".local/share/alexa-zorin/models/minilm-c9745ed"
MODEL_REVISION = "sentence-transformers/all-MiniLM-L6-v2@c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
MAX_BYTES = 2 * 1024 * 1024


def chunks(text: str):
    """Overlapping character windows; offsets identify verbatim citations."""
    for start in range(0, len(text), 480):
        excerpt = text[start:start + 600]
        if excerpt.strip():
            yield start, excerpt
        if start + 600 >= len(text):
            break


def version(info):
    return f"{info.st_dev}:{info.st_ino}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"


def passages(index: MetadataIndex):
    for path in index.documents():
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        info = index.files.checked_stat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            continue
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
            if version(os.fstat(stream.fileno())) != version(info):
                raise ValueError(f"Changed while indexing: {path}. Retry the scan.")
        if len(raw) > MAX_BYTES or b"\0" in raw:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        relative = os.fsencode(path.relative_to(index.files.root)).hex()
        for offset, excerpt in chunks(text):
            yield f"{relative}:{offset}", excerpt, {"path_hex": relative, "version": version(info)}


class SemanticIndex:
    def __init__(self, index: MetadataIndex):
        self.index = index
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["ANONYMIZED_TELEMETRY"] = "False"
        try:
            import chromadb
            import torch
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ValueError("Use the Alexa environment: ~/.local/share/alexa-zorin/venv/bin/python") from exc
        if not MODEL.is_dir():
            raise ValueError(f"Local embedding model is missing: {MODEL}")
        torch.set_num_threads(min(4, torch.get_num_threads()))
        self.encoder = SentenceTransformer(str(MODEL), device="cpu", local_files_only=True)
        self.storage = index.database.with_suffix(".chroma")
        self.storage.mkdir(exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.storage))

    def encode(self, texts):
        return self.encoder.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()

    @contextmanager
    def locked(self, mode):
        with (self.storage / "index.lock").open("a") as lock:
            fcntl.flock(lock, mode)
            yield

    def _batch_embeddings(self, previous, ids, texts, metadata):
        if previous is None:
            return self.encode(list(texts))
        stored = previous.get(ids=list(ids), include=["embeddings", "metadatas"])
        cached = {key: (meta["version"], vector) for key, meta, vector in
                  zip(stored["ids"], stored["metadatas"], stored["embeddings"])}
        vectors = [None] * len(ids)
        missing = []
        for i, key in enumerate(ids):
            if key in cached and cached[key][0] == metadata[i]["version"]:
                vectors[i] = cached[key][1].tolist()
            else:
                missing.append(i)
        if missing:
            for i, vector in zip(missing, self.encode([texts[i] for i in missing])):
                vectors[i] = vector
        return vectors

    def build(self, *, reuse=False):
        # Alternate collections so a failed embedding job cannot publish half a scan.
        with self.locked(fcntl.LOCK_EX):
            self.index.scan()
            pointer = self.storage / "active"
            old = pointer.read_text() if pointer.exists() else None
            previous = None
            if reuse and old:
                candidate = self.client.get_collection(old, embedding_function=None)
                if candidate.metadata.get("model") == MODEL_REVISION and candidate.metadata.get("dimensions") == 384:
                    previous = candidate
            new = "passages_b" if old == "passages_a" else "passages_a"
            if new in [collection.name for collection in self.client.list_collections()]:
                self.client.delete_collection(new)
            collection = self.client.create_collection(new, embedding_function=None, metadata={
                "hnsw:space": "cosine", "model": MODEL_REVISION, "dimensions": 384})
            source = passages(self.index)
            while batch := list(islice(source, 32)):
                ids, texts, metadata = zip(*batch)
                collection.add(ids=list(ids), documents=list(texts), metadatas=list(metadata),
                               embeddings=self._batch_embeddings(previous, ids, texts, metadata))
            count = collection.count()
            staging = pointer.with_suffix(".tmp")
            staging.write_text(new)
            staging.replace(pointer)
            if old:
                self.client.delete_collection(old)
            return count

    def search(self, query):
        with self.locked(fcntl.LOCK_SH):
            pointer = self.storage / "active"
            if not pointer.exists():
                raise ValueError("Run semantic-index for this root first.")
            collection = self.client.get_collection(pointer.read_text(), embedding_function=None)
            if (collection.metadata.get("model") != MODEL_REVISION or
                    collection.metadata.get("dimensions") != self.encoder.get_sentence_embedding_dimension()):
                raise ValueError("Embedding model mismatch. Rebuild the Alexa semantic index.")
            hits = []
            if count := collection.count():
                rows = collection.query(query_embeddings=self.encode([query]), n_results=min(count, 50))
                for ident, text, metadata, distance in zip(rows["ids"][0], rows["documents"][0],
                                                          rows["metadatas"][0], rows["distances"][0]):
                    if distance > 0.70:
                        continue
                    path = self.index.files.root / os.fsdecode(bytes.fromhex(metadata["path_hex"]))
                    try:
                        current = self.index.files.checked_stat(path)
                    except (ValueError, OSError):
                        continue
                    if version(current) == metadata["version"]:
                        hits.append(Passage(path, text, ident))
            return fuse(self.index.files, self.index.search(query, "file"), hits)
