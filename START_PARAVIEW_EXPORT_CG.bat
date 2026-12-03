@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Neue 2D-Euler-CG-Ergebnisse fuer die 3D-Ansicht exportieren.
python 00_pipeline.py --paraview --h 1.0 --t 5 --pv-frames 11 --pv-ausgabe paraview_ausgabe
if errorlevel 1 echo Bitte zuerst: python -m pip install -r requirements-paraview.txt
pause
