@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import playwright" >nul 2>&1
  if not errorlevel 1 goto usepy
)
where python >nul 2>&1
if not errorlevel 1 (
  python -c "import playwright" >nul 2>&1
  if not errorlevel 1 goto usepython
)
where py >nul 2>&1
if not errorlevel 1 goto usepy
where python >nul 2>&1
if not errorlevel 1 goto usepython
echo HOLD: Python not found. No installation attempted.
set "rc=2"
goto done
:usepy
py -3 -X utf8 tests\browser_verify.py %*
set "rc=%errorlevel%"
goto done
:usepython
python -X utf8 tests\browser_verify.py %*
set "rc=%errorlevel%"
:done
echo Exit code: %rc%
if "%~1"=="" pause
exit /b %rc%
