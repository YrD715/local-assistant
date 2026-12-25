# Local Assistant

A free, local-first Windows desktop AI tutor, research assistant and searchable knowledge base. Right-click a file, folder or application shortcut to ask questions about it, or open the desktop launcher to explore saved knowledge. Local Assistant gathers relevant evidence before asking a local model to explain it.

**Status: Phase 5 initial target inspection implemented; hardware verification pending.** Phase 1 Windows tests and frozen smoke build passed. Phase 2 frozen build passed; its CI test-ID issue is addressed. The workspace includes local model loading, text streaming and support reporting. Explicit image attachments after a successful synthetic vision test and a text benchmark are implemented; real model verification is pending. Initial Explorer integration is implemented; indexing and web research are not yet available.

## Planned capabilities

- Context-aware assistance from File Explorer, desktop shortcuts, drag-and-drop, clipboard and an active-window hotkey.
- Local GGUF inference via external llama-server on PATH, automatic compatible mmproj discovery, CPU and GPU profiles.
- Beginner-friendly PyQt6 interface, guided learning, optional screenshots and accessibility inspection.
- Read-only application, file, folder and image analysis; searchable incremental indexes.
- Free web research that reads pages and follows relevant links, with citations and cached findings.
- Persistent knowledge, conversations, tutorials, model profiles and a management dashboard.
- Single-file Windows executable and per-user installation, with no required paid service, account or telemetry.

The assistant **never performs computer repairs, executes AI-generated commands, clicks other applications' controls, modifies external files or changes system settings**. It teaches the user how to perform tasks. It manages only its own installation and data.

## Design documents

- [Requirements](docs/REQUIREMENTS.md) — product scope and acceptance criteria
- [Architecture](docs/ARCHITECTURE.md) — components, workflows and interfaces
- [Roadmap](docs/ROADMAP.md) — implementation milestones
- [Security](docs/SECURITY.md) — mandatory read-only and privacy boundaries
- [Database](docs/DATABASE.md) — local persistence and retrieval
- [Model support](docs/MODEL_SUPPORT.md) — CPU/GPU, small models and multimodal
- [Research](docs/RESEARCH.md) — online evidence and free providers
- [Testing](docs/TESTING.md) — verification and release gates
- [Packaging](docs/PACKAGING.md) — installation and distribution
- [Decisions](docs/DECISIONS.md) — accepted design choices and limitations
- [Development](docs/DEVELOPMENT.md) — repository conventions and planned workflow
- [Coding agent instructions](AGENTS.md)

Target: Windows 11 x64, Python 3.13.x, PyQt6, externally installed llama-server. Models are selected by the user and never bundled. Licensed under [GPL-3.0](LICENSE).

## Run the development foundation on Windows

Install Python 3.13 x64 and Git, then in PowerShell:

```powershell
git clone https://github.com/YrD715/local-assistant.git
cd local-assistant
.\setup.bat
.\run.bat
```

Run `.\test.bat` for lint/tests, `.\run.bat --doctor` for runtime readiness, or `.\build.bat` for a development-only single-file build. Setup uses the local .venv and does not download models, start llama-server or install shell integration. Missing llama-server is reported, not a setup failure. See [dependency review](docs/DEPENDENCIES.md).

### Current workspace

Open files or folders, drag local selections into the window, create saved or private sessions, record questions, adjust preferences and use offline Help and Diagnostics. Use Settings, Load model and Ask selected session to send a question to a managed local model; Save question only records it. Selected targets are inspected read-only when asking or using Inspect targets. Saved data lives under `%LOCALAPPDATA%\LocalAssistant` and is not encrypted. Private session content remains in memory.

For development testing, `.\run.bat --target "C:\path\to\file"` sends a selected path to the existing assistant instance; `--private` opens an ephemeral session. Explorer registration is available through Windows integration. An explicit `--data-dir` selects an isolated development profile. No third-party app or selected file is executed.

### Error collection

Open **Support report** in the toolbar to preview, copy or save diagnostics without sharing conversation contents. If the GUI cannot start, run `.\run.bat --support-report`. See [support guide](docs/SUPPORT.md).

### Initial inference

Choose a GGUF in Settings, keep CPU for a CPU-only laptop, save, then click Load model. A unique strong same-folder mmproj match is selected automatically; generic or ambiguous candidates require a manual override. Projector loading does not prove image inference: use Test vision to check two synthetic images before attaching a local image to a question. Stop/unload cancels by terminating only the owned server, so reloading is required. Real model validation is deferred; see the roadmap.

Advanced Settings includes batch, KV cache, sampling, memory mapping, reasoning and timeout options. Existing-local connects to a trusted single-model server on 127.0.0.1 without taking process ownership. Test JSON checks strict instruction output. Cancel answer interrupts the client connection; Unload / disconnect is separate. Server-side cancellation behavior remains unverified.

### Windows integration (development)

After updating, rerun setup.bat to install pywin32. Open the normal workspace, then **Windows integration > Install / remove integration** and choose Install / refresh. On Windows 11, right-click a single file or folder (or folder/desktop background) and choose Local Assistant, under Show more options if needed. Desktop and Start menu shortcuts open the workspace. While the app is running, Ctrl+Alt+A selects the foreground executable where accessible; change or disable the shortcut in Settings. Hide to tray keeps the app available. Clipboard assistance opens a private draft and does not automatically send it to a model. Actual Explorer behavior and hardware tests are pending. Remove integration retains the app and knowledge. Initial raw shortcut resolution and executable metadata are implemented; deeper application adapters remain pending.

### Local target evidence

Open or right-click a target, then use Inspect targets for an offline preview or Ask selected session for an AI answer using collected evidence. The content checkbox controls excerpts, and recursive folder sampling is optional. Last evidence shows the latest request's evidence in memory. Supported previews include common text/code/config formats, limited Office/ODF documents and ZIP listing; PDF/OCR and detailed app adapters are pending. See [inspection limits](docs/INSPECTION.md).
