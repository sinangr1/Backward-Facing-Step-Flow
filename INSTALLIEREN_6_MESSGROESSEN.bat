@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo  6 MESSGROESSEN - INSTALLATION
 echo ========================================
set "SOURCE=%~dp0UPDATE_DATEIEN\webseite\steuerung.js"
set "TARGET=%~dp0webseite\steuerung.js"
if not exist "%SOURCE%" (
  echo FEHLER: Die Datei UPDATE_DATEIEN\webseite\steuerung.js fehlt.
  goto :error
)
if not exist "%TARGET%" (
  echo FEHLER: Projektdatei webseite\steuerung.js nicht gefunden.
  echo Bitte ZIP-INHALT direkt ins Projekt-Hauptverzeichnis entpacken.
  goto :error
)
set "BACKUP=%TARGET%.bak_vor_6_messgroessen_%RANDOM%"
copy /Y "%TARGET%" "%BACKUP%" >nul
if errorlevel 1 (
  echo FEHLER beim Erstellen der Sicherung.
  goto :error
)
copy /Y "%SOURCE%" "%TARGET%" >nul
if errorlevel 1 (
  echo FEHLER beim Kopieren der neuen JavaScript-Datei.
  goto :error
)
findstr /C:"PUNKTMENUE_6_MESSGROESSEN_2026" "%TARGET%" >nul
if errorlevel 1 (
  echo FEHLER: Konnte die neue Version nicht bestaetigen.
  goto :error
)
echo.
echo FERTIG: Oberes Punkt-Diagramm hat nur diese sechs Optionen:
echo Geschwindigkeit, Druck, Rueckstroemungslaenge, Rueckstroemungsflaeche, Stromlinien, Wirbelstaerke.
echo Sicherung: %BACKUP%
echo Untere LIVE-DIAGNOSTIK sowie Python und CFD unveraendert.
echo Webserver neu starten, anschliessend STRG+F5 im Browser.
pause
exit /b 0
:error
echo.
echo Installation nicht abgeschlossen.
pause
exit /b 1
