# Session handoff

Start in this directory. Read ARCHITECTURE.md for decisions, ROADMAP.md for the current gate, and PROGRESS.md for observed results and open questions. Implement only the requested phase. Record changed decisions with rationale in ARCHITECTURE.md and validation evidence in PROGRESS.md.

Run `python3 -m unittest discover -s tests -v` here. Test with isolated fixtures. Validate desktop integration separately from mocked unit tests. The operator approved Explorer-wide filename search. Keep an explicit `--root` restrictive; whole-machine content indexing and discovering personal knowledge bases by crawling are not implied. Approval is independent of model input. Keep all processing local; no model-generated commands or unconfirmed destructive actions.
