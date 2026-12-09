"""Reconcile approved-root snapshots after filesystem changes."""

from contextlib import contextmanager
import fcntl
import sys
from threading import Condition
import time

from watchdog.events import (
    DirCreatedEvent, DirDeletedEvent, DirModifiedEvent, DirMovedEvent,
    FileClosedEvent, FileCreatedEvent, FileDeletedEvent, FileModifiedEvent,
    FileMovedEvent, FileSystemEventHandler,
)
from watchdog.observers import Observer

from .semantic import SemanticIndex


MUTATIONS = [DirCreatedEvent, DirDeletedEvent, DirModifiedEvent, DirMovedEvent,
             FileClosedEvent, FileCreatedEvent, FileDeletedEvent, FileModifiedEvent, FileMovedEvent]


class Changes(FileSystemEventHandler):
    """One pending batch, including events received during a build."""

    def __init__(self, quiet=0.5, max_delay=3.0):
        self.quiet = quiet
        self.max_delay = max_delay
        self.condition = Condition()
        self.first = self.last = None

    def mark(self):
        with self.condition:
            self.last = time.monotonic()
            if self.first is None:
                self.first = self.last
            self.condition.notify()

    def on_any_event(self, event):
        if type(event) in MUTATIONS:
            self.mark()

    def take(self):
        with self.condition:
            if self.first is None:
                self.condition.wait(timeout=1)
            if self.first is None:
                return False
            while True:
                delay = min(self.first + self.max_delay, self.last + self.quiet) - time.monotonic()
                if delay <= 0:
                    self.first = self.last = None
                    return True
                self.condition.wait(timeout=delay)


@contextmanager
def watch_lock(index):
    with index.database.with_suffix(".watch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("A watcher already owns this approved root.") from error
        yield


def reconcile(kb, changes, check_root, *, ready=print, sleep=time.sleep):
    backoff = 1
    changes.mark()
    while True:
        check_root()
        if not changes.take():
            continue
        check_root()
        try:
            count = kb.build(reuse=True)
        except Exception as error:
            print(f"Refresh failed: {error}. Retrying in {backoff}s.", file=sys.stderr, flush=True)
            sleep(backoff)
            backoff = min(30, backoff * 2)
            changes.mark()
        else:
            backoff = 1
            ready(f"Indexed {count} passages.", flush=True)


def watch(index):
    root = index.files.root
    with watch_lock(index):
        original = index.files.checked_stat(root)
        kb = SemanticIndex(index)
        changes = Changes()
        observer = Observer()
        emitter_watch = observer.schedule(changes, str(root), recursive=True, event_filter=MUTATIONS)

        def check_root():
            current = index.files.checked_stat(root)
            if (original.st_dev, original.st_ino) != (current.st_dev, current.st_ino):
                raise ValueError("Approved root replaced. Restart with the intended directory.")
            if not observer.is_alive() or not any(e.is_alive() and e.watch == emitter_watch
                                                  for e in observer.emitters):
                raise RuntimeError("Filesystem observer stopped. Restart the watcher.")

        observer.start()
        try:
            print(f"Watching {root}", flush=True)
            reconcile(kb, changes, check_root)
        except KeyboardInterrupt:
            pass
        finally:
            observer.stop()
            observer.join()
