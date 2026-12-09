import argparse
from pathlib import Path
import subprocess
import sqlite3
import json

from .files import FileManager
from .index import MetadataIndex


def main() -> None:
    parser = argparse.ArgumentParser(description="Index, search and open local files on Zorin.")
    parser.add_argument("--root", type=Path, help="limit this invocation to one directory")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("open").add_argument("target", type=Path, help="absolute path inside the root")
    actions.add_parser("index", help="refresh the root's metadata snapshot")
    search = actions.add_parser("search", help="search indexed names")
    search.add_argument("query")
    search.add_argument("--kind", choices=["file", "folder"])
    actions.add_parser("semantic-index", help="embed approved UTF-8 text and Markdown")
    actions.add_parser("watch", help="keep both indexes current until stopped")
    actions.add_parser("ask", help="hybrid search with cited excerpts").add_argument("query")
    actions.add_parser("instruct", help="route a natural-language instruction with local Ollama").add_argument("instruction")
    actions.add_parser("chat", help="start a fresh conversation with local interaction history")
    actions.add_parser("desktop", help="open the local Alexa landing window")
    actions.add_parser("wake", help="start minimized and listen locally for Hey Alexa")
    actions.add_parser("history", help="list the latest 20 chat episodes for this root")
    args = parser.parse_args()
    if args.root is None and args.action not in ("desktop", "wake", "search", "instruct", "chat", "history"):
        parser.error("This command needs an explicit --root.")
    try:
        if args.root is None:
            from .explorer import Explorer
            index = Explorer(Path(__file__).resolve().parents[1])
            files = index.files
        else:
            files = FileManager(args.root)
            index = None if args.action == "open" else MetadataIndex(files)
        if args.action == "open":
            print(files.open(args.target))
        elif args.action == "index":
            print(f"Indexed {index.scan()} entries.")
        elif args.action == "watch":
            try:
                from .watcher import watch
            except ImportError as error:
                raise RuntimeError("Watch mode needs Watchdog in the Alexa environment.") from error
            watch(index)
        elif args.action == "search":
            for path in index.search(args.query, args.kind):
                print(path)
        elif args.action == "instruct":
            from .inference import instruct
            print(instruct(index, args.instruction))
        elif args.action in ("desktop", "wake"):
            try:
                from .desktop import launch
            except ImportError as error:
                raise RuntimeError("Desktop needs PyQt6; use the Alexa venv and requirements-desktop.txt.") from error
            raise SystemExit(launch(index, wake=args.action == "wake"))
        elif args.action in ("chat", "history"):
            from .memory import Conversation, Episodes
            if args.action == "history":
                for event in Episodes(index).recent():
                    print(json.dumps(event))
            else:
                chat = Conversation(index)
                print("Chat saves instructions and result paths locally. Type /quit to exit.")
                while True:
                    try:
                        line = input("Alexa> ").strip()
                    except (EOFError, KeyboardInterrupt):
                        break
                    if line == "/quit":
                        break
                    if line:
                        try:
                            print(chat.respond(line))
                        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
                            print(f"alexa: {error}")
        else:
            from .semantic import SemanticIndex
            kb = SemanticIndex(index)
            if args.action == "semantic-index":
                print(f"Indexed {kb.build()} passages.")
            else:
                results = kb.search(args.query)
                for result in results:
                    print(result.path)
                    if result.passage:
                        print(f"[{result.passage.chunk_id}] {result.passage.text.strip()}")
                if not results:
                    print("No matching source found.")
    except (ValueError, OSError, RuntimeError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"alexa: {error}\n")


if __name__ == "__main__":
    main()
