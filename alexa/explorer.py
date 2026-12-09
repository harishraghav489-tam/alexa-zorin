"""Live filename search across locations visible to the logged-in desktop user."""

from pathlib import Path
import os
import re
import subprocess

from .files import FileManager
from .index import MetadataIndex
from .workspace import Workspace


def literal_glob(text):
    return "".join("\\" + c if c in "\\*?[]" else c for c in text)


class Explorer(Workspace):
    def __init__(self, project):
        # Reuse this project's semantic memory; explorer search itself needs no global index.
        base = MetadataIndex(FileManager(project))
        super().__init__([base])
        self.database = base.database.with_name("explorer.sqlite3")
        self.files = FileManager(Path("/"))
        self.root = self.files.root
        self.starts = [Path.home(), Path("/media"), Path("/mnt"),
                       Path(f"/run/user/{os.getuid()}/gvfs"), self.root]

    def search(self, query, kind=None):
        terms = re.findall(r"[^\W_]+", query)
        if not terms:
            raise ValueError("Search needs at least one letter or number.")
        skipped = [Path("/proc"), Path("/sys"), Path("/dev"), Path("/run")]
        visited = []
        for start in self.starts:
            if not start.is_dir() or start.is_symlink():
                continue
            command = ["/usr/bin/find", str(start)]
            excluded = [p for p in skipped + visited if p.is_relative_to(start) and p != start]
            if excluded:
                command.append("(")
                for i, path in enumerate(excluded):
                    if i:
                        command.append("-o")
                    command.extend(["-path", literal_glob(str(path))])
                command.extend([")", "-prune", "-o"])
            if kind:
                command.extend(["-type", "d" if kind == "folder" else "f"])
            else:
                command.extend(["(", "-type", "f", "-o", "-type", "d", ")"])
            for term in terms:
                command.extend(["-iname", "*" + literal_glob(term) + "*"])
            command.extend(["-readable", "-print0"])
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
                try:
                    remainder = b""
                    while block := proc.stdout.read1(65536):
                        names = (remainder + block).split(b"\0")
                        remainder = names.pop()
                        for name in names:
                            yield Path(os.fsdecode(name))
                finally:
                    if proc.poll() is None:
                        proc.terminate()
            visited.append(start)
