# Accepted architectural decisions

Baseline: 2026-12-25. These are design choices, not claims of implementation or compatibility testing.

| ID | Decision | Rationale / trade-off |
|---|---|---|
| ADR-01 | Python 3.13.x x64, PyQt6, Windows 11 first | Match installed development Python; verify all dependencies rather than downgrade |
| ADR-02 | GPL-3.0-only | Free PyQt6 distribution uses GPLv3; audit all third-party distribution terms |
| ADR-03 | External llama-server on PATH, selectable model | No duplicated model downloads; backend depends on user's build |
| ADR-04 | Deterministic Python first, optional model tools | Core workflows must work on small 1–4B models; quality still model dependent |
| ADR-05 | Read-only computer tutor | Maintainer explicitly excludes automated repairs; no shell/click/write capability |
| ADR-06 | Classic Explorer verbs + active-window hotkey | Per-user and single-file friendly; modern primary menu is optional because of Windows integration complexity |
| ADR-07 | DDGS default, SearXNG configurable, manual fallback | Free and no mandatory account; provider uptime not guaranteed |
| ADR-08 | SQLite FTS5 first | Low resource, searchable and offline; optional semantic embeddings only |
| ADR-09 | AppData and single managed instance | Stable per-user installation, persistence, no repeat model loads |
| ADR-10 | PyInstaller one-file, own installer, opt-in updates | Easy distribution; external llama-server and models remain required for inference |
| ADR-11 | No telemetry, no required paid service | Local-first privacy; explicit web and remote inference consent |
| ADR-12 | Provenance + invalidation, not answer cache alone | Reuse evidence while preventing stale/hallucinated claims from becoming verified facts |

Open validation items (not unresolved product decisions): Python 3.13 wheel/license compatibility for candidate and optional packages; server feature differences; specific small-model quality and CPU performance; Windows multi-selection/focus/packaged-app behavior; free provider throttling; frozen subprocess DLL handling; optional native menu integration feasibility; unsigned installer warnings. Record empirical results and fallback behavior as phases progress.

Decision changes must be recorded here with rationale and impact. No automated repair capability may be introduced under a different name.
