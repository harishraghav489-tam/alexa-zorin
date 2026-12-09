"""Session-wide search across explicitly approved indexes."""

import hashlib
from itertools import chain
import os


class Workspace:
    def __init__(self, indexes):
        self.indexes = tuple(indexes)
        roots = sorted(os.fsencode(index.files.root) for index in indexes)
        key = hashlib.sha256(b"\0".join(roots)).hexdigest()
        self.database = indexes[0].database.with_name(f"workspace-{key}.sqlite3")
        self.files = self
        self.root = indexes[0].files.root

    def owner(self, path):
        for index in self.indexes:
            if path.is_relative_to(index.files.root):
                return index.files
        raise ValueError("Path is outside the approved folders.")

    def checked_stat(self, path):
        return self.owner(path).checked_stat(path)

    def open(self, path):
        return self.owner(path).open(path)

    def reveal(self, path):
        return self.owner(path).reveal(path)

    def search(self, query, kind=None):
        seen = set()
        for path in chain.from_iterable(index.search(query, kind) for index in self.indexes):
            if path not in seen:
                seen.add(path)
                yield path
