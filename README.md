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
