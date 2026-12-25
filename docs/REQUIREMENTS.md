# Product requirements

Status: accepted design baseline; all features planned, not implemented. MUST denotes release requirements unless explicitly marked optional. See ROADMAP.md for delivery order.

## R1 — Entry points and sessions
- Per-user File Explorer context commands for files, directories, directory backgrounds and desktop backgrounds, including shortcuts, executables, documents, archives and unknown types. Support multi-selection where Windows supplies it; otherwise explain limits and offer drag-and-drop.
- Resolve .lnk and .url safely without running them. Preserve selected and resolved paths, target type and version. Handle portable, external-drive, traditional installed and packaged applications when resolvable.
- Existing instance receives new target, shows/focuses the relevant session and retains other sessions. Taskbar notification fallback if Windows prevents foreground activation.
- Desktop and Start menu launchers, tray access, configurable global hotkey for active-window/pointed-element assistance, clipboard capture on request, drag-and-drop. No injection into arbitrary third-party context menus. Native Windows 11 primary menu optional; classic menu required.

## R2 — Interface and teaching
- PyQt6 chat, session tabs/history, streaming answers, stop/retry, attachment picker, target identity/version, model status, source viewer and settings.
- Context-sensitive working quick actions: what does this do, what should I know, teach me, troubleshoot, explain current window, research, summarize, compare and folder/image search as relevant.
- Simple and advanced modes sharing the same capabilities. Adjustable text size, keyboard navigation, accessible labels, pin-on-top, copyable steps/commands, explanations of terms, read aloud via installed Windows voices.
- Walk-through mode: one step at a time, user confirms progress, optionally inspect current window to check progress; never click controls. Highlight screen regions only if reliably located and user requested.
- Built-in offline help and diagnostics usable without any model. Optional local speech recognition, no compulsory speech downloads.

## R3 — Inference
- GGUF picker, split model support, same-folder mmproj detection with compatibility ranking and explicit ambiguous choice. Persist override. Verify actual text/vision capabilities; text-only fallback.
- Managed external llama-server via PATH or explicit path; optionally connect to existing user-configured endpoint. Loopback by default. Unique port, health/startup timeout, ownership, logs, crash recovery, graceful cancellation and idle unload.
- CPU, GPU, hybrid, auto profiles; adjust context, CPU threads, batch, offload layers, projector offload, KV cache, flash attention, sampling, max output, reasoning and memory options when supported. Advanced arguments validated against policy.
- Benchmark speed, memory and supported capabilities. Small models must perform core workflows without native tool calling. No mandatory second model.

## R4 — Local evidence
- Generic application inspection: identity, publisher, version, path, install metadata, local help, supported formats, plugin/config/log locations and process/window state where accessible. Select relevant files, never dump entire install trees.
- Optional application adapters (e.g. Krita, GIMP, Blender, LibreOffice, VS Code, Godot, browsers, ComfyUI, LM Studio); generic fallback always works.
- Active-window identification, Windows UI Automation read-only tree, user-initiated screenshot (window/region/full desktop), optional vision interpretation; use accessibility text first on CPU.
- Read-only file readers: TXT/Markdown, PDF including optional OCR, DOCX/ODT, XLSX/CSV, PPTX, common images, SVG, JSON/XML/YAML, code/scripts, ZIP and relevant logs. Unknown formats receive useful metadata and limitations. Audio transcription/video sampling optional.
- Folder inventory, bounded recursive search, metadata filters, duplicate hashes, visual similarity, document search and comparisons. Handle permissions, symlinks/reparse points, offline drives and large files gracefully.

## R5 — Image and folder catalog
- Incremental fast metadata scan and optional deep image/document analysis; configurable recursion, quotas, pause/resume/cancel, progress, job persistence and selected reanalysis.
- Store filename/path, dates, dimensions, EXIF when permitted, hashes, optional thumbnails, OCR, AI descriptions and tags with provenance. Exact and perceptual duplicates clearly distinguished.
- Natural-language search over indexes, metadata and optional vision verification; gallery with user-open/reveal actions. Examples: cats, handwritten recipes, blurry photos, screenshots, Christmas decorations, dates, readable text. Indicate unprocessed files and uncertain matches; never imply exhaustive vision results when only metadata is indexed.
- Optional watch of explicitly selected folders; never scan whole computer by default.

## R6 — Research
- Offline, automatic, always-research and deep modes; configurable page/query/time/token/depth budgets.
- Free DDGS default, configurable SearXNG and manual URL/browser fallback; no API key required. Fetch actual pages, read text/PDF, follow relevant links, cross-check version-specific documentation, cite source URL/title and retrieval date.
- Prefer official version-matched documentation. Optional Playwright for JavaScript-heavy sites with explicit user installation; no login/captcha bypass. Clear errors and stale cache indicators.

## R7 — Persistent knowledge and dashboard
- SQLite + FTS5; optional semantic retrieval, never required. Separate computer/app profiles, file/folder indexes, sources, extracted facts, AI inferences, user-confirmed facts, conversations, preferences, tutorials and troubleshooting outcomes.
- Retain provenance, versions, model identity, freshness and invalidation fingerprints. Never elevate an unsupported answer to verified fact.
- Desktop dashboard: applications, folders, image gallery, conversations, knowledge, research, jobs, model profiles, diagnostics, maintenance; search, edit, remove, reverify, reindex, export, import, backups and restore of assistant-owned data.
- Private sessions do not persist conversation content, captures or derived knowledge. Configurable cache/data retention and storage quotas; no telemetry.

## R8 — Safety and distribution
- Strictly read-only toward the host and user files; no automatic repairs, shell, simulated input, downloads/install of third-party programs, external modification or deletion. Explicit user open/reveal actions are permitted; app-owned installation/settings/data maintenance only.
- Explicit permissions for scope, captures, and network access; minimize query data, no automatic upload of local files or credentials. Policy enforcement outside model.
- Single-file PyInstaller executable, per-user install/repair/uninstall/portable mode, classic context menus, desktop/start shortcuts, no admin, external models and llama-server, opt-in updates, preserve data by default.
- Free and GPL-compatible dependencies, no required subscription, telemetry or account; documented third-party licenses.

## R9 — Responsiveness and reliability
- Nonblocking UI, cancellation, priority scheduling, bounded parsing/network/scan operations, streaming, resource monitoring, context budgeting, summaries and actionable errors.
- Retain functionality in offline, text-only, CPU-only, no-model and failed-provider conditions where applicable. Report model and evidence limits honestly.
- Automated tests and clean Windows packaging smoke tests throughout development. No release claims until verified.
