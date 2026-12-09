import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from alexa.files import FileManager
from alexa.index import MetadataIndex
from alexa.memory import Conversation, Episodes


class MemoryTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "state")))
        self.root = base / "docs"
        self.root.mkdir()
        self.index = MetadataIndex(FileManager(self.root))
        for name in ("note a.txt", "note b.txt"):
            (self.root / name).write_text(f"Contents of {name}.")
        self.index.scan()
        self.chat = Conversation(self.index)
        self.infer = self.enterContext(patch("alexa.inference.infer",
                                              return_value={"action": "search", "query": "note"}))

    def test_order_ambiguity_and_retry(self):
        result = self.chat.respond("find notes").splitlines()
        self.assertEqual(len(result), 2)
        with patch.object(self.index.files, "open") as launch:
            self.chat.respond("open it")
            self.chat.respond("open 9")
            launch.assert_not_called()
            self.assertIn("is ready", self.chat.respond("open the second one"))
            self.assertEqual(self.chat.document, Path(result[1]))
            launch.assert_called_once_with(Path(result[1]))
        self.infer.assert_called_once()

    def test_sessions_and_persisted_history(self):
        self.chat.respond("find notes")
        fresh = Conversation(self.index)
        self.assertIn("No such result", fresh.respond("show 1"))
        history = Episodes(self.index).recent()
        self.assertEqual([item["action"] for item in history], ["reference-error", "search"])
        self.assertNotEqual(history[0]["session"], history[1]["session"])
        self.assertEqual(history[1]["instruction"], "find notes")
        other = self.root.parent / "other"
        other.mkdir()
        self.assertEqual(Episodes(MetadataIndex(FileManager(other))).recent(), [])

    def test_daily_greeting_survives_restart(self):
        episodes = self.chat.episodes
        self.assertTrue(episodes.first_greeting("2026-12-09"))
        self.assertFalse(Episodes(self.index).first_greeting("2026-12-09"))
        self.assertTrue(episodes.first_greeting("2026-12-10"))

    def test_stale_result_does_not_launch(self):
        first = Path(self.chat.respond("find notes").splitlines()[0])
        first.unlink()
        first.symlink_to(self.root.parent)
        with patch("alexa.files.subprocess.run") as launch, self.assertRaises(ValueError):
            self.chat.respond("open first")
        launch.assert_not_called()

    def test_document_followup_uses_opened_source_and_rechecks_scope(self):
        from alexa.workspace import Workspace
        other = self.root.parent / "more"
        other.mkdir()
        target = other / "Aurora.md"
        target.write_text("Project Aurora studies tidal energy.")
        added = MetadataIndex(FileManager(other))
        added.scan()
        chat = Conversation(Workspace([self.index, added]))
        with patch("alexa.files.subprocess.run"):
            self.assertIn("is ready", chat.respond("Open aurora."))
        with patch("alexa.document.infer", return_value={"answer": "Tidal energy.", "sources": [1]}) as answer:
            self.assertIn(str(target), chat.respond("What is the file about?"))
            self.assertIn("tidal energy", str(answer.call_args))
            self.assertNotIn("Contents of note", str(answer.call_args))
            self.assertIn("Tidal energy", chat.respond("And what are its contents?"))
            self.assertTrue(answer.call_args.args[1]["previous_dialogue"])
            target.unlink()
            target.symlink_to(self.root.parent / "private")
            self.assertIn("couldn't answer", chat.respond("What does it say?"))
            self.assertEqual(answer.call_count, 2)

    def test_open_by_pdf_keyword(self):
        from alexa.inference import open_named
        pdf = self.root / "Annual Aurora Field Observations 2025.pdf"
        pdf.touch()
        (self.root / "Aurora.txt").touch()
        self.index.scan()
        with patch("alexa.files.subprocess.run") as open_app:
            self.assertEqual(open_named(self.index, "aurora PDF").paths, (pdf,))
            open_app.assert_called_once()
            (self.root / "Second Aurora Report.pdf").touch()
            self.index.scan()
            ambiguous = open_named(self.index, "aurora pdf")
            self.assertEqual(ambiguous.action, "clarify")
            self.assertEqual(len(ambiguous.paths), 2)
            open_app.assert_called_once()
