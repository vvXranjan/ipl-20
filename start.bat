@echo off
rem Double-click on Windows to open Season Twenty. Needs Python 3 from python.org.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 serve.py) || (python serve.py)
pause
