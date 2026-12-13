@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo Punktgrafik-Installation: Python wird gesucht ...
echo.
if not exist "s18_web_einfach.py" (
    echo FEHLER: s18_web_einfach.py fehlt! ZIP in das Projekt-Hauptverzeichnis entpacken.
    goto :FAIL
)
if not exist "PATCH_Punktgrafik_s18.py" (
    echo FEHLER: PATCH_Punktgrafik_s18.py fehlt.
    goto :FAIL
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" PATCH_Punktgrafik_s18.py
    goto :RESULT
)
if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" PATCH_Punktgrafik_s18.py
    goto :RESULT
)
if exist "env\Scripts\python.exe" (
    "env\Scripts\python.exe" PATCH_Punktgrafik_s18.py
    goto :RESULT
)
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
    python PATCH_Punktgrafik_s18.py
    goto :RESULT
)
python3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
    python3 PATCH_Punktgrafik_s18.py
    goto :RESULT
)
py -c "import sys" >nul 2>nul
if not errorlevel 1 (
    py PATCH_Punktgrafik_s18.py
    goto :RESULT
)
echo FEHLER: Keine Python-Installation gefunden.
goto :FAIL
:RESULT
if errorlevel 1 goto :FAIL
echo.
echo FERTIG: Webserver neu starten und Strg+F5 druecken.
goto :END
:FAIL
echo.
echo Installation nicht abgeschlossen. Bitte Fehler oben lesen.
:END
pause
