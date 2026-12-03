@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Rueckwaertsgerichtete Stufe - Euler + CG
python 00_pipeline.py
if errorlevel 1 (
 echo Fehler: Bitte Python installieren und zuvor requirements.txt installieren.
 pause
)
