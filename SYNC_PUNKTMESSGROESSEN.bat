@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo === MESSGROESSEN SYNC FUER PUNKTGRAFIK ===
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" SYNC_PUNKTMESSGROESSEN.py
  goto :ENDE
)
if exist "..\.venv\Scripts\python.exe" (
  "..\.venv\Scripts\python.exe" SYNC_PUNKTMESSGROESSEN.py
  goto :ENDE
)
if exist "venv\Scripts\python.exe" (
  "venv\Scripts\python.exe" SYNC_PUNKTMESSGROESSEN.py
  goto :ENDE
)
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
  python SYNC_PUNKTMESSGROESSEN.py
  goto :ENDE
)
python3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  python3 SYNC_PUNKTMESSGROESSEN.py
  goto :ENDE
)
py -c "import sys" >nul 2>nul
if not errorlevel 1 (
  py SYNC_PUNKTMESSGROESSEN.py
  goto :ENDE
)
echo FEHLER: Python nicht gefunden.
pause
exit /b 1
:ENDE
if errorlevel 1 (
  echo.
  echo FEHLER: Bitte Meldung oben lesen.
  pause
  exit /b 1
)
echo.
echo FERTIG. Bitte Webserver NEU STARTEN und STRG + F5 druecken.
pause
exit /b 0
