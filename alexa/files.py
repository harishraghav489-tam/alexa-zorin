"""Trusted desktop boundary. Only the operator supplies the approved root."""

from pathlib import Path
import mimetypes
import stat
import subprocess


class FileManager:
    def __init__(self, approved_root: Path):
        if not approved_root.is_absolute():
            raise ValueError("The approved root must be absolute.")
        self.root = approved_root.resolve(strict=True)
        if self.root != approved_root or not self.root.is_dir():
            raise ValueError("Approve a canonical directory, not an alias.")

    def checked_stat(self, target: Path):
        # Reject out-of-scope inputs before asking the filesystem about them.
        if not target.is_relative_to(self.root) or ".." in target.parts:
            raise ValueError("Target must be inside the approved root.")
        # Check ancestors in order, including the root: never follow a link
        # just to discover whether its destination would have been permitted.
        for component in (*reversed(target.parents), target):
            info = component.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise ValueError("Symbolic links are not supported.")
        return info

    def _dispatch(self, target: Path, reveal: bool) -> Path:
        mode = self.checked_stat(target).st_mode
        if stat.S_ISDIR(mode):
            command = ["/usr/bin/xdg-open", str(target)]
        elif stat.S_ISREG(mode):
            command = ["/usr/bin/nautilus", "--select", str(target)]
            mime = mimetypes.guess_type(target.name)[0] or ""
            document = target.suffix.lower() in {
                ".pdf", ".txt", ".md", ".csv", ".log", ".rst", ".doc", ".docx", ".odt",
                ".xlsx", ".xls", ".ods", ".ppt", ".pptx", ".odp", ".epub",
            }
            if not reveal and not mode & 0o111 and (document or mime.startswith(("image/", "audio/", "video/"))):
                command = ["/usr/bin/gio", "open", str(target)]
        else:
            raise ValueError("Only regular files and directories are supported.")
        subprocess.run(command, check=True)
        return target

    def open(self, target: Path) -> Path:
        return self._dispatch(target, reveal=False)

    def reveal(self, target: Path) -> Path:
        return self._dispatch(target, reveal=True)
