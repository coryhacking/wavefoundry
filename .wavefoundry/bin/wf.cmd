@echo off
REM Wavefoundry operator CLI -- .wavefoundry\bin\wf.cmd (wave 1p7tz)
setlocal DisableDelayedExpansion
for %%I in ("%~dp0..\..") do set "REPO_ROOT=%%~fI"
if not exist "%REPO_ROOT%\.wavefoundry\framework\scripts\wf_cli.py" goto root_invalid
if exist "%REPO_ROOT%\.wavefoundry\framework\scripts\wf_cli.py\" goto root_invalid
set "CALLER_ROOT=%CD%"
cd /d "%REPO_ROOT%"
if errorlevel 1 goto root_invalid
if /i not "%CD%"=="%REPO_ROOT%" goto root_invalid
if /i not "%~1"=="setup" goto root_ready
if /i "%CALLER_ROOT%"=="%REPO_ROOT%" goto root_ready
set "ROOT_SUFFIX="
if not "%REPO_ROOT:~512,1%"=="" set "ROOT_SUFFIX= [path truncated]"
echo Wavefoundry: launcher working directory "%REPO_ROOT:~0,512%"%ROOT_SUFFIX%; explicit --root overrides the setup target. 1>&2
:root_ready
set "WF_WHERE="
if not defined SystemRoot goto python_find_on_path
if not exist "%SystemRoot%\System32\where.exe" goto python_find_on_path
if exist "%SystemRoot%\System32\where.exe\" goto python_find_on_path
set "WF_WHERE=%SystemRoot%\System32\where.exe"
"%WF_WHERE%" /q $PATH:python3.exe >nul 2>nul
if "%ERRORLEVEL%"=="1" goto python_missing
if not "%ERRORLEVEL%"=="0" set "WF_WHERE="
:python_find_on_path
set "WF_PYTHON3="
for %%I in (python3.exe) do set "WF_PYTHON3=%%~$PATH:I"
if not defined WF_PYTHON3 goto python_missing
if exist "%WF_PYTHON3%\" goto python_missing
if /i "%WF_PYTHON3:~-24%"=="\WindowsApps\python3.exe" goto python_alias_probe
goto python_launch
:python_alias_probe
"%WF_PYTHON3%" -c "import sys" >nul 2>nul
if "%ERRORLEVEL%"=="0" goto python_launch
echo Wavefoundry: the WindowsApps python3 App execution alias cannot run Python. Disable the Python/Python3 App execution aliases in Settings and put a real Python 3.11 or newer python3 on PATH, then retry. 1>&2
exit /b 2
:python_launch
"%WF_PYTHON3%" "%REPO_ROOT%\.wavefoundry\framework\scripts\wf_cli.py" %*
set "WF_EXIT=%ERRORLEVEL%"
if "%WF_EXIT%"=="0" exit /b 0
"%WF_PYTHON3%" -c "import sys" >nul 2>nul
if "%ERRORLEVEL%"=="0" exit /b %WF_EXIT%
echo Wavefoundry: python3 could not start. Diagnose this workstation: 1>&2
echo powershell -NoProfile -File "%REPO_ROOT%\.wavefoundry\framework\scripts\diagnose_python.ps1" 1>&2
exit /b %WF_EXIT%
:python_missing
echo Wavefoundry: required python3 command was not found on PATH. Setup was not started. 1>&2
echo Candidate python command paths below are discovery only, not verified interpreters: 1>&2
if not defined WF_WHERE goto python_hint_on_path
"%WF_WHERE%" $PATH:python.exe 1>&2 2>nul
goto python_diagnose
:python_hint_on_path
for %%I in (python.exe) do if not "%%~$PATH:I"=="" echo "%%~$PATH:I" 1>&2
:python_diagnose
echo Run bounded diagnosis without Python or MCP: 1>&2
echo powershell -NoProfile -File "%REPO_ROOT%\.wavefoundry\framework\scripts\diagnose_python.ps1" 1>&2
echo If policy blocks diagnosis, give IT the command/path/error; do not bypass policy or reseed this checkout. 1>&2
exit /b 2
:root_invalid
echo Wavefoundry: cannot establish the launcher project directory. Setup was not started. Use the launcher inside the intended project. 1>&2
exit /b 2
