from importlib.util import find_spec
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch


@skipUnless(find_spec("numpy"), "requires speech dependencies")
class BoundaryTests(TestCase):
    def test_preroll_pause_and_endpoint(self):
        from alexa.speech import Utterance
        vad = Utterance()
        for probability in [0] * 12 + [0.9] * 5 + [0] * 12 + [0.8] * 2 + [0] * 24:
            self.assertFalse(vad.add([probability], probability))
        self.assertTrue(vad.add([0], 0))
        self.assertEqual(len(vad.audio()), 8 + 5 + 12 + 2 + 25)

    def test_silence_or_click_is_not_a_command(self):
        from alexa.speech import Utterance
        vad = Utterance()
        for probability in [0.95] + [0] * 35:
            self.assertFalse(vad.add([probability], probability))
        with self.assertRaisesRegex(ValueError, "No speech"):
            vad.audio()


@skipUnless(find_spec("PyQt6") and find_spec("numpy"), "requires desktop and speech environment")
class VoiceTests(TestCase):
    def test_ack_before_capture_and_transcript_without_dispatch(self):
        from alexa.desktop import Worker
        conversation = Mock(paths=())
        worker = Worker(conversation)
        speech = Mock()
        events = []
        speech.speak.side_effect = lambda text: events.append(text)
        speech.transcribe.return_value = "find notes"
        worker.transcript.connect(events.append)
        with patch.object(worker, "speech", return_value=speech), patch(
                "alexa.speech.capture", side_effect=lambda cancelled: events.append("capture")):
            worker.dictate()
        self.assertIn("Raghav", events[0])
        self.assertEqual(events[1:], ["capture", "find notes"])
        conversation.turn.assert_not_called()

    def test_busy_gate_and_capture_error(self):
        from alexa.desktop import LandingModel, Worker
        view = LandingModel()
        requests = []
        view.micRequested.connect(lambda: requests.append("mic"))
        view.voiceRequested.connect(requests.append)
        view.submitVoice("find notes")
        view.dictate()
        self.assertEqual(requests, ["find notes"])
        worker = Worker(Mock(paths=()))
        worker.completed.connect(view.finish)
        with patch.object(worker, "speech", side_effect=OSError("unavailable")):
            worker.dictate()
        self.assertFalse(view.busy)
        self.assertIn("unavailable", view.message)
        view.dictate()
        self.assertEqual(requests, ["find notes", "mic"])
