@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" goto validate_venv
where py.exe >nul 2>&1
if errorlevel 1 goto fallback_python
py -3.13 -c "import sys, struct; assert sys.version_info[:2] == (3, 13) and struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 goto fallback_python
py -3.13 -m venv .venv
if errorlevel 1 goto failed
goto validate_venv
:fallback_python
python -c "import sys, struct; assert sys.version_info[:2] == (3, 13) and struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 goto wrong_python
python -m venv .venv
if errorlevel 1 goto failed
:validate_venv
".venv\Scripts\python.exe" -c "import sys, struct; assert sys.version_info[:2] == (3, 13) and struct.calcsize('P') == 8 and sys.prefix != sys.base_prefix"
if errorlevel 1 goto wrong_venv
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements-dev.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m local_assistant --doctor
if errorlevel 1 goto failed
echo Setup complete. Run run.bat or test.bat.
popd
exit /b 0
:wrong_python
echo Python 3.13 64-bit is required. Install it or make it available through py or PATH.
goto failed
:wrong_venv
echo Existing .venv is not a Python 3.13 64-bit virtual environment. Rename it and rerun setup.
goto failed
:failed
echo Setup failed. Review the error above. Existing files and models were not deleted.
popd
exit /b 1
