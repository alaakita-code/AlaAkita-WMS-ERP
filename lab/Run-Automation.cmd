@echo off
setlocal
where py >nul 2>&1
if not errorlevel 1 goto usepy
where python >nul 2>&1
if not errorlevel 1 goto usepython
echo HOLD: Python 3.10+ not found. No installation attempted.
set "RC=2"
goto done
:usepy
py -3 -X utf8 "%~dp0verify.py"
set "RC=%ERRORLEVEL%"
goto done
:usepython
python -X utf8 "%~dp0verify.py"
set "RC=%ERRORLEVEL%"
:done
echo Exit code: %RC%
pause
exit /b %RC%
