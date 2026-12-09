import tempfile
import unittest
from pathlib import Path
from alexa.explorer import Explorer


class ExplorerTests(unittest.TestCase):
    def test_live_search_across_roots_with_overlap_and_rename(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "work"
            first.mkdir()
            a = first / "Report 1.txt"
            b = root / "Report 2.txt"
            a.touch()
            b.touch()
            explorer = object.__new__(Explorer)
            explorer.starts = [first, root]
            self.assertEqual(list(explorer.search("report", "file")), [a, b])
            b.rename(root / "final.txt")
            self.assertEqual(list(explorer.search("report")), [a])
