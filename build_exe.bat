@echo off
rem Builds dist\RetroCompanion.exe (needs Python; run this file on Windows by double-clicking it).
python -m pip install pyinstaller -r requirements.txt || goto :eof
python -m PyInstaller --onefile --noconsole --name RetroCompanion --add-data "companion/web;companion/web" --collect-all webview run.py
echo.
echo Done. The program is dist\RetroCompanion.exe
pause
