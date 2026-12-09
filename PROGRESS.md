# Current state: Phase 9 validated

## v1.2 desktop release

Wake mode now starts as a bottom-right orb with a graphical-login systemd user unit. A synthesized “Hey Alexa” followed by “Open full screen” exercised real wake verification and transcription, the personalized greeting selection, full-screen transition, and return to the orb. The installed unit was observed active with a PipeWire recorder and a visible 68 × 68 orb on X11. Media dispatch uses desktop associations; reveal and unknown/executable types use Nautilus. Local Ollama falls back to installed qwen3:4b when qwen2.5:3b is missing.

## Keyword opening and focused PDF answers

Validated a one-second dictation review timer in the Qt event loop (one dispatch after 1.001 s). Conversational opens accept keywords and present ambiguous PDF matches for selection. A live test opened a ten-page fixture by “open helios PDF”; two different questions elicited the hatch repair explanation on page 4 and the 42 kPa valve threshold and purpose on page 8, using real pdftotext, MiniLM and Ollama. All 41 Alexa environment tests passed. Prior notes describing a ten-second review interval are historical.

## Explorer search and continuous microphone

The logged-in operator approved Explorer-wide file/folder search. Rootless desktop, wake, chat, search and instruct now use live name lookup; explicit roots still constrain access. Added continuous idle voice capture after activation, a mic mute switch, and retention of result references during follow-up processing. All 38 venv tests passed. Live Explorer lookup found the existing interface reference; a graphical acceptance run fed two synthesized commands (“Find files named report”, “Open it”) without clicking or repeating the wake phrase, observed the correct fixture open in the same session, and verified the microphone rearmed a third time.

## Interaction revision

Added session-scoped folder approvals, voice auto-submit after 10 seconds, and active-document questions with spoken answers. Removed sidebar prompt history and search/ask/send controls. A Qt acceptance run added a second fixture directory, injected a transcript at the speech delivery boundary, and observed the timed open of Aurora.md, Piper readiness acknowledgment and a spoken, grounded follow-up about tidal energy. The live run used real Nautilus, Ollama and Piper. The supplied Qwen directory's safetensors index listed 55,562,855,904 bytes across 18 shards; none were present in the working directory. The validated Ollama `qwen2.5:3b` remains selected.

## Environment observed

Zorin OS 18.2, kernel 6.8.0-151-generic, x86_64, Zorin GNOME with a graphical display and user D-Bus. Intel Core i5-13450HX (16 logical CPUs), 15 GiB RAM, 2 GiB swap, NVMe storage (257 GiB available on `/` at inspection). Intel UHD graphics and NVIDIA GeForce RTX 4050 Laptop GPU (6141 MiB reported by `nvidia-smi`). Intel HD audio controller detected; microphone capture has not been tested.

Python 3.12.3; Nautilus 46.4; `/usr/bin/xdg-open` present. `xdg-mime query default inode/directory` reported `org.gnome.Nautilus.desktop`. systemctl and the Ollama executable were present; model availability and inference have not been tested.

## Phase 1 evidence

- `python3 -m unittest discover -s tests -v`: six tests passed. Rejections cover sibling prefix, traversal, symlinks, root replacement, missing files, FIFO, relative path and invalid approval. Launcher failure is surfaced.
- From `/home/stark/alexa-zorin`, both desktop commands in ARCHITECTURE.md exited successfully. Nautilus's `org.freedesktop.FileManager1.OpenLocations` included `file:///home/stark/alexa-zorin`. The `--select` invocation succeeded; file highlighting was not independently inspected.
- Runtime code uses the Python standard library. No personal data directory was approved, scanned or indexed.

## Phase 2 evidence

- `python3 -m unittest discover -s tests -v`: all 11 tests passed (six desktop boundary tests and five metadata index tests). Coverage includes kind, size, mtime, literal prefix queries, rescans, rollback, stale paths, scope isolation and symlink exclusion.
- CLI acceptance used separate processes with temporary state under `/tmp/opencode`. Two scans of the same fixture each reported `Indexed 2 entries.` Searching `bud rev --kind file` returned the single existing `Budget review.txt` path; `reports --kind folder` returned the single existing `Phase Two Reports` directory. The harness compared both outputs to their actual absolute paths. Temporary data was removed on exit.
- No personal directory was indexed. Scans are manual; no watcher or embedding model is needed for this phase.

## Phase 3 evidence

Phase 3 has `semantic-index` and `ask` CLI routes, hybrid rank fusion, file-version checks and chunk provenance. The dedicated venv passed all 16 tests, including the live MiniLM/Chroma paraphrase and refresh gate: the bike-repair question selected the bicycle-workshop passage with its real fixture path; editing the file invalidated the old citation, and rebuilding retrieved the updated passage. An independently built KB has not been located or accessed. Personal document roots require separate approval.

## Phase 4 evidence

The loopback Ollama server reported version 0.40.15. `ollama list` confirmed `qwen2.5:3b` (ID `357c53fb659c`, 1.9 GB). Live `instruct` requests found ROADMAP.md and dispatched ARCHITECTURE.md to Nautilus. The model initially misclassified a factual question as filename search; questions ending in `?` now fall back to semantic answering after an empty name search. The live CPU embedding question returned `sentence-transformers/all-MiniLM-L6-v2` with the correct ARCHITECTURE.md citation. The dedicated venv passed all 21 tests, including schema rejection, ambiguity, unsupported operations and answer isolation.
## Phase 5 evidence

The dedicated venv passed all 24 tests, including session/reference isolation, ordinal resolution, ambiguous retries, persisted records and a symlink replacement before open. In a separate CLI acceptance run, local Ollama found two fixture reports; `show the second one` displayed Report B.md. A new chat process rejected `show 2` before searching, and a new `history` process recovered the prior search and selection. No personal folder was used.

## Phase 6 evidence

The dedicated environment passed all 26 tests. New tests cover empty/duplicate submissions, busy/ready transitions, row selection, trusted path binding and worker-error recovery. A separate Qt acceptance run on the live Zorin X11 display verified a visible QML window and changing orb scale. Submitting “Find files named report” with Return retrieved the actual fixture path using local Ollama. Clicking that row dispatched it to Nautilus and recorded an open episode. The fixture and window were closed after validation. Next phase: speech recognition and voice output.
### Phase 6 visual revision

Redesigned the landing window against `interface-ref.png`: collapsible workspace sidebar, green-to-plum backdrop, pulsing compass emblem, central composer and action chips. Recent prompts refill the input; New conversation starts a fresh Phase 5 session. At the reference size (768 × 658), the live Qt window rendered, the emblem animated, a typed query found the fixture report, and a result click dispatched it to Nautilus. All 26 tests passed. Phase 7 has not started.

## Phase 7 evidence

- Dedicated venv: all 30 tests passed, including onset/pause/end detection, silence rejection, acknowledgment-before-capture, transcript delivery without dispatch, busy gating and error recovery.
- A live desktop acceptance run clicked Mic, played the Piper acknowledgment through PipeWire, supplied synthesized PCM in place of the physical microphone, and ran real Silero and Faster Whisper. The field displayed “Find files named report.” with empty episode history until Enter. The submitted request returned the approved Report.md fixture and completed spoken playback.
- PipeWire reported a default microphone and output. Human speech through the physical microphone and perceived playback volume were not independently verified. Wake-word detection is Phase 8 and has not started.

## Phase 8 evidence

- Provisioned openWakeWord 0.6.0 and the upstream Alexa, mel and embedding ONNX models in local application storage. Added opt-in `wake` desktop entry point; login startup remains a deployment task.
- The dedicated venv passed all 33 tests. Positive/negative PCM fixtures through real models produced one activation for “Hey Alexa”, zero for “Alexa” or “Find my notes”, and one for “Hey Alexa” after reset.
- A graphical acceptance run with synthesized microphone input observed a minimized window restored, exactly one actual Piper acknowledgment, “Find files named report.” in the editable field, and a second wake microphone session after completion. Physical microphone sensitivity and real-room false-positive rates have not been measured. Phase 9 has not started.

## Phase 9 evidence

Installed Watchdog 6.0.0 in the Alexa venv. All 36 tests passed there, including burst coalescing, mutation filtering, retry without a new event, changes during a build and reuse of unchanged embeddings. In a separate integration run, one watcher saw a new Markdown fixture, its rename and content replacement, and its deletion. Independent CLI processes verified filename and semantic results after each refresh. After deletion both searches stopped returning the document. The watcher exited on Ctrl+C; no personal root or persistent watcher was started. Next phase: testing, security and deployment.
