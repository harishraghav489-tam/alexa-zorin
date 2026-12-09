import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from alexa.files import FileManager


class FileManagerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.root = self.base / "allowed"
        self.root.mkdir()
        self.manager = FileManager(self.root)
        launcher = patch("alexa.files.subprocess.run")
        self.run_app = launcher.start()
        self.addCleanup(launcher.stop)

    def test_open_root(self):
        self.assertEqual(self.manager.open(self.root), self.root)
        self.run_app.assert_called_once_with(["/usr/bin/xdg-open", str(self.root)], check=True)

    def test_reveal_literal_filename(self):
        target = self.root / "-notes $(date); ü.txt"
        target.touch()
        self.assertEqual(self.manager.reveal(target), target)
        self.run_app.assert_called_once_with(["/usr/bin/nautilus", "--select", str(target)], check=True)

    def test_default_media_apps_and_launcher_exclusion(self):
        for name in ("song.mp3", "video.mp4", "photo.png", "notes.pdf"):
            path = self.root / name
            path.touch()
            self.manager.open(path)
            self.run_app.assert_called_with(["/usr/bin/gio", "open", str(path)], check=True)
        for name in ("launcher.desktop", "program.sh"):
            path = self.root / name
            path.touch()
            self.manager.open(path)
            self.run_app.assert_called_with(["/usr/bin/nautilus", "--select", str(path)], check=True)

    def test_reject_unapproved_and_special_targets(self):
        sibling = self.base / "allowed2"
        sibling.mkdir()
        link = self.root / "link"
        link.symlink_to(sibling)
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        for target in (sibling, self.root / ".." / sibling.name, Path("relative"),
                       link, link / "child", fifo, self.root / "missing"):
            with self.subTest(target=target), self.assertRaises((ValueError, OSError)):
                self.manager.open(target)
        self.run_app.assert_not_called()

    def test_replaced_root(self):
        self.root.rmdir()
        self.root.symlink_to(self.base)
        with self.assertRaises(ValueError):
            self.manager.open(self.root)
        self.run_app.assert_not_called()

    def test_invalid_approval(self):
        file = self.base / "document"
        file.touch()
        for root in (file, Path("."), self.base / "absent"):
            with self.subTest(root=root), self.assertRaises((ValueError, OSError)):
                FileManager(root)

    def test_failed_dispatch(self):
        self.run_app.side_effect = subprocess.CalledProcessError(1, "xdg-open")
        with self.assertRaises(subprocess.CalledProcessError):
            self.manager.open(self.root)
