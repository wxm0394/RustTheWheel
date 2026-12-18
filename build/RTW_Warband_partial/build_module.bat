@echo off
echo Building RTW Warband Partial - Factions Module
echo ==============================================

REM Set the export directory to current folder
set EXPORT_DIR=%~dp0

REM Run the factions processor
python run_process_factions.py

echo.
echo Build complete. Output: %EXPORT_DIR%factions.txt
echo.
pause