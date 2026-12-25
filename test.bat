@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Run setup.bat first.
    popd
    exit /b 1
)
".venv\Scripts\python.exe" -m ruff check local_assistant tests
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pytest %*
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
:failed
popd
exit /b 1
