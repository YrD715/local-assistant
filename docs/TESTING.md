# Test and release plan

All tests are planned; no results yet. Use pytest, synthetic fixtures, fake llama-server and mocked network/providers for CI without downloading models. Candidate pytest-qt for GUI tests. Add Windows x64 Python 3.13 CI; run actual CPU/GPU and frozen application tests on representative Windows machines. Pin compatible dependencies after verification.

| Area | Required cases |
|---|---|
| Setup | Existing Python 3.13, missing Python, .venv explicit, paths with spaces/Unicode, offline dependency error |
| GGUF | Single/split, missing shard, text-only, unique/ambiguous/incompatible mmproj, external disk missing, bounded invalid header |
| Server | Missing PATH, CPU/GPU flags, unsupported options, port collision, startup timeout, SSE stream, stop/retry, crash, external server not killed |
| IPC/shell | Single instance race, stale lock, multiple selections, shortcut targets, background folders, Unicode/quotes, focus fallback, unauthorized/malformed IPC |
| Inspection | Portable/installed/store/unknown app, denied paths, corrupt docs, large files, reparse points, archive traversal/bombs, no macro/script execution |
| Research | Offline, timeouts, blocked provider, redirects, SSRF/DNS cases, cycles, version mismatch, hostile pages, invalid citations, cache expiry |
| Knowledge | Migrations, FTS ranking, stale facts, user corrections, private mode, interrupted write, quota, backup/restore, unsafe import |
| Jobs/vision | Incremental scan, missing/changed file, resume, duplicate distinction, OCR optional, coverage, cancellation, foreground chat priority |
| Tutoring/UI | Quick actions, no model, streaming, guided steps, UIA partial, capture consent, text scaling, keyboard navigation, no click automation |
| Security | Model/web/file prompt injection, tool schema/scope, shell denial, no uploads, credential redaction, no external file modification |
| Packaging | Single-file Qt startup without Python, external llama-server DLL environment, standard user install/repair/uninstall, own registry cleanup, update/rollback and data preservation |

## Acceptance runs
Use a modest 16 GB CPU-only laptop with a 2–4B supported model and a GPU desktop with a larger user-selected model. Test cold start, repeated question (cache reuse), Krita-like version-specific tutorial, active-window help, folder with many images, web citations, offline operation and model failure. Record tokens/s, prompt/image latency, peak memory where measurable, UI responsiveness, cache reuse, retrieval quality, model limitations and observed errors. Set performance targets based on measured hardware, not invented speed estimates.

Release requires mandatory features working, no critical security/data-loss bugs, documentation accurate, clean Windows one-file smoke test, dependency license review, published source/build instructions/checksum, and all applicable tests recorded. Optional dependencies may be absent; UI must accurately report unavailable features.
