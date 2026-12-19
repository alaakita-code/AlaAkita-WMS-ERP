@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 goto usepy
python -B -X utf8 verify_release.py
goto done
:usepy
py -3 -B -X utf8 verify_release.py
:done
set "rc=%errorlevel%"
echo Exit code: %rc%
pause
exit /b %rc%
