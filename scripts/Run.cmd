@echo off
setlocal
cd /d "%~dp0.."
if "%~1"=="" goto menu
goto dispatch
:menu
echo 1. Demo
echo 2. Operator
echo 3. Full verification
echo 4. Portfolio verification
echo 5. Browser setup
echo 6. Exit
choice /c 123456 /n /m "Select: "
if errorlevel 6 exit /b 0
if errorlevel 5 (call "%~f0" browser-setup & goto pauseend)
if errorlevel 4 (call "%~f0" release & goto pauseend)
if errorlevel 3 (call "%~f0" verify & goto pauseend)
if errorlevel 2 (call "%~f0" operator & goto pauseend)
if errorlevel 1 (call "%~f0" demo & goto pauseend)
exit /b 2
:pauseend
set "rc=%errorlevel%"
pause
exit /b %rc%
:dispatch
if /i "%~1"=="browser-check" goto browser
:selectpython
where py >nul 2>&1
if not errorlevel 1 goto usepy
where python >nul 2>&1
if not errorlevel 1 goto usepython
echo HOLD: Python not found.
exit /b 2
:browser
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
goto selectpython
:usepy
py -3 -B -X utf8 scripts\run.py %*
exit /b %errorlevel%
:usepython
python -B -X utf8 scripts\run.py %*
exit /b %errorlevel%
