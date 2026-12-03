@echo off
cd /d "%~dp0"
if exist "dist\RadioClient\RadioClient.exe" (
    start "" "dist\RadioClient\RadioClient.exe" %*
    exit /b
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m radio_sim.client --gui %*
    exit /b
)
echo Install the dependencies as shown in README.md.
pause
exit /b 1
