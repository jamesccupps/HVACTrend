@echo off
REM Double-click to read every object on the controllers in the equipment map of
REM config\config.yaml and group their points into units (scripts\commission.py). A big
REM controller takes a few minutes. Run it again whenever you change the map: it keeps your
REM selections. Stop HVACTrend first: only one program at a time can use the BACnet port.
REM From a Command Prompt, anything after the name goes to commission.py, for example:
REM   commission.bat --only 1001        one controller, by its device instance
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
".venv\Scripts\python.exe" scripts\commission.py %*
if errorlevel 1 (
  echo.
  echo Commissioning did not finish: see the messages above.
) else (
  echo.
  echo Commissioning finished.
)
pause
