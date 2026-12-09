from pathlib import Path
import tempfile
import unittest

from alexa.files import FileManager
from alexa.retrieval import Passage, fuse


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = base / "approved"
        self.root.mkdir()
        self.files = FileManager(self.root)
        self.report = self.root / "report.txt"
        self.report.touch()

    def test_consensus_and_best_chunk_provenance(self):
        second = self.root / "other.txt"
        second.touch()
        best = Passage(self.report, "Original excerpt", "chunk-3")
        hits = [best, Passage(self.report, "Another excerpt", "chunk-4")]
        ranked = fuse(self.files, [second, second, self.report], hits)
        self.assertEqual([result.path for result in ranked], [self.report, second])
        self.assertEqual(ranked[0].passage, best)
        self.assertIsNone(ranked[1].passage)

    def test_scope_checked_before_limit(self):
        outside = self.root.parent / "private.txt"
        outside.touch()
        link = self.root / "alias"
        link.symlink_to(outside)
        hits = [Passage(path, "text", "1") for path in
                (outside, link, self.root / "gone", self.root, self.report)]
        self.assertEqual([r.path for r in fuse(self.files, [], hits, 1)], [self.report])
