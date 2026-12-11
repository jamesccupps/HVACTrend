@echo off
REM Double-click to go through the setup questions again (scripts\configure.py): building
REM name, the network card on the BACnet network, who may open the pages. It asks before
REM replacing your config\config.yaml, and keeps the old one as config.yaml.bak.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo HVACTrend is not installed yet: double-click install.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -S scripts\check_install.py
if errorlevel 4 (
  echo.
  echo HVACTrend's own Python did not start. Double-click install.bat to set it up again.
)
if errorlevel 1 (
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\configure.py %*
if errorlevel 1 (
  echo.
  echo Setup did not finish: see the messages above.
) else (
  echo.
  echo Setup finished.
)
pause
