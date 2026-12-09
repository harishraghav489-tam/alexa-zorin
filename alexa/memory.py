"""Volatile reference resolution and root-scoped local interaction history."""

from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import stat
import uuid
import mimetypes

from .index import MetadataIndex
from .inference import Turn, open_named, route
from .document import READ_ERRORS, discuss, read_document


class Episodes:
    def __init__(self, index: MetadataIndex):
        self.database = index.database.with_suffix(".episodes.sqlite3")
        with closing(sqlite3.connect(self.database)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS episodes (
                id INTEGER PRIMARY KEY, time_utc TEXT DEFAULT CURRENT_TIMESTAMP,
                session TEXT NOT NULL, event TEXT NOT NULL)""")

    def record(self, session, instruction, turn):
        event = json.dumps({"instruction": instruction, "action": turn.action,
                            "paths": [str(path) for path in turn.paths]})
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO episodes(session,event) VALUES (?,?)", (session, event))

    def recent(self):
        with closing(sqlite3.connect(self.database)) as db:
            rows = db.execute("SELECT time_utc,session,event FROM episodes ORDER BY id DESC LIMIT 20")
            return [dict(time_utc=time, session=session, **json.loads(event))
                    for time, session, event in rows]

    def first_greeting(self, day):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS greeting_days (day TEXT PRIMARY KEY)")
            return db.execute("INSERT OR IGNORE INTO greeting_days VALUES (?)", (day,)).rowcount == 1


REFERENCE = re.compile(r"(open|reveal|show) (?:the )?(it|first|second|third|last|[1-9][0-9]{0,8})(?: one| result)?",
                       re.IGNORECASE)
OPEN_NAME = re.compile(r"^(?:(?:can|could|would) you )?(?:please )?(?:open|reveal)\s+(.+)$", re.I)


class Conversation:
    def __init__(self, index):
        self.index = index
        self.episodes = Episodes(index)
        self.session = uuid.uuid4().hex
        self.paths: tuple[Path, ...] = ()
        self.document = None
        self.dialogue = []

    def respond(self, instruction):
        return self.turn(instruction).text

    def turn(self, instruction) -> Turn:
        if not instruction.strip() or len(instruction) > 2000:
            raise ValueError("Provide an instruction of 1–2000 characters.")
        command = instruction.strip().rstrip(".!?").strip()
        match = REFERENCE.fullmatch(command)
        if match:
            turn = self.resolve(*match.groups())
        elif named := OPEN_NAME.fullmatch(command):
            turn = open_named(self.index, named.group(1),
                              reveal=bool(re.search(r"\breveal\s", command[:named.start(1)], re.I)))
        elif self.document and re.match(r"^(what|why|where|when|who|which|how|is|are|does|do|"
                                        r"can|could|tell|explain|describe|summari[sz]e|list|give|and)\b",
                                        command, re.I) and not re.search(r"\b(find|open|search|reveal)\b", command, re.I):
            turn = self.answer_document(instruction)
        else:
            turn = route(self.index, instruction, answer_from=self.answer_document if self.document else None)
        if turn.action == "open":
            path = turn.paths[0]
            self.document = None
            self.dialogue.clear()
            mime = mimetypes.guess_type(path.name)[0] or ""
            if mime.startswith(("audio/", "image/", "video/")):
                turn = Turn(f"Opened {path.name}.", "open", (path,))
            elif stat.S_ISREG(self.index.files.checked_stat(path).st_mode):
                try:
                    read_document(self.index.files, path)
                except READ_ERRORS as error:
                    turn = Turn(f"Opened {path.name}, but I couldn't read it: {error}", "open", (path,))
                else:
                    self.document = path
                    turn = Turn(f"{path.name} is ready. You can ask me about its contents.\n{path}", "open", (path,))
        self.episodes.record(self.session, instruction, turn)
        if turn.paths or turn.action == "search":
            self.paths = turn.paths
        return turn

    def answer_document(self, instruction):
        try:
            turn = discuss(self.index.files, self.document, instruction, self.dialogue)
        except READ_ERRORS as error:
            return Turn(f"I couldn't answer from {self.document.name}: {error}", "document-error")
        self.dialogue.append((instruction, turn.text.partition("\nSource:")[0]))
        self.dialogue = self.dialogue[-2:]
        return turn

    def resolve(self, verb, reference):
        ref = reference.lower()
        if ref == "it" and len(self.paths) != 1:
            return Turn("Use a result number from this chat's last result list.", "reference-error")
        positions = {"first": 1, "it": 1, "second": 2, "third": 3, "last": len(self.paths)}
        position = int(ref) if ref.isdecimal() else positions[ref]
        if not 1 <= position <= len(self.paths):
            return Turn("No such result in this chat. Search first or choose another number.", "reference-error")
        path = self.paths[position - 1]
        if verb.lower() == "show":
            mode = self.index.files.checked_stat(path).st_mode
            if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise ValueError("Result is no longer a file or folder.")
            return Turn(str(path), "show", (path,))
        if verb.lower() == "reveal":
            self.index.files.reveal(path)
            return Turn(str(path), "reveal", (path,))
        self.index.files.open(path)
        return Turn(str(path), "open", (path,))
