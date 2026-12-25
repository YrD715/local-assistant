# Development guide

Phase 1 foundation now exists. The layout below includes the full planned modules; only the foundation packages and scripts exist today. Other modules are added when they have working implementations.

```text
local-assistant/
  README.md
  AGENTS.md
  LICENSE
  CHANGELOG.md
  pyproject.toml
  requirements.txt
  requirements-dev.txt
  .gitignore
  setup.bat
  run.bat
  build.bat
  LocalAssistant.spec
  local_assistant/
    __main__.py
    bootstrap.py
    ui/ core/ inference/ agents/ tools/
    inspection/ adapters/ research/ knowledge/
    indexing/ file_readers/ vision/ speech/
    security/ jobs/ windows/ installation/ resources/
  tests/
    unit/ integration/ fixtures/ packaging/
  docs/
  .github/workflows/
    tests.yml
    build-windows.yml
```

Target setup on Windows: py -3.13 -m venv .venv, then use .venv\Scripts\python.exe -m pip for dependency installation and .venv\Scripts\python.exe -m pytest for tests. Batch launchers must resolve their own directory, use the venv interpreter directly and return meaningful exit codes. Do not use global pip. Use Python 3.13 x64, no downgrade. Pin reproducible versions after verifying Windows wheels and license compatibility.

Candidate core dependencies: PyQt6, HTTPX, Pillow, ImageHash, pywin32, psutil, pywinauto, Beautiful Soup, Trafilatura, DDGS, pypdf and suitable bounded document parsers (python-docx, openpyxl, python-pptx, ODF support). Use standard library SQLite, hashing and parsing where appropriate. PyInstaller, pytest, pytest-qt and lint/type-check tools for development. Optional OCR, local Whisper, Playwright and semantic search only after capability and license validation. No paid dependencies or mandatory extra models.

Keep dependency surface small, document optional features, prefer typed records and dependency injection for server/network/filesystem tests. Never commit .venv, model weights, databases, user documents, captures, credentials, logs, build artifacts or local settings. Add appropriate .gitignore in phase 1.

Use small focused commits; update roadmap and relevant documentation with evidence, decisions and test results. CI should test Python 3.13 Windows and build frozen smoke artifacts early. Release tags and changelog describe verified changes and known limitations.

## Current development commands

From the repository root in PowerShell: `.\setup.bat`, `.\run.bat`, `.\test.bat`, `.\build.bat`. Setup installs direct runtime/dev pins via wheels in .venv, checks the dependency graph with pip check, and runs the CLI doctor. A missing llama-server is informational until the inference phase. No global install and no model downloads. Run `.\run.bat --doctor` independently for the readiness report.

Windows CI runs the same scripts. The frozen smoke workflow checks the GUI event loop and runtime using an explicit JSON report. No production executable is published by CI at this phase. See DEPENDENCIES.md for the preliminary license/compatibility review.

## Phase 2 workspace

The default GUI now uses ui/application.py and ui/main_window.py; the original readiness window remains available via Diagnostics. Core settings, paths, target envelopes and session store live under core; Qt local IPC under windows. A standard launch uses the user's local app data. `run.bat --data-dir "C:\temporary\la-test"` creates an explicit isolated development profile, and `--target` (repeatable) and `--private` exercise target delivery. Frozen `--smoke-report` uses temporary isolated data and never touches real sessions. No inference or public-web work is performed.
