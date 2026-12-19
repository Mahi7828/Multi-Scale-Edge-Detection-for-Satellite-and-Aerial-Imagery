@echo off
REM Builds a single-file Windows program: dist\EdgeDetector.exe  (needs internet once for pip)
cd /d "%~dp0"
python -m pip install -q -r requirements.txt pyinstaller
python -m PyInstaller --onefile --windowed --name EdgeDetector edge_gui.py
echo Done. Find EdgeDetector.exe in the dist folder.
pause
