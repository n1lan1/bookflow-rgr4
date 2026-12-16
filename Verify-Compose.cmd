@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 verify_deployment.py --docker
) else (
  python verify_deployment.py --docker
)
echo.
echo Results: results\compose-verification.json
pause
