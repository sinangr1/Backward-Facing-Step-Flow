"""Drei unabhängige Euler+CG-Läufe für einen synchronen ParaView-Höhenvergleich.

V14:
- h = 0.5, 1.0, 1.5; gemeinsame Ausgabepunkte t = 0,1,2,3,4,5,10,20.
- Pro Höhe wird ein eigenes Fluidvolumen mit echten 2D-CFD-Werten exportiert.
- 3D ist nur die Extrusion der 2D-Werte in z: w = 0.
- Probe bei (x=3, y=0.5, z=0.75) zur nachvollziehbaren Punktmessung.
"""
from __future__ import annotations
import csv
import json
import time
from dataclasses import replace
from pathlib import Path
import numpy as np
from s01_parameter import Parameter
from s06_simulation import Simulation
from s17_messwerte import messwerte
from s13_paraview_export import (
    _vtk_import, _fluid_grid, _add_cell_data, _prepare_interpolation,
    _write_vtu, _write_streamlines, _write_step_surface, _write_pvd,
)
from s14_paraview_praesentation import _make_surface_and_lines, _write_vtp, _vortex_tubes

HOEHEN = (0.5, 1.0, 1.5)
ZEITEN = (0., 1., 2., 3., 4., 5., 10., 20.)
MESSPUNKT = (3., 0.5, 0.75)
BREITE = 1.5
NZ = 3


def _cut(grid, z=0.75):
    vtk, _ = _vtk_import()
    plane = vtk.vtkPlane()
    plane.SetOrigin(0, 0, z)
    plane.SetNormal(0, 0, 1)
    cutter = vtk.vtkCutter()
    cutter.SetInputData(grid)
    cutter.SetCutFunction(plane)
    cutter.Update()
    poly = vtk.vtkPolyData()
    poly.DeepCopy(cutter.GetOutput())
    return poly


def _probe(grid, coord=MESSPUNKT):
    vtk, _ = _vtk_import()
    pts = vtk.vtkPoints()
    pts.InsertNextPoint(*coord)
    loc = vtk.vtkPolyData()
    loc.SetPoints(pts)
    vertices = vtk.vtkCellArray()
    vertices.InsertNextCell(1)
    vertices.InsertCellPoint(0)
    loc.SetVerts(vertices)
    probe = vtk.vtkProbeFilter()
    probe.SetInputData(loc)
    probe.SetSourceData(grid)
    probe.Update()
    pd = probe.GetOutput().GetPointData()
    mask = pd.GetArray('vtkValidPointMask')
    if mask is None or int(mask.GetTuple1(0)) != 1:
        raise RuntimeError(f'Messpunkt {coord} befindet sich nicht im Fluidgitter.')
    vv = pd.GetArray('Geschwindigkeit').GetTuple3(0)
    return {'x': coord[0], 'y': coord[1], 'z': coord[2],
            'druck_am_punkt': float(pd.GetArray('Druck').GetTuple1(0)),
            'ux_am_punkt': float(vv[0]), 'uy_am_punkt': float(vv[1]),
            'uz_am_punkt': float(vv[2]),
            'geschwindigkeitsbetrag_am_punkt': float(pd.GetArray('Geschwindigkeitsbetrag').GetTuple1(0))}


def export_drei_hoehen(output='paraview_3_hoehen_vergleich', *, times=ZEITEN, progress=None):
    vtk, _ = _vtk_import()
    times = tuple(float(t) for t in times)
    if len(times) < 2 or times[0] != 0 or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError('Zeiten müssen bei t=0 beginnen und streng steigen.')
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    records_all, point_all = [], []
    start_all = time.perf_counter()
    for h in HOEHEN:
        folder = output / f'hoehe_{h:.1f}'.replace('.', '_')
        folder.mkdir(exist_ok=True)
        par = replace(Parameter(), method='euler', pressure_method='cg', t_end=times[-1]).with_h(h)
        sim = Simulation(par)
        original = _fluid_grid(sim, BREITE, NZ)
        walls, edges = _make_surface_and_lines(par.xlength, par.ylength, par.x_step, h, BREITE)
        _write_vtp(walls, folder/'Kanalwaende.vtp')
        _write_vtp(edges, folder/'Kanalkanten.vtp')
        _write_step_surface(par, BREITE, folder/'Stufenkoerper.vtp')
        pv_volume, pv_slice, pv_lines, pv_vortex = [], [], [], []
        started = time.perf_counter()
        for i, target in enumerate(times):
            while sim.t < target - 1e-10:
                sim.step(count=1, target=target)
            if abs(sim.t - target) > 1e-8:
                raise AssertionError(f'Zeitabweichung: h={h}, ist={sim.t}, Ziel={target}')
            raw = vtk.vtkUnstructuredGrid()
            raw.ShallowCopy(original)
            _add_cell_data(raw, sim, NZ)
            grid = _prepare_interpolation(raw)
            name = f'Volumen_{i:03d}.vtu'
            _write_vtu(grid, folder/name)
            pv_volume.append((target, name))
            slice_name = f'Mittelschnitt_{i:03d}.vtp'
            _write_vtp(_cut(grid), folder/slice_name)
            pv_slice.append((target, slice_name))
            line_name = f'Stromlinien_{i:03d}.vtp'
            _write_streamlines(grid, par, BREITE, folder/line_name)
            pv_lines.append((target, line_name))
            vort_name = f'Rueckstroemung_{i:03d}.vtp'
            _write_vtp(_vortex_tubes(grid, par.x_step, par.h, BREITE, .018), folder/vort_name)
            pv_vortex.append((target, vort_name))
            row = messwerte(sim)
            row['zeit_des_exports'] = target
            row['rechenzeit_bis_t_s'] = time.perf_counter()-started
            row['hinweis'] = 'Anfangszustand, keine Druckloesung' if i == 0 else 'numerisch berechneter Zustand'
            records_all.append(row)
            point_all.append(dict(h=h,t=target,**_probe(grid)))
            if progress:
                progress(h, target, i+1, len(times))
        for rec, name in ((pv_volume,'Volumen_Euler_CG.pvd'),
                          (pv_slice,'Mittelschnitt_Euler_CG.pvd'),
                          (pv_lines,'Stromlinien_Euler_CG.pvd'),
                          (pv_vortex,'Rueckstroemung_Euler_CG.pvd')):
            _write_pvd(rec, folder/name)
        (folder/'Modellinfo.json').write_text(json.dumps({
          'methode':'Euler + CG', 'h':h, 'zeitschritte':len(times), 'zeiten':list(times),
          'modell':'2D-MAC mit CG-Druckloeser', 'darstellung':'Extrusion in z, w=0',
          'breite_nur_darstellung':BREITE, 'probe':MESSPUNKT,
        }, ensure_ascii=False, indent=2), encoding='utf-8')
    for rows, name in ((records_all,'Vergleich_Gesamtwerte.csv'),
                       (point_all,'Vergleich_Punktwerte_x3_y0_5_z0_75.csv')):
        with (output/name).open('w', encoding='utf-8-sig', newline='') as f:
            w=csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=';')
            w.writeheader(); w.writerows(rows)
    (output/'DATEN_INFO.md').write_text(
       '# Euler + CG: drei Höhen in ParaView\n\n'
       'Drei unabhängige 2D-CFD-Simulationen (h=0,5;1,0;1,5), '
       'mit identischen Ausgabezeiten t=0,1,2,3,4,5,10,20. '
       'Druck und Geschwindigkeit stammen ausschließlich aus der Python-Pipeline. '
       'Die Kanaltiefe ist eine grafische Extrusion (KEIN 3D-CFD). '
       'Die Ergebnisse der örtlichen Messsonde befinden sich in Vergleich_Punktwerte_x3_y0_5_z0_75.csv. '
       't=0 zeigt die Anfangswerte, nicht einen konvergierten Zeitschritt. '
       'Die geometrisch bedingte Einlassfläche und damit der Volumenstrom ändern sich mit h. '
       'Einzelne Punktwerte dürfen nicht mit dem Mittelwert des gesamten Kanals verwechselt werden.\n',
       encoding='utf-8')
    return {'folder':str(output),'records':len(records_all),'probe_records':len(point_all),
            'duration_s':time.perf_counter()-start_all}


if __name__ == '__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ausgabe', default='paraview_3_hoehen_vergleich')
    args=ap.parse_args()
    info=export_drei_hoehen(args.ausgabe, progress=lambda h,t,i,n: print(f'h={h:.1f}: t={t:g}; {i}/{n}',flush=True))
    print('Fertig:',info)
