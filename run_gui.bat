@echo off
REM Launcher for the GNR 607 edge detector GUI (Windows)
cd /d "%~dp0"
title GNR 607 edge detector - keep this window open

set PY=
python -c "import sys" >nul 2>nul && set PY=python
if "%PY%"=="" py -c "import sys" >nul 2>nul && set PY=py
if "%PY%"=="" goto nopython

%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 goto notk

echo Checking required libraries (first run needs internet and takes about a minute)...
%PY% -m pip install -q -r requirements.txt
if errorlevel 1 goto pipfail

echo Starting the program...
%PY% edge_gui.py
if errorlevel 1 goto crashed
exit /b 0

:nopython
echo.
echo Python was not found on this computer.
echo Install Python 3 from https://www.python.org/downloads/ and TICK "Add python.exe to PATH" on the first screen.
echo See README.md section 3 for the steps.
pause
exit /b 1

:notk
echo.
echo This Python has no tkinter (needed for the window).
echo Reinstall Python from python.org and keep "tcl/tk and IDLE" selected.
pause
exit /b 1

:pipfail
echo.
echo Installing the libraries failed. Check your internet connection and run this file again.
echo (Manual command: %PY% -m pip install -r requirements.txt)
pause
exit /b 1

:crashed
echo.
echo The program stopped with an error. Please read the message above.
pause
exit /b 1
