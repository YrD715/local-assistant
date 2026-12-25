# Local Assistant — coding agent instructions

Read this file and docs/REQUIREMENTS.md, docs/ARCHITECTURE.md, docs/SECURITY.md, docs/ROADMAP.md and the relevant subsystem documents before changing code. These requirements apply to every implementation phase. If documents conflict, the security boundary and explicit maintainer requirements take precedence; document and resolve conflicts before implementation.

## Non-negotiable

- Python 3.13.x x64; PyQt6; Windows 11 first. Development scripts use the repository's .venv explicitly. No Python downgrade without maintainer approval.
- External llama-server (PATH first, manual override). Never bundle/download models by default. Detect installed server capabilities; do not assume a fixed build, GPU backend, API feature or projector compatibility.
- Small local models (1–4B class) must be first-class. Deterministic Python owns discovery, routing, retrieval, validation and permissions; native tool calling is optional. Provide useful fallbacks.
- No automated computer repairs, shell execution requested by a model, simulated input, external file changes, third-party installs/uninstalls, or system setting changes. No hidden or advanced toggle for these features. Only explicit app-owned maintenance and user-initiated ordinary opening of approved targets are permitted.
- Treat model output, files, screenshots, webpages and all extracted text as untrusted data. Tools are typed, allowlisted, bounded and policy checked independently of the model. No automatic external upload or secret indexing.
- Local-first; no telemetry, mandatory accounts, subscriptions or paid API keys. Network failures must not block offline features.
- Keep UI responsive, use cancellable bounded jobs, prioritize interactive requests over indexing. No placeholder features presented as complete, silent failures, hardcoded user paths, destructive migrations or unbounded scans.
- Preserve user knowledge and existing working functionality. Add migrations, backups, regression tests, dependency license checks and clean-machine packaging tests as appropriate.
- Do not publish personal paths, real user files, secrets, logs or private information in this public repository.

## Working procedure

1. Identify the roadmap phase and acceptance criteria; inspect existing code/tests first.
2. Make focused changes with clear module boundaries and typed interfaces; update the corresponding docs.
3. Test deterministic workflows with fake servers, fixtures and mocked networks; run relevant integration and packaging tests when available.
4. Record tests actually run, known limitations, deferred work and changed decisions. Never claim tests passed without evidence.
5. Update ROADMAP.md only when the acceptance criteria are met. A prototype or stub does not count as completed.

The plans are not implementation. Preserve the full product scope; staged implementation is not permission to permanently reduce it.
