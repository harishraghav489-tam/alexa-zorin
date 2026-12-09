import unittest
from pathlib import Path
from unittest.mock import patch

from alexa.document import discuss, evidence


class DocumentQuestionTests(unittest.TestCase):
    def test_targeted_evidence_not_overview(self):
        pages = ["The program tracks project milestones."] * 20
        pages[6] = "Pressure drops because the bypass valve diverts excess water."
        with patch("alexa.document._encoder", return_value=None):
            hits = evidence("\f".join(pages), "Why does pressure drop at the bypass?", [])
        self.assertEqual(hits[0], (7, pages[6]))
        self.assertEqual(evidence("\f".join(pages), "Explain page 7", []), [(7, pages[6])])

    @patch("alexa.document.read_document", return_value="Heading\fRun at 42 RPM.")
    @patch("alexa.document.infer")
    def test_citation_and_abstention(self, model, read):
        path = Path("/fixture/manual.pdf")
        model.return_value = {"answer": "42 RPM.", "sources": [2]}
        self.assertIn("(p. 2)", discuss(None, path, "What speed?", []).text)
        model.return_value = {"answer": "A made-up speed.", "sources": []}
        self.assertIn("couldn't find support", discuss(None, path, "What other speed?", []).text)
        model.return_value = {"answer": "42 RPM.", "sources": [7]}
        with self.assertRaisesRegex(ValueError, "citation"):
            discuss(None, path, "What speed?", [])
