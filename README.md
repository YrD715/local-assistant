# Local Assistant

A free, local-first Windows desktop AI tutor, research assistant and searchable knowledge base. Right-click a file, folder or application shortcut to ask questions about it, or open the desktop launcher to explore saved knowledge. Local Assistant gathers relevant evidence before asking a local model to explain it.

**Status: Phase 1 foundation implemented; Windows verification pending.** A development diagnostics window and CLI are available; chat and model loading are not implemented yet.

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
