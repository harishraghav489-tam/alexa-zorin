"""Combine filename matches with ranked passages from an approved KB."""

from dataclasses import dataclass
from pathlib import Path
import stat
from typing import Iterable

from .files import FileManager


@dataclass(frozen=True)
class Passage:
    path: Path
    text: str
    chunk_id: str


@dataclass(frozen=True)
class Result:
    path: Path
    passage: Passage | None


def fuse(files: FileManager, lexical: Iterable[Path], semantic: Iterable[Passage],
         limit: int = 10) -> list[Result]:
    """Reciprocal rank fusion at file level, preserving the top source passage."""
    if limit < 1:
        raise ValueError("Result limit must be positive.")
    evidence: dict[Path, Passage] = {}
    scores: dict[Path, float] = {}
    for passage in semantic:
        if passage.text.strip() and passage.chunk_id:
            evidence.setdefault(passage.path, passage)

    for ranking in (lexical, evidence):
        seen = set()
        for path in ranking:
            if path in seen:
                continue
            try:
                mode = files.checked_stat(path).st_mode
            except (ValueError, OSError):
                continue
            if not stat.S_ISREG(mode):
                continue
            seen.add(path)
            scores[path] = scores.get(path, 0.0) + 1 / (60 + len(seen))

    ordered = sorted(scores, key=lambda path: (-scores[path], path))
    return [Result(path, evidence.get(path)) for path in ordered[:limit]]
