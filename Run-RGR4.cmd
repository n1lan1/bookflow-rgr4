@echo off
cd /d "%~dp0"
where node.exe >nul 2>nul
if errorlevel 1 (
  echo Install Node.js 22 or newer, then reopen this file.
  pause
  exit /b 1
)
where docker.exe >nul 2>nul
if errorlevel 1 (
  echo Install Docker Desktop, start it, then reopen this file.
  pause
  exit /b 1
)
echo Starting and verifying BookFlow RGR4. First build may take several minutes.
node verify_compose.cjs
if errorlevel 1 (
  echo Verification failed. Start Docker Desktop if it is not running.
  echo Send results\compose-verification.json for diagnosis.
  pause
  exit /b 1
)
echo Docker and all 31 HTTP checks passed.
echo Send results\compose-verification.json to finish the report.
start "" "http://127.0.0.1:8080"
pause
