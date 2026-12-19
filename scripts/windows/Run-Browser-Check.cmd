@echo off
setlocal
call "%~dp0..\Run.cmd" browser-check %*
set "rc=%errorlevel%"
echo Exit code: %rc%
if "%~1"=="" pause
exit /b %rc%
