@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starte dieselbe Euler+CG-Zeit-Hoehen-Berechnung wie in der Web-Tabelle.
echo t = 5, 10, 20; h = 0.5, 1.0, 1.5
python 00_pipeline.py --paraview-sync --pv-sync-ausgabe paraview_pipeline_sync --pv-intervall 1.0
if errorlevel 1 (
  echo.
  echo Fehler. Falls VTK fehlt: python -m pip install vtk
)
echo.
echo Anschliessend in ParaView: View - Python Shell - Run Script
echo START_HIER_PARAVIEW_PIPELINE_SYNC.py
pause
