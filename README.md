# Backward-Facing Step Flow

A Python CFD project that simulates **2D incompressible flow over a backward-facing step** and compares three step heights: **h = 0.5, 1.0, and 1.5**.

The solver uses **explicit Euler time integration** for momentum and **Conjugate Gradient (CG)** for the pressure Poisson equation on a staggered (MAC) grid.

## Quick start

Requirements: Python 3 and the packages in `requirements.txt`.

```bash
python -m pip install -r requirements.txt
python 00_pipeline.py
```

Open **http://127.0.0.1:8765/** in your browser. On Windows, you can also run `START_WEBSIMULATION.bat`.

## What you can explore

The web interface compares all three step heights at the same simulation time and provides six views:

1. **Velocity magnitude** — where the flow is fast or slow.
2. **Pressure distribution** — pressure across the channel.
3. **Streamlines** — flow paths and recirculation behind the step.
4. **Wall shear stress** — shear along the channel walls.
5. **Vorticity** — local rotation of the flow.
6. **Pressure profile** — pressure along the channel at a fixed height.

You can also inspect **pressure, velocity, and vorticity at a selected grid location**, follow time histories, and compare simulation results at **t = 5, 10, and 20**.

## Model settings

- **Reynolds number:** 100
- **Channel:** 10 × 2; step at x = 2
- **Grid:** 100 × 20 cells
- **Step heights:** 0.5, 1.0, 1.5
- **Numerical method:** Euler + CG

## Results and export

Run a nine-point parameter study (three heights × three times) and export its measurements to CSV:

```bash
python 00_pipeline.py --zeitmatrix-csv results.csv
```

Optional **ParaView** scripts and exported VTK data are included for additional visualization. The 3D views are extrusions of **2D simulation data**, not a 3D Navier–Stokes calculation.

## Important notes

The recirculation area counts fluid cells behind the step with negative horizontal velocity; it is **not** the exact geometric area of an individual vortex. Changing the step height also changes the open inlet height and inlet flow rate, so comparisons should be interpreted accordingly.

The simulation is a numerical study, not an experimental validation.

## Final ParaView visualizations and animations

The unified ParaView script provides five visualization modes:

| Mode | Visualization | Comparison | Simulation time |
|---|---|---|---|
| 1 | Velocity magnitude and direction arrows | Three step heights | 0–20 |
| 2 | Pressure distribution and isolines | Three step heights | 0–20 |
| 3 | Streamlines and recirculation | Three step heights | 0–20 |
| 4 | Grid refinement and reattachment length | Four grid resolutions | 0–100 |
| 5 | Reynolds number and recirculation | Re = 10, 100, 200 | 0–100 |

### Final videos

The completed animations are available in `animationen_final/`:

- `01_Geschwindigkeit.mp4`
- `02_Druck.mp4`
- `03_Stromlinien.mp4`
- `04_Gitterstudie.mp4`
- `05_Reynolds_Studie.mp4`

The animations use consistent visualization settings for each
comparison, fixed color scales and synchronized simulation times.

### Reproduce the ParaView datasets

Install VTK in the Python environment used for the CFD simulation:

```bash
python -m pip install vtk
```

Run the following commands from the project directory.

Step-height comparison:

```bash
python s20_paraview_pipeline_sync.py --intervall 0.1 --ausgabe paraview_pipeline_sync_fein
```

Grid refinement comparison:

```bash
python s23_parameterstudie_export_video.py --studie gitter --zeiten 5 10 20 50 100 --intervall 0.1 --itermax 2000 --ausgabe paraview_gitterstudie_video
```

Reynolds number comparison:

```bash
python s23_parameterstudie_export_video.py --studie reynolds --gitter 200 40 --reynolds 10 100 200 --zeiten 5 10 20 50 100 --intervall 0.1 --ausgabe paraview_reynolds_studie_video
```

The generated VTK datasets are excluded from Git because of their
size. They can be regenerated locally using these export scripts.

### Open the final visualization in ParaView

1. Open ParaView (tested with version 5.12.1 on macOS).
2. Open View > Python Shell.
3. Select Run Script.
4. Open `START_HIER_PARAVIEW_FINAL.py` from the project directory.
5. Select the desired visualization mode in the Python Shell:

```python
PV_MODUS(1)
PV_MODUS(2)
PV_MODUS(3)
PV_MODUS(4)
PV_MODUS(5)
```

Execute one mode at a time.

To select a specific simulation time:

```python
PV_ZEIT(10)
```

Intermediate animation frames use temporal interpolation between
stored CFD snapshots. They are not additional independent CFD
calculations.

## Numerical parameter studies

Three additional studies investigate the influence of spatial
resolution, time-step size and Reynolds number.

### Grid refinement study

- Grid resolutions: 50 x 10, 100 x 20, 200 x 40 and 400 x 80.
- Reynolds number: 100.
- Step height: 1.0.
- Final simulation time: 100.

The reattachment length is evaluated from the sign change of
the lower wall shear stress:

L_r = x_r - x_step.

### Time-step study

- Fixed grid: 200 x 40.
- Reynolds number: 100.
- Step height: 1.0.
- Time-step safety factors: 0.5, 0.25 and 0.125.
- Final simulation time: 100.

The study compares the sensitivity of the numerical results to
the adaptive time-step size.

### Reynolds number study

- Fixed grid: 200 x 40.
- Step height: 1.0.
- Selected Reynolds numbers: 10, 100 and 200.
- Final simulation time: 100.

The study compares the development of the recirculation region
and the reattachment length.

### Study scripts

- `s21_parameterstudie.py`: numerical parameter studies.
- `s22_parameterstudie_auswertung.py`: CSV evaluation and PNG diagrams.
- `s23_parameterstudie_export.py`: ParaView export for parameter studies.
- `s23_parameterstudie_export_video.py`: dense VTK time series for animations.
- `START_HIER_PARAVIEW_FINAL.py`: unified ParaView visualization.

Use the `--help` option of the respective Python scripts to
display the available simulation and export parameters.

