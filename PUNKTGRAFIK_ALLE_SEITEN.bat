@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo === PUNKTMESSUNG AUF ALLEN 6 SEITEN ===
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" "PUNKTGRAFIK_ALLE_SEITEN.py"
  goto :CHECK
)
if exist "venv\Scripts\python.exe" (
  "venv\Scripts\python.exe" "PUNKTGRAFIK_ALLE_SEITEN.py"
  goto :CHECK
)
if exist "..\.venv\Scripts\python.exe" (
  "..\.venv\Scripts\python.exe" "PUNKTGRAFIK_ALLE_SEITEN.py"
  goto :CHECK
)
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
  python "PUNKTGRAFIK_ALLE_SEITEN.py"
  goto :CHECK
)
python3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  python3 "PUNKTGRAFIK_ALLE_SEITEN.py"
  goto :CHECK
)
py -c "import sys" >nul 2>nul
if not errorlevel 1 (
  py "PUNKTGRAFIK_ALLE_SEITEN.py"
  goto :CHECK
)
echo FEHLER: Python ist nicht gefunden. Projekt-Python verwenden.
pause
exit /b 1
:CHECK
if errorlevel 1 (
  echo FEHLER: Bitte die Meldung oben lesen.
  pause
  exit /b 1
)
echo.
echo FERTIG: Webserver neu starten und STRG + F5 druecken.
pause
exit /b 0
