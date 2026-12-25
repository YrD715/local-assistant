# Collecting errors

No manual local testing is required while development continues away from the target PC. Keep CI enabled and distinguish implemented, CI-tested and hardware-tested features.

## From the app

Click **Support report** in the top toolbar. Review, copy or save the JSON. It contains runtime versions, recent bounded lifecycle events, error codes, exception type and source filename/line/function (not exception values). The model engine records startup failure categories (e.g. memory allocation, CUDA, unsupported architecture, projector, process exit), requested hardware/context/thread counts, and HTTP error status. Raw server output is discarded rather than saving prompts, model text, credentials or paths. This can mean some unusual server errors need a separate manually reproduced server log. No automatic upload.

## If the GUI does not launch

From the repository in PowerShell:

```powershell
.\run.bat --support-report | Out-File -Encoding utf8 LocalAssistant-support.json
.\run.bat --doctor
```

Review the resulting file before sharing. Logs live under %LOCALAPPDATA%\LocalAssistant\logs (or explicit development data directory). Support report accepts --data-dir. If Qt/Python dependencies themselves cannot initialize, copy the terminal error from setup.bat or run.bat; the app cannot capture failures that occur before Python starts. The report does not include the database or screenshots. Private conversation contents are not logged. Use the normal user account; no administrator privileges.

## Deferred real hardware verification

After access to the target laptop and desktop is restored, record the actual server version, chosen model/projector (only if comfortable sharing their names), load result, time to first token, cancel/unload behavior, and diagnostic report. Try CPU first, then GPU on compatible builds. Do not post personal paths, prompts or raw logs publicly. CI cannot verify real GGUF compatibility or GPU drivers.

The Text benchmark and Test vision buttons also write nonpersonal measurements and probe outcome to the support report. HTTP rejection status is retained. The vision probe uses generated color swatches only. Attachments and test-generated text are not logged. If vision is inconclusive, the model may still support image input; record the support report and model/build information for later diagnosis.

Advanced settings startup failures, strict JSON probe results and existing-local connection failures are recorded using fixed event codes and source locations. API keys and model IDs are not logged. A cancel event records that the client connection was interrupted, not proof of server slot release.

## Windows integration errors

Use Windows integration > Install / remove integration. If registration fails, capture Support report (SHELL_INTEGRATION_INSTALL_FAILED / SHELL_INTEGRATION_REMOVE_FAILED). Partial owned entries may remain; use the remove operation and retry. Do not delete unrelated registry keys. The support log also records HOTKEY_REGISTRATION_FAILED (another app may own that combination), HOTKEY_SETUP_FAILED, FOREGROUND_LOOKUP_FAILED, FOREGROUND_TARGET_FAILED and IPC_REQUEST_REJECTED. Paths and clipboard text are excluded. Record which action failed and whether it was a file, directory, background or shortcut. Right-click Show more options may be necessary on Windows 11.

Local inspection adds TARGET_INSPECTION_FAILED, SHORTCUT_INSPECTION_FAILED, INSPECTION_SCOPE_SKIPPED and INSPECTION_WORKER_FAILED. A completed model request may report evidence count and limit count only. Evidence excerpts, filenames, full paths and questions are not stored in logs. If a preview fails, record target type (not private file contents) and use Support report.
