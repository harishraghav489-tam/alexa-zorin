# Alexa for Zorin · v1.2

A local voice and text assistant for finding files and asking questions about their contents. Say **“Open budget PDF”**, select a result if there are several, then ask **“Which expense increased the most, and why?”** Alexa reads the selected document, answers with a local language model, and cites the PDF page when it has supporting text.

![Alexa's desktop landing window with the animated emblem, instruction field, and microphone control](docs/images/desktop.png)

## Start here

**Already installed?** From the repository directory:

```sh
PY="$HOME/.local/share/alexa-zorin/venv/bin/python"
"$PY" -m alexa desktop        # Visible window; listens for instructions immediately
# Or start as a corner orb and activate the assistant by saying “Hey Alexa”:
"$PY" -m alexa wake
```

Run **one mode at a time**. If the login service is running, use its bottom-right orb. Say **“Hey Alexa”**, wait for the personalized greeting, then give an instruction. The first greeting of the local day uses the time of day; later greetings vary. Say **“open full screen”** or click the orb to expand it. Say **“minimize Alexa”** or click **Corner orb** to shrink it again. After activation you can continue speaking without repeating the wake phrase. Mute with **Mic on / Mic off** in the full window. Close that window or right-click the orb to exit.

### Start at desktop login

For a checkout at `~/alexa-zorin` with the environment installed as described below:

```sh
install -Dm644 deploy/alexa-zorin.service ~/.config/systemd/user/alexa-zorin.service
systemctl --user daemon-reload
systemctl --user enable --now alexa-zorin.service
systemctl --user status alexa-zorin.service
```

For another checkout location, change `WorkingDirectory` in the installed unit before enabling it. The listener runs in your graphical session while the laptop is awake. It does not wake suspended hardware. To stop it and disable future auto-starts, run `systemctl --user disable --now alexa-zorin.service`.

**New installation?** Follow [Installation](#installation). For a first test without models or a microphone, try the [name-search quick check](#name-search-quick-check).

## What Alexa searches

| Task | Where it looks | What to expect |
|---|---|---|
| Find a file or folder by name | Without `--root`, readable desktop storage, including the home directory and mounted locations | Live keyword matches with actual paths. No whole-computer content index is required. |
| Limit search to one project | A canonical directory explicitly passed with `--root` | SQLite FTS5 filename lookup after `index`. Multiple word prefixes can match one name. In a scoped desktop session, **Add folder** extends the session to another approved directory. |
| Search by meaning across documents | An explicitly approved root processed with `semantic-index` or `watch` | Hybrid filename and passage search over UTF-8 `.txt` and `.md` files up to 2 MiB each. |
| Ask about a specific file | The document opened in the current conversation | No semantic-index build is needed. Supports text, Markdown, CSV, logs, reStructuredText, DOCX and text-bearing PDFs up to 12 MiB. |

Explorer search uses the current user's permissions and skips virtual kernel/device trees. Alexa does not follow symlinks to open files, elevate privileges, or run commands supplied by the model. Folders open in the native file manager. Recognized images, audio, video and common documents open in their desktop-associated application. For example, say **“open the song named Sunrise”**, **“open holiday MP4”**, or **“open the photo named Lake”**. Executables and unknown types are revealed in Nautilus instead. Say **“reveal”** to select a file without launching it. Scanned PDFs without a text layer need OCR before Alexa can read them.

## Everyday workflows

![Voice, filename search, active document retrieval, and spoken answer workflow](docs/images/workflow.svg)

### 1. Find a document and ask a precise question

1. Say **“Open Helios PDF.”** A filename keyword is enough. An exact filename or stem wins; if several partial matches remain, choose a displayed path or say **“open the second one.”**
2. Wait for the file-ready acknowledgment. Ask a specific question, such as **“At what pressure does the bypass valve open, and what does that accomplish?”**
3. Alexa ranks excerpts from that file, asks local Ollama for an explanation, and attaches the source path and cited page numbers. Try a follow-up such as **“Why is that threshold important?”** The active document and its two most recent exchanges provide context.
4. Open a different file to change the subject, or choose **New conversation** to clear the active selection.

This is a retrieval-based reader: long files contribute selected passages, not their entire contents on every turn. A citation identifies the passage the model selected; check the referenced page for important details.

### 2. Dictate, edit, or cancel

Silero detects the end of an utterance and Faster Whisper transcribes it into the input field. The **one-second review timer starts after transcription**, not when you stop speaking. Edit the text to restart the timer, press **Escape** to cancel, or **Enter** to submit immediately. Typed instructions use Enter. Listening pauses during review and playback, then resumes automatically unless muted.

### 3. Keep an approved document index current

Run these commands in the repository. The example uses the repository itself so it works without indexing personal folders. Set `ROOT` to another canonical directory to use your own documents.

```sh
ROOT="$PWD"
PY="$HOME/.local/share/alexa-zorin/venv/bin/python"
"$PY" -m alexa --root "$ROOT" semantic-index
"$PY" -m alexa --root "$ROOT" ask "How does voice activation work?"
"$PY" -m alexa --root "$ROOT" watch
```

`ask` returns matching excerpts and paths. For generated answers or continuing references, use `instruct`, `chat`, or the desktop. `watch` stays in the foreground; use another terminal for queries. Watchdog batches change events, refreshes both indexes, and reuses unchanged embeddings. Ctrl+C stops the watcher and leaves published indexes intact. Launching the desktop alone does not start a watcher.

## Installation

Tested on **Zorin OS 18.2, x86-64, Python 3.12**, with 15 GiB RAM and an RTX 4050 Laptop GPU (6 GiB VRAM). Embeddings, transcription and speech run on CPU. Ollama manages acceleration for the language model. Downloads below are for provisioning; runtime inference uses local files and the local Ollama server.

### 1. Obtain the project and check host tools

```sh
git clone https://github.com/harishraghav489-tam/alexa-zorin.git
cd alexa-zorin
python3 --version
command -v nautilus xdg-open pdftotext pw-record pw-play ollama hf curl
```

Use a graphical desktop session for Nautilus and Qt. On Ubuntu-based Zorin, `python3-venv`, `poppler-utils`, `pipewire-bin`, `nautilus` and `xdg-utils` provide the corresponding system tools. Install [Ollama](https://ollama.com/download/linux) and the [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/guides/cli) for model setup. This repository does not contain model weights.

### 2. Create the dedicated Python environment

```sh
APP="$HOME/.local/share/alexa-zorin"
python3 -m venv "$APP/venv"
PY="$APP/venv/bin/python"
"$PY" -m pip install 'torch==2.6.0+cpu' --index-url https://download.pytorch.org/whl/cpu
"$PY" -m pip install -r requirements-semantic.txt -r requirements-desktop.txt \
  -r requirements-speech.txt -r requirements-watch.txt
"$PY" -m pip install --no-deps 'openwakeword==0.6.0'
```

Install openWakeWord **after** the other requirements. This configuration uses ONNX Runtime; openWakeWord's declared Linux TFLite dependency does not have a compatible Python 3.12 wheel. The basic filename CLI needs only the standard library.

### 3. Provision local models

Keep `APP` and `PY` from the previous step in the same shell. Start your local Ollama service if needed, then:

```sh
ollama pull qwen2.5:3b
ollama list

hf download sentence-transformers/all-MiniLM-L6-v2 \
  1_Pooling/config.json config.json config_sentence_transformers.json modules.json \
  sentence_bert_config.json special_tokens_map.json tokenizer.json tokenizer_config.json \
  vocab.txt model.safetensors --revision c9745ed1d9f207416be6d2e6f8de32d1f16199bf \
  --local-dir "$APP/models/minilm-c9745ed"

hf download Systran/faster-whisper-base.en config.json model.bin tokenizer.json vocabulary.txt \
  --revision 3d3d5dee26484f91867d81cb899cfcf72b96be6c \
  --local-dir "$APP/models/whisper-base.en"

VOICE=en/en_US/lessac/medium
hf download rhasspy/piper-voices "$VOICE/en_US-lessac-medium.onnx" \
  "$VOICE/en_US-lessac-medium.onnx.json" "$VOICE/MODEL_CARD" \
  --revision 7e394cbe8861b97c4b4bccbae60f2ce57dcd916f \
  --local-dir "$APP/models/piper"

mkdir -p "$APP/models/openwakeword"
for model in alexa_v0.1 melspectrogram embedding_model; do
  curl -fLS "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/$model.onnx" \
    -o "$APP/models/openwakeword/$model.onnx" || break
done
```

Silero VAD ships with the pinned Faster Whisper package. The wake listener screens audio with openWakeWord and verifies the phrase with local Whisper. For model licenses and permitted uses, consult each upstream model card or release.

### Name-search quick check

```sh
python3 -m alexa --root "$PWD" index
python3 -m alexa --root "$PWD" search "road" --kind file
```

The result should include the actual path to `ROADMAP.md` in your checkout. Run all commands from the repository root: the entry point is `python -m alexa`.

## Command reference

Place the optional global `--root DIRECTORY` **before** the subcommand. Run `python3 -m alexa --help` for the parser's command list.

| Command | Purpose |
|---|---|
| `desktop` / `wake` | Start the visible hands-free window / start the corner orb awaiting “Hey Alexa.” |
| `search "keywords" [--kind file\|folder]` | Find names live in Explorer mode or in a scoped metadata index. |
| `--root DIR open /absolute/path` | Open a directory or reveal a file in the native manager. |
| `--root DIR index` | Rebuild filename and metadata search for one directory tree. |
| `--root DIR semantic-index` | Rebuild metadata and semantic passage indexes. |
| `--root DIR ask "question"` | Print matching document excerpts and source paths. |
| `instruct "request"` | Route a single request through local Ollama. |
| `chat` | Start a multi-turn text session; `/quit` exits. |
| `history` | Print the latest 20 episodes for the selected scope. |
| `--root DIR watch` | Monitor one approved directory and refresh both indexes. |

## Storage and privacy

| Location | Data |
|---|---|
| `~/.local/share/alexa-zorin/` | Python environment and provisioned non-Ollama models. Ollama maintains its own model store. |
| `$XDG_STATE_HOME/alexa-zorin/` (default `~/.local/state/alexa-zorin/`) | Private workspace state: SQLite metadata and episode databases, Chroma collections, lock and snapshot files. |
| Process memory | Short audio buffers, current result selection, active document dialogue, and pending transcript. |

Completed conversations record instructions, actions and paths locally. History remains across restarts, but a new conversation does not inherit an old selection. No raw audio is saved by the application. Explicit whole-home content indexing is refused; Explorer-wide name search does not require bulk document indexing. A separate pre-existing RAG database is not automatically imported. The application uses Ollama at `127.0.0.1:11434` and has no delete, move, or shell-command intent.

## Development and verification

```sh
# Full suite with the locally provisioned desktop, speech and retrieval dependencies:
"$HOME/.local/share/alexa-zorin/venv/bin/python" -m unittest discover -s tests -v

# Lightweight checks; environment-dependent tests can skip:
python3 -m unittest discover -s tests -v
```

| Source | Responsibility |
|---|---|
| `alexa/Landing.qml`, `desktop.py` | Desktop window, review timer, microphone control, worker thread. |
| `speech.py`, `wake.py` | PipeWire capture/playback, VAD, transcription, TTS and wake verification. |
| `explorer.py`, `files.py`, `workspace.py` | Live filename lookup, scoped path checks, native dispatch and multi-folder sessions. |
| `index.py`, `semantic.py`, `retrieval.py`, `watcher.py` | SQLite/FTS5, local embeddings, Chroma, rank fusion and refreshes. |
| `memory.py`, `inference.py`, `document.py` | Conversation and episode memory, validated model responses, document extraction and cited answers. |

See [architecture decisions](ARCHITECTURE.md), [phase gates](ROADMAP.md), and [validation history](PROGRESS.md). The login service is in [`deploy/alexa-zorin.service`](deploy/alexa-zorin.service).

### Troubleshooting

- **Only one folder appears in results:** use `desktop` without `--root` for Explorer-wide filename search. For scoped semantic queries, build `semantic-index` for that root first.
- **Ollama cannot answer:** check `curl -fsS http://127.0.0.1:11434/api/tags` on the server Alexa actually uses. Alexa requests `qwen2.5:3b` first; if that model is missing, it tries the local `qwen3:4b` with thinking disabled for structured responses. A second Ollama service cannot bind the same port.
- **No voice input or output:** check the Mic toggle, then `wpctl status` for the default source and sink. Run with the dedicated interpreter, and check the pinned Whisper and Piper paths above.
- **A PDF opens but has no answer:** confirm it contains selectable text and is within the reading limit. Ask about a concrete term, figure, threshold, or page. If multiple filenames match, choose the intended result before asking.
- **A file changed but results are stale:** live Explorer names and scoped snapshots are different. For a scoped root, run `watch` or rebuild the corresponding index.
