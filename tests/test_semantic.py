import os
from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from alexa.files import FileManager
from alexa.index import MetadataIndex
from alexa.semantic import MAX_BYTES, MODEL, SemanticIndex, chunks, passages


class SemanticTests(unittest.TestCase):
    def test_chunk_offsets_and_overlap(self):
        text = "Original text. " * 100
        parts = list(chunks(text))
        self.assertEqual(parts[0][0], 0)
        self.assertEqual(parts[-1][0] + len(parts[-1][1]), len(text))
        for start, excerpt in parts:
            self.assertEqual(excerpt, text[start:start + 600])
        self.assertEqual(parts[0][1][-120:], parts[1][1][:120])
        self.assertEqual(list(chunks("  ")), [])

    def test_document_scope_and_supported_types(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "state")))
        root = base / "docs"
        root.mkdir()
        (root / "valid.MD").write_text("Tea is served at noon.")
        (root / "bad.txt").write_bytes(b"\xff")
        (root / "archive.zip").write_bytes(b"zip")
        (root / "big.txt").touch()
        os.truncate(root / "big.txt", MAX_BYTES + 1)
        outside = base / "external.txt"
        outside.write_text("external data")
        (root / "alias.txt").symlink_to(outside)
        index = MetadataIndex(FileManager(root))
        index.scan()
        [(ident, excerpt, metadata)] = passages(index)
        self.assertTrue(ident.endswith(":0"))
        self.assertEqual(bytes.fromhex(metadata["path_hex"]), b"valid.MD")
        self.assertEqual(excerpt, "Tea is served at noon.")

    @unittest.skipUnless(MODEL.is_dir() and find_spec("chromadb") and find_spec("sentence_transformers"),
                         "requires the provisioned local Phase 3 environment")
    def test_local_paraphrase_and_refresh(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "state")))
        root = base / "docs"
        root.mkdir()
        note = root / "Note A.md"
        note.write_text("Bicycles can be repaired at the workshop next to the station.")
        (root / "Note B.md").write_text("The cafeteria serves soup at midday.")
        kb = SemanticIndex(MetadataIndex(FileManager(root)))
        self.assertEqual(kb.build(), 2)
        question = "Where can I get my bike fixed?"
        answer = kb.search(question)[0]
        self.assertEqual(answer.path, note)
        self.assertEqual(answer.passage.text, note.read_text())
        note.write_text("The penguin exhibit closes on Monday.")
        self.assertFalse(any(result.path == note for result in kb.search(question)))
        self.assertEqual(kb.build(), 2)
        self.assertEqual(kb.search("When is the penguin exhibit closed?")[0].path, note)
