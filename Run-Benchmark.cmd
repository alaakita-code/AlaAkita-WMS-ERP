@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 goto usepy
where python >nul 2>&1
if not errorlevel 1 goto usepython
echo HOLD: Python not found.
set "rc=2"
goto done
:usepy
py -3 -B -X utf8 benchmarks\benchmark.py %*
set "rc=%errorlevel%"
goto done
:usepython
python -B -X utf8 benchmarks\benchmark.py %*
set "rc=%errorlevel%"
:done
echo Exit code: %rc%
if "%~1"=="" pause
exit /b %rc%
