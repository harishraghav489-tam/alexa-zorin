from importlib.util import find_spec
import unittest
from unittest.mock import Mock

from alexa.inference import Turn


@unittest.skipUnless(find_spec("PyQt6"), "requires the Alexa desktop environment")
class DesktopTests(unittest.TestCase):
    def test_fullscreen_and_greeting_are_local_controls(self):
        from alexa.desktop import Worker
        chat = Mock(paths=())
        chat.episodes.first_greeting.side_effect = [True, False, False]
        worker = Worker(chat)
        worker._speech = Mock()
        modes = []
        worker.displayMode.connect(modes.append)
        worker.voiceTurn("Open full screen.")
        worker.voiceTurn("Minimize Alexa!")
        self.assertEqual(modes, [True, False])
        self.assertIn("How is your day", worker.greeting())
        self.assertNotEqual(worker.greeting(), worker.greeting())
        chat.turn.assert_not_called()

    def test_submission_and_selection(self):
        from alexa.desktop import LandingModel
        view = LandingModel()
        requests = []
        view.requested.connect(requests.append)
        view.submit(" ")
        view.submit(" find reports ")
        view.submit("duplicate")
        self.assertEqual(requests, ["find reports"])
        self.assertTrue(view.busy)
        view.finish("results", ["/a", "/b"])
        self.assertFalse(view.busy)
        self.assertEqual(view.paths, ["/a", "/b"])
        view.openRow(2)
        view.openRow(1)
        self.assertEqual(requests, ["find reports", "open 2"])
        self.assertEqual(view.paths, ["/a", "/b"])

    def test_worker_binds_typed_paths_and_recovers_from_error(self):
        from alexa.desktop import LandingModel, Worker
        session = Mock(paths=("/real",))
        session.turn.side_effect = [Turn("other path in prose", "answer"), ValueError("offline")]
        view = LandingModel()
        worker = Worker(session)
        view.requested.connect(worker.run)
        worker.completed.connect(view.finish)
        view.submit("question")
        self.assertEqual(view.paths, ["/real"])
        self.assertEqual(view.message, "other path in prose")
        view.submit("again")
        self.assertEqual(view.paths, ["/real"])
        self.assertEqual(view.message, "offline")
        self.assertFalse(view.busy)
