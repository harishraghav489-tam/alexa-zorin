# Phase gates

Implement one row at a time. Each row requires unit tests plus the observable acceptance check. Future rows describe planned tests, not passing results.

| Phase | Unit tests | Acceptance check |
|---|---|---|
| 1. Native file manager | Directory/file dispatch, literal filenames, containment, symlinks, special/missing targets and launcher failure | Open an approved directory and reveal a real file on Zorin; rejected paths never launch. |
| 2. Metadata search | Metadata extraction, FTS5 escaping, repeated scans and scope exclusion | Index an approved fixture tree twice; filename and folder queries return existing absolute paths without duplicates. |
| 3. Embeddings and RAG | Chunk provenance, embedding compatibility, rank fusion and deduplication | A paraphrase retrieves the expected document; a grounded answer cites its real path. Read the approved existing KB without modifying it. |
| 4. Intent routing | Schema validation, ambiguous references and unsupported actions | Local Ollama routes search/open; injected document instructions never execute. |
| 5. Memory | Reference resolution, session isolation and episodic persistence | A follow-up resolves a prior result; restart restores permitted episodes. |
| 6. Desktop | View-model transitions, query submission and result binding | QML displays the animated orb, editable search bar and selectable path results. |
| 7. Speech | VAD boundaries, transcript delivery and playback gating | Offline speech populates the search bar and Piper speaks the acknowledgment. |
| 8. Wake word | Positive/negative clips, debounce and rearming | “Hey Alexa” raises the landing page once and yields “Yeah, I'm here.” Unrelated fixture audio does not activate it. |
| 9. Events | Coalescing, rename/delete ordering and retry | Changes update both search indexes without restart; removed paths disappear. |
| 10. Deployment | Configuration failures, authorization regression cases and service lifecycle | In an offline graphical login, the user service starts, wakes, searches and opens; scope and confirmation gates hold after restart. |
