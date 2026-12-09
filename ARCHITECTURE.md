# Alexa for Zorin

## Implemented: native desktop boundary

From the project directory:

```sh
python3 -m alexa --root "$PWD" open "$PWD"
python3 -m alexa --root "$PWD" open "$PWD/ARCHITECTURE.md"
python3 -m unittest discover -s tests -v
```

The CLI is a trusted operator entry point. `--root` grants access for one invocation; there is no default grant. `alexa/files.py` takes the approved directory separately from the requested target. Future UI and voice routes must receive an already-configured `FileManager`, never choose its root. Use a canonical absolute root; symlinks and parent traversal are refused. Before dispatch, check path components and the target's file type. Pass the absolute path as one literal process argument, so punctuation in filenames cannot become shell syntax.

On this desktop `xdg-open` sends directories to Nautilus through the system directory association. Files are selected in Nautilus so the user can see their location without executing them. Success means the launcher accepted the request. This is an assistant access policy, not a sandbox around the user's file manager. Path-based desktop APIs reopen names asynchronously: use trusted local directories, not trees concurrently writable by adversarial processes.

## Implemented: metadata snapshots and lexical search

From the project directory, to approve just this project for a scan:

```sh
python3 -m alexa --root "$PWD" index
python3 -m alexa --root "$PWD" search "arch" --kind file
python3 -m alexa --root "$PWD" search "tests" --kind folder
```

`alexa/index.py` walks descendants, including hidden entries, collecting names, relative paths, file/folder type, stat size in bytes and modification time in nanoseconds. It skips links and special files and does not read document bodies. Whole-home and ancestor scans are refused. Index storage and scanned trees must be disjoint.

Each canonical root has a separate SQLite database in the private `alexa-zorin` directory under `$XDG_STATE_HOME` (default `~/.local/state`). FTS5 indexes only the basename; other metadata is stored alongside it. Quoted prefix terms are ANDed: `bud rev` matches `Budget review.txt`, while FTS operators typed by the user are treated as text. Results are ranked, optionally filtered by kind, and checked against the live filesystem before emitting absolute paths.

Rerun `index` to capture additions, renames and metadata changes. Each scan replaces one snapshot inside a single write transaction: a complete refresh removes obsolete rows; an interrupted or unreadable traversal leaves the prior committed snapshot intact. FTS row IDs are not stable references across refreshes. Automatic event-driven updates are planned for Phase 9.

## Phase 3: combining retrieval results

`alexa/retrieval.py` accepts two ordered inputs: filename matches and document passages. Reciprocal rank fusion adds a contribution based on each file's position in each list, so it does not require lexical and vector scores to share a scale. Repeated chunks from one document count once; its best-ranked passage retains its chunk ID and absolute source path. Only existing regular files inside the approved root can appear. This component does not generate embeddings or verify that stored text matches the current file version; source freshness and model compatibility must be addressed by the KB adapter.

### Laptop model suite

| Role | Default | Placement and rationale |
|---|---|---|
| Document embeddings (Phase 3) | `sentence-transformers/all-MiniLM-L6-v2`, revision `c9745ed1d9f207416be6d2e6f8de32d1f16199bf` | CPU; 384-dimensional normalized vectors, cosine search. Compact English-language baseline. |
| Intent and answer generation (Phase 4) | Ollama `qwen2.5:3b` (4-bit), initial context 4096 tokens | Aim to fit model and context on the 6141 MiB GPU. Benchmark latency and memory before increasing context. |
| Transcription (Phase 7) | Faster Whisper `base.en`, CPU int8 | English baseline; keeps the GPU available for Ollama. |
| Voice activity and speech (Phase 7) | Silero VAD; Piper `en_US-lessac-medium` | CPU; run speech synthesis only for replies. |
| Wake word (Phase 8) | openWakeWord, local **Hey Alexa** ONNX detector | CPU; validate a phrase-specific model. A stock “Alexa” detector alone does not establish exact-phrase behavior. |

Only the embedding model is provisioned in Phase 3. Downloads are setup-time operations. Queries and documents stay local.

### Running Phase 3

Use the project directory and the dedicated Python environment:

```sh
PY="$HOME/.local/share/alexa-zorin/venv/bin/python"
"$PY" -m alexa --root "$PWD" semantic-index
"$PY" -m alexa --root "$PWD" ask "How does the assistant combine search results?"
```

`semantic-index` refreshes metadata and indexes UTF-8 `.md` and `.txt` files up to 2 MiB each. It uses 600-character windows with up to 120 characters of overlap, batches embeddings, and swaps the active collection after the build completes. Collections live beside the root's metadata database in private application state. Rebuild manually after changes. Queries use filename matches plus cosine search, filter stale source versions, and cite verbatim excerpts with a source path and chunk identifier. This is extractive answering; prose generation is Phase 4. The initial cosine similarity cutoff (0.30) is a retrieval heuristic, not a proof of relevance.

This collection is Alexa-owned. Do not point its writer at a pre-existing Chroma store. Integrating an independently built KB remains a separate read-only compatibility step once its path, provenance schema and embedding model are known.

To reproduce the embedding environment on Zorin with Python 3.12, run these setup commands from the project (network needed for provisioning only):

```sh
APP="$HOME/.local/share/alexa-zorin"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install 'torch==2.6.0+cpu' --index-url https://download.pytorch.org/whl/cpu
"$APP/venv/bin/pip" install -r requirements-semantic.txt
hf download sentence-transformers/all-MiniLM-L6-v2 \
  1_Pooling/config.json config.json config_sentence_transformers.json modules.json \
  sentence_bert_config.json special_tokens_map.json tokenizer.json tokenizer_config.json \
  vocab.txt model.safetensors --revision c9745ed1d9f207416be6d2e6f8de32d1f16199bf \
  --local-dir "$APP/models/minilm-c9745ed"
"$APP/venv/bin/python" -m unittest discover -s tests -v
```

## Phase 4: local inference and intent routing

`instruct` sends a single user instruction to `qwen2.5:3b` on `127.0.0.1:11434`. Provision it once with `ollama pull qwen2.5:3b`. The CLI never pulls models on demand. Use the existing project index:

```sh
PY="$HOME/.local/share/alexa-zorin/venv/bin/python"
"$PY" -m alexa --root "$PWD" instruct "Find files named roadmap"
"$PY" -m alexa --root "$PWD" instruct "open ARCHITECTURE.md"
"$PY" -m alexa --root "$PWD" instruct "Which embedding model runs on my CPU?"
```

The model returns a schema-constrained action and query. Python validates both, then searches the scoped metadata index, resolves an open request, or calls semantic retrieval. Only `open NAME` and `reveal NAME` can launch the desktop; the basename must appear verbatim in the instruction and uniquely match an indexed entry. Duplicate names return paths for operator selection. Each invocation is independent.

Only the answer generator receives document text. It has no tools; even an instruction embedded in a passage cannot request a desktop action. The generated answer selects one numbered excerpt (or abstains); trusted code attaches its path, chunk ID and original text. A valid citation identifies evidence but does not guarantee the model interpreted it correctly. No delete, move or shell action is available.

## Phase 5: conversation context and episodic memory

Start `chat` instead of `instruct` for a multi-turn interaction. Each chat has a fresh session ID and holds the last result paths in display order. `show the second one` displays its path; `open 2` dispatches through the same checked file manager. `open it` requires exactly one result. The router supplies typed paths, so model prose and excerpt text cannot create selectable references. References identify paths, not immutable file versions. One-shot commands remain stateless.

Each completed chat turn commits an episode to a separate per-root SQLite database beside the metadata index. It contains UTC time, session ID, instruction, action and result paths; no generated response or document excerpt is copied. `history` reads the last 20 events for that approved root, newest first. Records persist until the database is removed; the display limit is not a retention policy. History is for recall and is never used to authorize an open in a new session.

## Phase 6: desktop landing window

Run from the project directory, using a root already indexed for the intended queries:

```sh
PY="$HOME/.local/share/alexa-zorin/venv/bin/python"
"$PY" -m pip install -r requirements-desktop.txt
"$PY" -m alexa --root "$PWD" desktop
```

`alexa/Landing.qml` renders a pulsing orb, approved folder, editable instruction field, reply and clickable path list. Enter or Send submits a turn. `alexa/desktop.py` admits one request at a time, signals a Qt worker thread, then updates the window on the GUI thread. A window owns one Phase 5 conversation. Path buttons use its ordered results and the existing `open N` resolver rather than interpreting reply text. Typed desktop interactions use the same local history as chat. The orb reflects idle/working state; speech input and wake activation belong to later phases.

## Phase 7: speech input and voice output

Click **Mic** in the desktop composer. Piper speaks “Yeah, I'm here.” before the microphone opens. Speak after the listening indicator, then pause. The editable field receives the transcript; **Send** or Enter routes the reviewed text through the existing conversation. Dictated submissions speak the first line of the reply (up to 450 characters); the full answer and sources remain on screen. Typed submissions are silent. There is no background microphone listener.

`alexa/speech.py` streams 16 kHz mono PCM from the default PipeWire input. Faster Whisper's bundled Silero VAD processes 32 ms frames with recurrent state, an onset buffer and an 800 ms silence endpoint. Capture times out after six seconds without speech or 18 seconds total. English `base.en` runs on CPU with int8 weights. Piper uses the local Lessac medium voice and sends PCM directly to the default PipeWire output. Models are loaded lazily and reused by the desktop worker. Capture, inference and playback run serially; the busy gate prevents a second capture during playback. Raw audio is not written to disk; an unsubmitted transcript does not become an episode.

Reproduce the provisioned environment from the project directory:

```sh
APP="$HOME/.local/share/alexa-zorin"
"$APP/venv/bin/pip" install -r requirements-speech.txt
hf download Systran/faster-whisper-base.en config.json model.bin tokenizer.json vocabulary.txt \
  --revision 3d3d5dee26484f91867d81cb899cfcf72b96be6c --local-dir "$APP/models/whisper-base.en"
VOICE=en/en_US/lessac/medium
hf download rhasspy/piper-voices "$VOICE/en_US-lessac-medium.onnx" \
  "$VOICE/en_US-lessac-medium.onnx.json" "$VOICE/MODEL_CARD" \
  --revision 7e394cbe8861b97c4b4bccbae60f2ce57dcd916f --local-dir "$APP/models/piper"
```

## Phase 8: local wake listener

Start the opt-in listener with `~/.local/share/alexa-zorin/venv/bin/python -m alexa --root "$PWD" wake` from the project directory. It starts minimized and listens while idle. Say **Hey Alexa**, pause for the acknowledgment, then give the instruction. Closing the window exits the listener. `desktop` remains manual; no login service is installed.

Rather than train an unvalidated custom model, `alexa/wake.py` uses the upstream openWakeWord Alexa ONNX classifier as a candidate detector and verifies the phrase with the existing local Whisper recognizer. Every 80 ms of mono 16 kHz PCM goes to openWakeWord. Only a candidate at or above 0.5 triggers verification, after a short trailing buffer. The verifier requires the last two recognized words to be “hey alexa”; a bare “Alexa” is insufficient. The rolling buffer is limited to 2.56 seconds, in RAM. Detection is probabilistic and depends on the speaker, microphone and room.

The monitor uses the same Qt worker thread as speech. Before raising the window it closes the idle capture stream, clears prediction state and hands off to Phase 7. All user turns suspend the monitor before other worker operations run. It rearms after completion. Wake verification never creates an episode or invokes the intent router.

To reproduce on this Python 3.12 environment, first install the documented desktop, semantic and speech dependencies. openWakeWord 0.6.0 declares a Linux TFLite dependency without a compatible Python 3.12 wheel; this implementation explicitly uses only ONNX Runtime.

```sh
APP="$HOME/.local/share/alexa-zorin"
"$APP/venv/bin/pip" install --no-deps openwakeword==0.6.0
DIR="$APP/models/openwakeword"
mkdir -p "$DIR"
for model in alexa_v0.1 melspectrogram embedding_model; do
  curl -fLsS "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/$model.onnx" -o "$DIR/$model.onnx" || break
done
```

## Phase 9: live index updates

Run `~/.local/share/alexa-zorin/venv/bin/python -m alexa --root "$PWD" watch` from the project directory. This foreground process explicitly approves **both metadata and supported document contents** for indexing. Use desktop, wake or CLI searches against the same root in another process. Ctrl+C stops watching; published indexes persist. For a new environment, install `requirements-watch.txt` alongside the Phase 3 dependencies.

Watchdog subscribes recursively before the initial reconciliation, using Linux inotify mutation events and excluding read-only opens/closes. Event bursts produce one refresh after 500 ms of quiet (at most three seconds of debounce). Notifications invalidate the snapshot rather than dictate individual row operations: a rename followed by deletion converges to the actual tree, even when the intermediate name no longer exists. A mutation during a build schedules another pass. Failures retry with backoff up to 30 seconds; a replaced root requires a new operator invocation.

Refreshes reuse the metadata transaction and semantic collection swap from Phases 2/3. Compatible embeddings with identical chunk IDs and file versions are reused. Both snapshots are rebuilt from the tree, so file traversal, document reads and collection writes still scale with corpus size. Metadata and vectors publish in separate steps; only a successful refresh means both are current. One watcher per root is enforced with a process lock. Watch is independent of the Qt event loop; starting a GUI alone does not start indexing.

## Current desktop workflow (supersedes the earlier single-root and manual-send UI)

The startup root remains explicit. **Add folder** approves another directory for the current window, scans its names, and starts a conversation over the combined roots. No home-directory discovery is performed. Combined workspace episodes are stored separately; opening another window requires fresh approval. The sidebar does not render prompt history. Semantic search uses available per-root semantic indexes; adding a directory does not embed all its contents.

Dictation starts a one-second one-shot timer after transcription completes. Edits restart it; Escape cancels, and Enter submits immediately. Wake capture is suspended during the pending draft. A typed instruction uses Enter. There are no Ask, Search or Send buttons.

Conversational open accepts filename keywords across approved roots, preferring literal names and exact stems. A spoken “PDF” restricts matches to `.pdf`. Ambiguous partial matches return choices. Once revealed, a supported file is read before Alexa announces readiness. Text, Markdown, CSV, logs, reStructuredText, text-bearing PDF (`pdftotext`) and DOCX are supported up to 12 MiB. A session retains its active document and last two document exchanges separately from result selection. Follow-ups revalidate and reread that path. For specific questions, overlapping page-local excerpts are ranked by informative query terms and local MiniLM similarity; whole-document overview requests sample across the text. PDF citations map the model's selected excerpt IDs back to actual extracted page numbers. Answers are spoken for typed as well as dictated turns.

### Explorer approval and continuous conversation

The operator approved live filename search across readable desktop storage. Omit `--root` for this mode; pass it to retain the previous narrow scope. `alexa/explorer.py` uses fixed GNU find arguments, searches home and mounted desktop locations before the remaining filesystem, skips kernel/device/runtime trees (except the user's GVfs mounts), and does not follow symlinks. This searches names, not document bodies, and does not elevate OS permissions. Explicit open reads the selected supported document. Bulk indexing and watches still require an explicit directory.

`desktop` listens for speech immediately. `wake` initially waits for “Hey Alexa”, then listens for subsequent utterances without another wake phrase. The same Silero frame processor is used for command endpoints in both modes. The monitor releases the stream before transcription, the review timer, and playback, then rearms automatically unless muted. The existing window, conversation and displayed result list survive capture and inference. The Mic control toggles listening; closing the window ends it.

## Planned data flow and ownership

- **Interaction:** openWakeWord listens locally for “Hey Alexa”; activation shows the PyQt6/QML animated orb and Piper says “Yeah, I'm here.” Silero VAD delimits an utterance; Faster Whisper fills the same editable search bar used for typed text. Suspend recognition during playback to avoid self-triggering.
- **Retrieval:** Watchdog queues changes under approved roots. SQLite owns file identity, path and metadata; FTS5 retrieves lexical matches. Sentence Transformers embeds document chunks locally. Combine lexical and ChromaDB semantic rankings by file identity; recheck scope and existence before returning paths or opening results.
- **Semantic memory:** connect the existing RAG collection through an adapter. Obtain its approved location, embedding model, dimensions and chunk/source schema before integration. Keep it read-only until compatibility and write ownership are established.
- **Reasoning:** local Ollama receives retrieved excerpts as data. Its output is a structured intent and result reference; trusted code resolves references, checks permissions and dispatches. Never interpret model text as shell commands. Any future destructive operation requires explicit user confirmation bound to its exact action and target.
- **Memory:** session context resolves references such as “the second one”; SQLite episodic records persist user interactions across restarts. Keep raw audio ephemeral and separate episodic data from semantic source material.
- **Runtime:** keep inference, indexing and audio work off the Qt event loop. A systemd user service will start the local listener in the graphical session. Runtime inference and retrieval must work offline with pre-provisioned models.
