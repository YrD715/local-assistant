# Implementation roadmap

Planning baseline accepted. Phase 1 Windows CI and development frozen smoke build passed. Phase 2 implementation is present, verification pending; Phase 3 initial inference is implemented. Phase 4 initial integration is implemented; Phase 5 initial inspection is implemented; Phases 6–12 remain pending; keep this file current with actual commits and verification. The target is the full product, not a minimal chatbot.

| Phase | Scope | Exit criteria |
|---|---|---|
| 1. Foundation | Python 3.13 .venv, project layout, dependency/license audit, lint/test tools, CI, docs | Setup works on Windows; tests run; reproducible development instructions |
| 2. App framework | PyQt6 shell, settings, logging, DB migrations, IPC, sessions, offline help | One instance; responsive windows; restart preserves data; no-model mode |
| 3. Inference | PATH discovery, GGUF/mmproj, CPU/GPU profiles, server ownership, streaming | Fake-server suite plus real CPU text/vision smoke; safe failure and cancellation |
| 4. Windows integration | Context entries, shortcuts, desktop/Start/tray, hotkeys, active target, installer basics | File/folder/background/shortcut cases deliver correct target; no admin; clean uninstall of owned entries |
| 5. Inspection | Application metadata, generic adapters, readers, inventory, context-aware chat | Installed/portable/unknown targets and supported file fixtures; safe partial results |
| 6. Research | DDGS/SearXNG, page fetch, extraction, link traversal, source IDs, cache | Offline, blocked provider, multi-page and hostile page fixtures pass; valid citations |
| 7. Knowledge | FTS5, source/fact schema, conversations, tutorials, invalidation, dashboard data | Reuse across restarts; version changes invalidate; backup/restore and private mode tested |
| 8. Vision and indexing | Image catalog, hashes, OCR, screenshot input, resumable jobs, gallery | Incremental large-folder run, cancellation/resume, coverage reporting, text-only fallback |
| 9. Computer tutoring | UIA, guided steps, contextual quick actions, TTS, accessibility, adapters | User can ask about a live application or dialog and follow steps; no automated controls |
| 10. Management | Dashboard, edit/export/import, search, profiles, jobs, maintenance | User can find, correct, delete, export, restore and reverify assistant knowledge |
| 11. Optimization | Small-model evaluations, benchmark, context budgeting, resource scheduling | CPU-only modest hardware interactive workflows usable; larger models optional; measured results recorded |
| 12. Distribution | Single-file PyInstaller, updates, clean-machine QA, docs, license/source release | Standard user without Python runs installed build; external llama-server works; all release gates pass |

Optional extensions after core acceptance: modern Windows 11 primary context menu if compatible with packaging; trusted remote inference; optional local STT, semantic search, Playwright and media analysis; additional application adapters and custom quick actions. No automated repair phase exists.

Build packaged smoke artifacts early (phases 2–3 onward) to surface Qt, subprocess and Windows integration failures. Test security boundaries continuously, not only in phase 12.

## Phase 1 progress

- Implemented: project configuration, Python 3.13 venv scripts, direct dependency pins and review, readiness window and CLI, unit/Qt tests, Windows CI and frozen smoke workflow.
- Verified: Windows tests (run 51818722496) and frozen smoke build (run 51818722501) both succeeded, including setup and pip check. Phase 1 accepted. Full binary distribution license audit remains a release gate.

## Phase 2 progress

- Implemented: per-user app paths, atomic validated settings, SQLite schema v1 and session history, private memory-only sessions, lifecycle logging, no-model workspace and offline help, local target selection, single-instance lock and bounded same-user IPC, isolated frozen smoke test.
- Added tests for settings, database persistence and privacy, malformed requests, workspace and IPC delivery.
- Frozen build passed (51821093905). CI run 51821093944 reported 19 passed, 2 errors because pytest put an oversized parameter-derived test name into a Windows environment variable. Explicit short test IDs added; Windows CI rerun 51821930437 and frozen smoke run 51821930374 both passed. Practical restart/second-process verification remains pending.

## Phase 3 progress (initial inference)

- Implemented bounded GGUF metadata and split filename discovery, conservative projector matching and manual override, safe argv and server option detection, owned loopback authenticated process, health/auth checks, text streaming, cancellation by unload, idle unload, context budgeting and saved/private answers.
- Support report with bounded lifecycle logs, fixed failure categories and safe exception locations; CLI recovery path and user-controlled report export.
- Added fixture tests for model discovery, safe CPU flags, streaming and context budget plus support redaction. Real hardware testing deliberately deferred while maintainer is away; CI remains enabled.
- Added explicit synthetic two-color vision probe, bounded user-selected image attachments, text benchmark, server-reported token metrics when available, and loopback fake HTTP streaming tests. Windows CI 51822700516 and frozen smoke 51822700585 passed; real hardware verification pending.
- Still pending: actual CPU/GPU model smoke tests, native tool capability tests, full fake process lifecycle integration, remote TLS connection profiles, stronger projector compatibility rules, additional hardware settings, tokenizer-based budget, process orphan recovery and real server slot-release validation. Phase 3 is not accepted.

- Advanced inference follow-up: validated batch, microbatch, KV cache, flash attention, mmap, reasoning, sampling, max output and timeout preferences; explicit text-only mode; existing single-model loopback connection (key held in memory); strict JSON probe; socket cancellation separate from unload. Windows tests 51823355560 and frozen smoke 51823355590 passed; real server verification pending. Remaining limitations are not closed by this commit.

## Phase 4 progress (initial Windows integration)

- Explicit install/refresh and remove UI, classic per-user file/folder/background verbs, Desktop and Start menu shortcuts using Windows special folders, frozen initial copy to stable LocalAppData location, source-tree launcher, ownership markers and conflict guards.
- Configurable global hotkey while running, read-only foreground executable lookup, tray open/hide/quit and private clipboard draft. Existing-instance requests focus the workspace. Integration work runs off the GUI thread.
- Static Explorer verbs use Single selection; multi-item drag/drop remains available. Shortcut resolution and application metadata are Phase 5. Registration and clipboard tests use isolated test locations; no live Explorer integration test yet.
- Windows tests 51823967779 passed; frozen build 51823967808 passed. Pending: actual Windows right-click/background/foreground behavior, second-process/manual testing, redirected folders, complete installer wizard, executable replacement and full uninstall (Phase 12). Native Windows 11 primary context menu remains optional. No claims of release readiness.

## Phase 5 progress (initial inspection)

- Deterministic selected-target scope gate, bounded metadata/excerpts, folder sampling with optional limited recursion, raw Windows shortcut target and executable version resources, nearby documentation and limited Office/ODF/ZIP readers.
- No-model inspection preview, automatic evidence gathering before inference, small-context evidence prioritization, latest supplied evidence view and contextual question drafts. Evidence is not yet persistent; read-only scope remains mandatory.
- Added synthetic tests for scope, redaction, bounded previews and prompt evidence. CI and actual Windows application verification pending. Further file readers (including PDF/OCR), more comprehensive installed software inventory/adapters, search, isolation hardening and source persistence remain pending. Phase 5 is not accepted.

- Follow-up: bounded Windows uninstall registry lookup by install directory, stricter excerpt limits and regression tests; verification pending.
