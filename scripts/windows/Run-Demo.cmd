@echo off
setlocal
call "%~dp0..\Run.cmd" demo %*
set "rc=%errorlevel%"
echo Exit code: %rc%
if "%~1"=="" pause
exit /b %rc%
