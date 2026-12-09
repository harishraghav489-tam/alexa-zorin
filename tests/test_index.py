from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from alexa.files import FileManager
from alexa.index import MetadataIndex


class IndexTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "state")))
        self.root = base / "approved"
        self.folder = self.root / "Meeting notes"
        self.folder.mkdir(parents=True)
        self.file = self.folder / "Résumé (draft).pdf"
        self.file.write_bytes(b"private-content")
        self.index = MetadataIndex(FileManager(self.root))

    def test_metadata_and_literal_prefixes(self):
        self.assertEqual(self.index.scan(), 2)
        with closing(sqlite3.connect(self.index.database)) as db:
            row = db.execute("SELECT kind, size_bytes, modified_ns FROM entries WHERE name=?",
                             (self.file.name,)).fetchone()
        self.assertEqual(row, ("file", self.file.stat().st_size, self.file.stat().st_mtime_ns))
        self.assertEqual(list(self.index.search('"resum" (dra*', "file")), [self.file])
        self.assertEqual(list(self.index.search("meeting", "folder")), [self.folder])
        self.assertEqual(list(self.index.search("meeting", "file")), [])
        self.assertEqual(list(self.index.search("private-content")), [])
        self.assertEqual(list(self.index.search("draft OR absent")), [])
        with self.assertRaises(ValueError):
            list(self.index.search('"*'))

    def test_refresh_and_stale_results(self):
        self.index.scan()
        self.assertEqual(self.index.scan(), 2)
        self.assertEqual(list(self.index.search("draft")), [self.file])
        renamed = self.file.rename(self.folder / "Final.pdf")
        self.assertEqual(list(self.index.search("draft")), [])
        self.assertEqual(self.index.scan(), 2)
        self.assertEqual(list(self.index.search("final")), [renamed])
        self.assertEqual(list(self.index.search("draft")), [])
        renamed.unlink()
        self.assertEqual(self.index.scan(), 1)

    def test_scope_and_root_isolation(self):
        outside = self.root.parent / "Other"
        outside.mkdir()
        (outside / "Secret.pdf").touch()
        (self.root / "alias").symlink_to(outside)
        os.mkfifo(self.root / "pipe")
        self.assertEqual(self.index.scan(), 2)
        self.assertEqual(list(self.index.search("secret")), [])
        other = MetadataIndex(FileManager(outside))
        with self.assertRaisesRegex(ValueError, "index"):
            list(other.search("draft"))
        other.scan()
        self.assertEqual(list(other.search("draft")), [])
        self.folder.rename(outside / "moved")
        self.folder.symlink_to(outside / "moved")
        self.assertEqual(list(self.index.search("draft")), [])

    def test_failed_refresh_keeps_committed_snapshot(self):
        self.index.scan()
        with patch("alexa.index.os.scandir", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.index.scan()
        self.assertEqual(list(self.index.search("draft")), [self.file])

    def test_reject_home_and_self_indexing(self):
        with self.assertRaises(ValueError):
            MetadataIndex(FileManager(Path.home()))
        with patch.dict(os.environ, XDG_STATE_HOME=str(self.root)):
            with self.assertRaises(ValueError):
                MetadataIndex(FileManager(self.root))
