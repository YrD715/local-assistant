@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Run setup.bat first.
    popd
    exit /b 1
)
".venv\Scripts\python.exe" -m local_assistant %*
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
