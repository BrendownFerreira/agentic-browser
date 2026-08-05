@echo off
setlocal
set "HOME_SKILL=%USERPROFILE%\.agentic-browser\skill\scripts\ab.py"
set "REPO_SKILL=%~dp0..\skill\scripts\ab.py"
if exist "%HOME_SKILL%" (
  python "%HOME_SKILL%" %*
  exit /b %ERRORLEVEL%
)
if exist "%REPO_SKILL%" (
  python "%REPO_SKILL%" %*
  exit /b %ERRORLEVEL%
)
echo agentic-browser: skill scripts not found. Re-run install. 1>&2
exit /b 1
