# Windows packaging and installation

Target Windows 11 x64, Python 3.13.x development, PyQt6. PyInstaller one-file windowed executable (LocalAssistant.exe); Python and mandatory Python dependencies bundled, llama-server and GGUF/mmproj external. Test frozen builds early. Candidate PyInstaller version must explicitly support 3.13 and Qt; pin after verification.

## Per-user layout
```text
%LOCALAPPDATA%\LocalAssistant\
  LocalAssistant.exe
  settings.json
  data\knowledge.db
  cache\thumbnails\
  cache\webpages\
  cache\documents\
  cache\screenshots\
  logs\
  backups\
  exports\
  updates\
```
Use Windows known-folder APIs for LocalAppData, desktop (may be redirected), Start menu. Never write durable data to PyInstaller temporary extraction directory. Portable mode explicitly selects a writable data directory; it need not register shell entries. External model paths remain unchanged.

## Installation
First-run wizard: choose install or portable; copy to stable per-user location, register owned classic Explorer verbs (files, Directory, backgrounds, applicable shortcuts), create desktop and Start menu shortcuts; discover llama-server, pick GGUF/projector, choose hardware profile, test and set internet preference. No admin. Quote executable/path arguments safely; pass paths as data, not shell strings. Support user-run repair of only own integration and explicit uninstallation; preserve knowledge unless user asks to remove it. Remove only owned keys/shortcuts; track exact registrations. Handle running EXE replacement with a controlled app-owned update handoff.

Classic context menus are the required distribution route; Windows 11 may place them under Show more options. Native primary menu is optional and may require IExplorerCommand/application identity and additional registration/package artifacts; no mandatory extra binary unless explicitly revisiting the single-file constraint. Arbitrary third-party in-app menu injection is excluded.

## Build and releases
Development setup.bat creates .venv with Python 3.13; run.bat and build.bat call that interpreter explicitly. Use a versioned PyInstaller spec, include Qt plugins/assets/offline help/license notices, validate imports and optional-feature discovery. Restore appropriate library/DLL search environment before starting external llama-server; avoid bundled DLL conflicts and restore own state safely. Test clean standard-user Windows account without Python, CPU and GPU server paths, spaces/Unicode, offline, missing dependencies and uninstall.

Publish checksums, corresponding source and reproducible build instructions, GPLv3 and third-party notices. Unsigned EXE may trigger SmartScreen; explain rather than disable Windows protections. Updates opt-in, never forced; obtain releases from canonical repo, verify artifact integrity and authenticity where available (checksum alone is not authentication), backup data before migration, rollback path, no arbitrary downloaded code execution. Optional speech/browser/OCR dependencies are user-managed and not mandatory.

## Initial integration implementation (Phase 4)

The Windows integration menu offers explicit Install / refresh and Remove operations. No integration is installed automatically. Frozen first install copies the executable to LocalAppData/LocalAssistant/LocalAssistant.exe, verifies SHA-256 equality and refuses to replace a differing existing executable; updates and full executable removal remain Phase 12. Source-tree shortcuts use the repository's absolute launch_local_assistant.py with the venv pythonw.exe. They require the source directory and venv to remain in place.

Classic static verbs under HKCU Software/Classes support * files, Directory, Directory Background and DesktopBackground. File/folder verbs specify Single; multi-select via drag/drop. Quoted target placeholders are data; directory arguments append a dot to avoid a trailing backslash escaping a quote. Desktop/Programs paths come from WScript.Shell.SpecialFolders. Registry and shortcut ownership markers protect unrelated entries; a conflicting item is left untouched. An interrupted or failed operation may leave partial owned integration; retry/remove using the menu. Removing integration retains the installed executable, models, database and settings. Paths containing percent signs are rejected for static-verb safety. No administrator access, shell command execution, startup registration or file association defaults are required.

Normal profiles enable the configured global hotkey while running; isolated development profiles and frozen smoke tests do not register hotkeys or enable installation. The initial installer is not a release wizard.
