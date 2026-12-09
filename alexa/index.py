"""Local metadata snapshots; document contents are never opened."""

from contextlib import closing
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import stat

from .files import FileManager


class MetadataIndex:
    def __init__(self, files: FileManager):
        self.files = files
        if Path.home().is_relative_to(files.root):
            raise ValueError("Approve a narrower directory than your home or its ancestors.")
        state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        if not state.is_absolute():
            raise ValueError("XDG_STATE_HOME must be absolute.")
        storage = state.resolve() / "alexa-zorin"
        if storage.is_relative_to(files.root) or files.root.is_relative_to(storage):
            raise ValueError("Keep the approved tree separate from Alexa's index storage.")
        storage.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = storage.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Index storage must be a private, user-owned directory.")
        key = hashlib.sha256(os.fsencode(files.root)).hexdigest()
        self.database = storage / f"{key}.sqlite3"

    def _entries(self):
        pending = [self.files.root]
        while pending:
            folder = pending.pop()
            self.files.checked_stat(folder)
            with os.scandir(folder) as children:
                for child in children:
                    info = child.stat(follow_symlinks=False)
                    path = Path(child.path)
                    if stat.S_ISDIR(info.st_mode):
                        kind = "folder"
                        pending.append(path)
                    elif stat.S_ISREG(info.st_mode):
                        kind = "file"
                    else:
                        continue
                    # Keep raw Linux filename bytes for exact path round trips.
                    raw = os.fsencode(path.relative_to(self.files.root))
                    name = os.fsencode(child.name).decode("utf-8", errors="replace")
                    yield name, raw, kind, info.st_size, info.st_mtime_ns

    def scan(self) -> int:
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS entries USING fts5(
                name, relative_path UNINDEXED, kind UNINDEXED,
                size_bytes UNINDEXED, modified_ns UNINDEXED)""")
            db.execute("DELETE FROM entries")
            db.executemany("INSERT INTO entries VALUES (?, ?, ?, ?, ?)", self._entries())
            return db.execute("SELECT count(*) FROM entries").fetchone()[0]

    def documents(self):
        """Names only, from the last committed metadata scan."""
        with closing(sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)) as db:
            for (raw,) in db.execute("SELECT relative_path FROM entries WHERE kind='file'"):
                yield self.files.root / os.fsdecode(raw)

    def search(self, query: str, kind: str | None = None):
        # Construct quoted prefix terms, never interpret user input as FTS syntax.
        tokens = re.findall(r"[^\W_]+", query)
        if not tokens:
            raise ValueError("Search needs at least one letter or number.")
        match = " AND ".join(f'"{token}"*' for token in tokens)
        if not self.database.exists():
            raise ValueError("No index for this root. Run 'index' first.")
        sql = """SELECT relative_path, kind FROM entries WHERE entries MATCH ?
                 AND (? IS NULL OR kind = ?) ORDER BY rank, relative_path"""
        with closing(sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)) as db:
            for raw, indexed_kind in db.execute(sql, (match, kind, kind)):
                path = self.files.root / os.fsdecode(raw)
                try:
                    mode = self.files.checked_stat(path).st_mode
                except (OSError, ValueError):
                    continue
                if ((indexed_kind == "folder" and stat.S_ISDIR(mode))
                        or (indexed_kind == "file" and stat.S_ISREG(mode))):
                    yield path
