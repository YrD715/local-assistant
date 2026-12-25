# Implementation roadmap

Planning baseline accepted. Phase 1 Windows CI and development frozen smoke build passed. Phase 2 implementation is present, verification pending. Phases 3–12 remain pending; keep this file current with actual commits and verification. The target is the full product, not a minimal chatbot.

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
- Pending: Windows CI/frozen smoke results and practical restart/second-process verification. No model loading, answers, Explorer integration, or knowledge indexing yet. Do not mark Phase 2 accepted until verified.
