"""VTK-Zeitreihen für Gitter- und Reynolds-Studien (Euler + CG)."""
import argparse
import csv
import json
from dataclasses import replace, asdict
from pathlib import Path
import numpy as np
from s01_parameter import Parameter
from s06_simulation import Simulation
from s07_auswertung import fields
from s17_messwerte import messwerte
from s13_paraview_export import (_vtk_import, _fluid_grid, _add_cell_data,
    _prepare_interpolation, _write_vtu, _write_streamlines, _write_step_surface, _write_pvd)
from s14_paraview_praesentation import _make_surface_and_lines, _write_vtp, _vortex_tubes
from s19_paraview_3_hoehen import _cut

BREITE, NZ = 1.5, 3


def wiederanlegung(vtk, sim, xr):
    """Messlinie auf der unteren Wand; leer, wenn kein Nulldurchgang existiert."""
    data = vtk.vtkPolyData()
    points, lines, vertices = vtk.vtkPoints(), vtk.vtkCellArray(), vtk.vtkCellArray()
    if xr is not None:
        points.InsertNextPoint(sim.par.x_step, 0., BREITE/2)
        points.InsertNextPoint(xr, 0., BREITE/2)
        lines.InsertNextCell(2)
        lines.InsertCellPoint(0)
        lines.InsertCellPoint(1)
        vertices.InsertNextCell(1)
        vertices.InsertCellPoint(1)
    data.SetPoints(points)
    data.SetLines(lines)
    data.SetVerts(vertices)
    for name, value in [('Wiederanlegelaenge', None if xr is None else xr-sim.par.x_step),
                        ('Wiederanlegepunkt', xr)]:
        arr = vtk.vtkDoubleArray()
        arr.SetName(name)
        arr.InsertNextValue(float('nan') if value is None else value)
        data.GetFieldData().AddArray(arr)
    return data


def export_fall(vtk, par, folder, zeiten, intervall, fall, writer, fh):
    folder.mkdir()
    sim = Simulation(par)
    wall, edges = _make_surface_and_lines(par.xlength, par.ylength, par.x_step, par.h, BREITE)
    _write_vtp(wall, folder/'Kanalwaende.vtp')
    _write_vtp(edges, folder/'Kanalkanten.vtp')
    _write_step_surface(par, BREITE, folder/'Stufenkoerper.vtp')
    mesh = _fluid_grid(sim, BREITE, NZ)
    series = {k: [] for k in ('Volumen','Mittelschnitt','Stromlinien','Rueckstroemung','Wiederanlegung')}
    next_time = intervall
    def snapshot():
        tag = f'{len(series["Volumen"]):04d}'
        raw = vtk.vtkUnstructuredGrid()
        raw.ShallowCopy(mesh)
        _add_cell_data(raw, sim, NZ)
        grid = _prepare_interpolation(raw)
        xr = fields(sim)['reattachment_x']
        for name, obj in [('Volumen', grid), ('Mittelschnitt', _cut(grid, BREITE/2)),
                          ('Rueckstroemung', _vortex_tubes(grid, par.x_step, par.h, BREITE, .018)),
                          ('Wiederanlegung', wiederanlegung(vtk, sim, xr)), ('Stromlinien', None)]:
            filename = f'{name}_{tag}.' + ('vtu' if name == 'Volumen' else 'vtp')
            path = folder/filename
            if name == 'Volumen': _write_vtu(obj, path)
            elif name == 'Stromlinien': _write_streamlines(grid, par, BREITE, path)
            else: _write_vtp(obj, path)
            series[name].append((float(sim.t), filename))
        row = messwerte(sim)
        row.update(fall=fall, imax=par.imax, jmax=par.jmax, Re=par.Re,
                   wiederanlegepunkt=xr, wiederanlegelaenge=None if xr is None else xr-par.x_step)
        if writer[0] is None:
            writer[0] = csv.DictWriter(fh, fieldnames=list(row), delimiter=';')
            writer[0].writeheader()
        writer[0].writerow(row)
        fh.flush()
        print(f'{fall}: t={sim.t:.6g}, Lr={row["wiederanlegelaenge"]}, CG-Fehlschritte={row["nicht_konvergierte_druckschritte"]}', flush=True)
    snapshot()
    for ziel in zeiten:
        while sim.t < ziel-1e-9:
            # Gleiche Blockgröße und Zielzeiten wie s21; Export verändert keine Schritte.
            sim.step(5, target=ziel)
            due = sim.t >= next_time-1e-9
            if due or abs(sim.t-ziel)<1e-9:
                snapshot()
                while next_time <= sim.t+1e-9:
                    next_time += intervall
    for name, records in series.items():
        _write_pvd(records, folder/f'{name}_Euler_CG.pvd')
    (folder/'Modellinfo.json').write_text(json.dumps(dict(parameter=asdict(par), zielzeiten=zeiten,
        exportzeiten=[t for t,_ in series['Volumen']], intervall=intervall, extrusion_z=BREITE,
        z_schichten=NZ, physik='2D, grafische Extrusion', cg_fehl=sim.solver.failed_count), indent=2), encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--studie', choices=['gitter','reynolds'], default='gitter')
    ap.add_argument('--zeiten', nargs='+', type=float, default=[5,10,20,50,100])
    ap.add_argument('--intervall', type=float, default=5.)
    ap.add_argument('--gitter', nargs=2, type=int, default=[200,40])
    ap.add_argument('--nur-gitter', nargs=2, type=int)
    ap.add_argument('--reynolds', nargs='+', type=float, default=[10,100,200])
    ap.add_argument('--itermax', type=int, default=None)
    ap.add_argument('--eps', type=float, default=.001)
    ap.add_argument('--dt', type=float, default=.05)
    ap.add_argument('--ausgabe', type=Path)
    a = ap.parse_args()
    times = sorted(set(a.zeiten))
    if not all(np.isfinite(x) and x>0 for x in times+[a.intervall,a.eps,a.dt]+a.reynolds) or (a.itermax is not None and a.itermax<1):
        ap.error('Positive, endliche Parameter erforderlich.')
    if a.nur_gitter and a.studie != 'gitter': ap.error('--nur-gitter nur für Gitterstudie')
    cases = [(nx,ny,100.) for nx,ny in ([a.nur_gitter] if a.nur_gitter else [(50,10),(100,20),(200,40),(400,80)])] if a.studie=='gitter' else [(a.gitter[0],a.gitter[1],re) for re in sorted(set(a.reynolds))]
    configs = []
    for nx,ny,re in cases:
        par = replace(Parameter(), imax=nx,jmax=ny,Re=re,h=1.,t_end=times[-1],eps=a.eps,dt=a.dt,
                      itermax=a.itermax if a.itermax is not None else (2000 if nx>=400 else 500))
        par.validate()
        configs.append((par, f'Gitter_{nx}x{ny}' if a.studie=='gitter' else f'Re_{re:g}'))
    vtk,_ = _vtk_import()
    base = a.ausgabe or Path(f'paraview_{a.studie}studie')
    base.mkdir(parents=True, exist_ok=False)
    with (base/'Alle_CFD_Aufnahmen.csv').open('x',encoding='utf-8-sig',newline='') as fh:
        writer = [None]
        for par,fall in configs:
            export_fall(vtk,par,base/fall,times,a.intervall,fall,writer,fh)
    print(f'Export abgeschlossen: {base}')

if __name__ == '__main__':
    main()
