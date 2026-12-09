from importlib.util import find_spec
from unittest import TestCase, skipUnless
from unittest.mock import Mock


@skipUnless(find_spec("watchdog"), "requires Watchdog")
class WatchTests(TestCase):
    def test_reuse_only_matching_chunk_versions(self):
        import numpy as np
        from alexa.semantic import SemanticIndex
        kb = object.__new__(SemanticIndex)
        kb.encode = Mock(return_value=[[2.0], [3.0]])
        previous = Mock()
        previous.get.return_value = {"ids": ["unchanged", "edited"],
                                     "metadatas": [{"version": "v1"}, {"version": "v1"}],
                                     "embeddings": np.array([[1.0], [1.5]])}
        result = kb._batch_embeddings(previous, ["unchanged", "edited", "new"],
                                      ["cached", "changed text", "new text"],
                                      [{"version": v} for v in ("v1", "v2", "v1")])
        kb.encode.assert_called_once_with(["changed text", "new text"])
        self.assertEqual(result, [[1.0], [2.0], [3.0]])

    def test_mutations_coalesce_but_snapshot_reads_are_ignored(self):
        from watchdog.events import FileOpenedEvent, FileClosedNoWriteEvent, FileMovedEvent, FileDeletedEvent
        from alexa.watcher import Changes
        changes = Changes(quiet=0, max_delay=0)
        changes.dispatch(FileOpenedEvent("a"))
        changes.dispatch(FileClosedNoWriteEvent("a"))
        self.assertIsNone(changes.first)
        changes.dispatch(FileMovedEvent("a", "b"))
        start = changes.first
        changes.dispatch(FileDeletedEvent("b"))
        self.assertEqual(start, changes.first)
        self.assertTrue(changes.take())
        self.assertIsNone(changes.first)

    def test_change_during_build_and_retry_without_new_event(self):
        from alexa.watcher import Changes, reconcile
        changes = Changes(quiet=0, max_delay=0)
        kb = Mock()
        def build(*, reuse):
            self.assertTrue(reuse)
            if kb.build.call_count == 1:
                changes.mark()
            if kb.build.call_count == 2:
                raise OSError("fixture changed during scan")
            return 2
        kb.build.side_effect = build
        ready = Mock(side_effect=[None, KeyboardInterrupt()])
        sleep = Mock()
        with self.assertRaises(KeyboardInterrupt):
            reconcile(kb, changes, lambda: None, ready=ready, sleep=sleep)
        self.assertEqual(kb.build.call_count, 3)
        sleep.assert_called_once_with(1)
