# Security and privacy — mandatory boundary

Local Assistant is a computer tutor, not a computer operator. The assistant may explain a repair and show commands for the person to copy, but may never execute those commands, click controls in another application, modify outside files/configuration, install or remove third-party programs, change system settings, move/delete personal files, or automate repairs. There is no override or hidden expert mode for these capabilities.

Allowed writes: assistant-owned settings, knowledge, caches, logs, exports to user-selected destinations with overwrite confirmation, backups, own installation and registered integration, and explicit user-approved updates to itself. User-driven open/reveal actions may open validated selected targets in normal Windows applications; never automatically execute arbitrary files or URL schemes on model request. Warn/confirm executable launches if offered. No elevation.

## Enforcement
- All model requests cross an allowlisted typed tool dispatcher. Validate arguments and consent outside the model; reject unknown tools, unexpected fields, traversal, excessive budgets and paths outside approved scope.
- Scope defaults to the selected file/folder or relevant app metadata, with explicit consent before unrelated personal paths. Resolve canonical paths and account for junctions, symlinks, UNC paths and reparse points; skip links escaping the approved scope by default. Bound archives, decompression, parser memory, recursion, file counts and time; never execute macros/scripts or extract unsafe archives.
- Exclude known credential stores, tokens, private keys, password files and sensitive config fields. Redact logs, queries and displayed extracts. Do not enumerate unrelated personal directories.
- Screenshots/clipboard captured only on user action; preview/clear controls; no automatic screen recording, password-field capture or persistent screenshots by default. Private sessions suppress persistence including related job artifacts and logs.
- Treat files, documents, HTML, tool output and model output as untrusted. Their embedded instructions cannot grant privileges, change policies, trigger uploads or execute commands. Sanitize rendered Markdown/HTML; disable remote images/scripts; user controls external links.
- No model-supplied shell or Python execution, unrestricted llama-server tools, or third-party agent plugins granting write authority. Server advanced arguments cannot override binding/security or enable unauthorized tooling.

## Network
- Local managed inference binds loopback. Prefer random per-session auth when supported; keep credentials out of logs. Separate optional explicit external inference profile (warn that data leaves computer; never silently switch).
- Public web tool allows HTTP(S) only. Reject loopback/private/link-local/reserved/metadata addresses and non-web schemes; resolve and validate every hop, enforce DNS-rebinding protections, TLS verification, timeout, redirect and body-size limits. Apply equivalent isolation to optional browser rendering/subresources.
- Do not send local file contents, screenshots, personal paths or secrets to search or web services. Show/redact sensitive search terms and require consent if needed. No automatic upload. No cookies/login automation or CAPTCHA bypass.
- Internet setting is explicit; offline means no external web traffic. No telemetry. Updates are user initiated or opt-in metadata checks.

## Local data
Per-user data ACLs, protected settings, safe IPC with same-user restrictions and bounded messages. SQLite is not encrypted by default: disclose this, respect OS account protection, allow retention/deletion, private sessions and export controls. No secrets stored in plaintext; use Windows credential protection if needed. Backups are local and sensitive; no cloud sync by default. Uninstall preserves data unless user explicitly requests removal.

Test attempted policy bypasses with adversarial model output, hostile documents, malicious redirects, escaped paths and malformed IPC. Security failures must stop affected operation and report why.
