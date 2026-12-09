from importlib.util import find_spec
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch


@skipUnless(find_spec("openwakeword") and find_spec("PyQt6"), "requires the wake environment")
class WakeTests(TestCase):
    def setUp(self):
        import numpy as np
        from alexa.wake import PhraseDetector
        self.speech = Mock()
        factory = self.enterContext(patch("openwakeword.Model"))
        self.keyword = factory.return_value
        self.keyword.predict.return_value = {"alexa_v0.1": 0.95}
        self.detector = PhraseDetector(self.speech)
        self.block = np.zeros(1280, dtype=np.int16)

    def clip(self, words, frames):
        self.speech.recognizer.transcribe.return_value = ([SimpleNamespace(text=words)], None)
        return sum(self.detector.feed(self.block) for _ in range(frames))

    def test_debounce_and_rearm(self):
        self.assertEqual(self.clip("Hey, Alexa!", 18), 1)
        self.detector.reset()
        self.assertEqual(self.clip("Hey Alexa.", 5), 1)

    def test_negative_candidates_and_idle_cost(self):
        self.assertEqual(self.clip("Alexa", 5), 0)
        self.detector.reset()
        self.keyword.predict.return_value = {"alexa_v0.1": 0.01}
        self.assertEqual(self.clip("Hey Alexa", 100), 0)
        self.assertEqual(self.speech.recognizer.transcribe.call_count, 1)
        self.assertLessEqual(len(self.detector.history), 32)

    def test_one_activation_and_busy_gate(self):
        from alexa.desktop import LandingModel
        view = LandingModel()
        events = []
        view.awakened.connect(lambda: events.append("window"))
        view.armWake.connect(events.append)
        view.micRequested.connect(lambda: events.append("dictate"))
        view.onWake()
        view.onWake()
        self.assertEqual(events, ["window", False, "dictate"])
        view.finish("review", [])
        self.assertEqual(events[-1], True)
