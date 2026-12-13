@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo Druckpunkt-Installation: Python-Interpreter suchen ...
echo.
if not exist "PATCH_s18_web_einfach.py" (
    echo FEHLER: PATCH_s18_web_einfach.py fehlt im gleichen Ordner.
    goto :FAIL
)
if not exist "s18_web_einfach.py" (
    echo FEHLER: s18_web_einfach.py fehlt. Legen Sie die BAT in das Projekt-Hauptverzeichnis.
    goto :FAIL
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" PATCH_s18_web_einfach.py
    goto :RESULT
)
if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" PATCH_s18_web_einfach.py
    goto :RESULT
)
if exist "env\Scripts\python.exe" (
    "env\Scripts\python.exe" PATCH_s18_web_einfach.py
    goto :RESULT
)
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
    python PATCH_s18_web_einfach.py
    goto :RESULT
)
py -c "import sys" >nul 2>nul
if not errorlevel 1 (
    py PATCH_s18_web_einfach.py
    goto :RESULT
)
python3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
    python3 PATCH_s18_web_einfach.py
    goto :RESULT
)
echo FEHLER: Kein Python-Interpreter gefunden.
echo Vergleichen Sie START_WEBSIMULATION.bat: Welche Python-EXE startet Ihren Server?
goto :FAIL
:RESULT
if errorlevel 1 goto :FAIL
echo.
echo FERTIG: Bitte Webserver neu starten und im Browser Strg+F5 druecken.
goto :END
:FAIL
echo.
echo Installation NICHT abgeschlossen. Die Fehlermeldung steht oben.
:END
echo.
pause
