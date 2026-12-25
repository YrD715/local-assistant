# Architecture

## Component boundaries

```mermaid
flowchart TD
    E[Explorer / hotkey / desktop launcher] --> I[Single-instance IPC]
    I --> U[PyQt6 UI and sessions]
    U --> O[Deterministic orchestration]
    O --> P[Permission and budget policy]
    P --> T[Typed read-only tools]
    T --> W[Windows inspection and readers]
    T --> R[Research and link traversal]
    T --> K[Knowledge retrieval and indexes]
    O --> C[Context builder]
    T --> C
    C --> L[llama-server client]
    L --> S[External llama-server]
    O --> J[Priority job scheduler]
    J --> K
    K --> D[(SQLite / FTS5)]
    O --> U
```

Python 3.13 with PyQt6. GUI thread owns widgets; I/O, inference streaming, indexing and parsing run in bounded workers. Use signals for UI updates and cooperative cancellation. A dedicated persistence worker or carefully managed per-thread SQLite connections own transactions. No worker may invoke UI widgets directly.

## Modules
| Package | Responsibility |
|---|---|
| ui | Chat, tabs, quick actions, dashboard, settings, guided learning, accessibility |
| core | Typed target/session/evidence records, settings, orchestration, lifecycle |
| inference | GGUF discovery, capability probes, llama-server process, streaming, profiles |
| agents | Deterministic routing and optional validated model-assisted planning |
| tools | Typed read-only tools, schema validation, bounded results |
| inspection, adapters | Local target/application/file metadata, extensible app adapters |
| windows | Shell integration, shortcuts, active-window/UIA read, IPC, hotkeys |
| research | Search adapters, safe fetch, extraction, graph traversal, citations |
| knowledge | SQLite migrations, retrieval, provenance, invalidation, export |
| indexing, file_readers, vision | Inventory, parsing, hashing, OCR, thumbnails, image catalogs |
| jobs | Persistent bounded priority queue, checkpoints, cancellation |
| speech | Windows TTS and optional local recognition |
| security | Policy, scope, network validation, redaction |
| installation, resources | App-owned installer, launcher, offline help, assets |

## Request lifecycle

1. Normalize an IPC target envelope (request ID, origin, paths, captured window identity when applicable) and validate it. Deduplicate requests; retain selection context. Resolve shortcuts as data.
2. Create or resume a target session. Collect lightweight facts deterministically; display actual readiness and progress.
3. Derive intent from quick action or question using predictable routes first, optional model classification second. Retrieve relevant local facts, file hits and prior context. Ask for missing permissions, not arbitrary access.
4. If web mode permits and evidence is missing/stale, run bounded research. Gather real sources. If screenshot requested, collect accessibility information and/or a user-authorized capture.
5. Build token-budgeted context with source IDs, version, uncertainty and untrusted evidence delimited. Reserve space for response; trim low-ranked evidence rather than overflow context.
6. Send to model with streaming. Model tool requests are optional, schema validated, scope checked and bounded; never executed as code. On malformed requests use deterministic fallback or report the limit.
7. Render answer with resolved citations from evidence IDs (not fabricated URLs), progress and limitations. Save only allowed data; record user-confirmed outcome separately.

## Interfaces
Target: id, kind, selected/resolved path, stable identity, version, observation time, access scope. Evidence: id, type, source locator, excerpt/structured facts, observed time, fingerprint, trust category, confidence status. ToolRequest: name, typed arguments, session scope, budget; ToolResult: typed data, evidence IDs, status, truncation and error. All interfaces remain backend-independent and testable with fixtures.

Tool registry: inspect_target, list_directory, find_files, read_file, inspect_application, inspect_window, capture_screen (user initiation required), analyze_image, search_web, open_webpage, extract_links, search_knowledge, system_info, read_logs, compare_files. Persistence proposals go through validated knowledge service, not direct model DB writes. No command runner, repair adapter, arbitrary Python execution or model-driven clicks.

## Operational design
- One per-user instance: QLocalServer/QLocalSocket with same-user access, bounded/versioned messages and acknowledgement; use a lock and handle stale endpoints safely. Secondary invocation exits after delivery.
- One managed model by default; prioritize interactive requests. Low-priority indexing yields between units and checkpoints. Model changes coordinate cancellation and unload; existing external endpoints are never killed.
- Process lifecycle: discover -> validate -> start -> health/capability probe -> ready -> stop/fail. Support no-model mode. Use explicit argument arrays, no shell. Manage own child only.
- Windows inspector should tolerate inaccessible/UWP/elevated windows and return partial evidence. Never elevate automatically. App adapters add read-only knowledge, not privileged actions.
- Separate local inference HTTP client from public web client. No tool may repurpose public web fetch to access the model endpoint or local network.
- App-owned state changes use transactions, atomic replacement and backups. Diagnostic logs redact secrets and personal paths where feasible.

See MODEL_SUPPORT, DATABASE, RESEARCH, SECURITY and PACKAGING for subsystem contracts.
