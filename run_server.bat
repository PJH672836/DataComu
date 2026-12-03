@echo off
cd /d "%~dp0"
if exist "dist\ChannelServer\ChannelServer.exe" (
    start "" "dist\ChannelServer\ChannelServer.exe" %*
    exit /b
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m radio_sim.server --gui %*
    exit /b
)
echo Install the dependencies as shown in README.md.
pause
exit /b 1
