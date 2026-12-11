@echo off
REM Double-click to find the BACnet controllers on your network: each one's instance number,
REM address, name, vendor and model (scripts\discover.py --identify).
REM Stop HVACTrend first (close its window, or stop the service): only one program at a time
REM can use the BACnet port.
REM From a Command Prompt, anything after the name goes to discover.py instead, for example:
REM   discover.bat --directed 192.0.2.10        ask one controller directly
REM   discover.bat --devices-only               just instances and addresses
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
if not exist "config\config.yaml" (
  echo There is no config\config.yaml yet: double-click configure.bat first.
  pause
  exit /b 1
)
if "%~1"=="" (
  ".venv\Scripts\python.exe" scripts\discover.py --identify
) else (
  ".venv\Scripts\python.exe" scripts\discover.py %*
)
if errorlevel 1 (
  echo.
  echo Discovery did not finish: see the messages above.
) else (
  echo.
  echo Discovery finished.
)
pause
