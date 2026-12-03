"""ParaView-Export für den originalen 2D-Euler/CG-Löser.

Die 2D-MAC-Werte werden in die Tiefe (z) extrudiert. Hier wird KEINE
3D-Navier-Stokes-Gleichung gelöst; w=0 und alle Werte sind z-unabhängig.
Das Fluidvolumen enthält nur die gültigen Fluidzellen der rückwärtsgerichteten
Stufe, so dass der Stream Tracer nicht durch den festen Stufenkörper läuft.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from s01_parameter import Parameter
from s06_simulation import Simulation
from s07_auswertung import cell_velocity, fields


def _vtk_import():
    try:
        import vtk
        from vtk.util.numpy_support import numpy_to_vtk
    except ImportError as exc:
        raise RuntimeError(
            'Für den ParaView-Export wird VTK benötigt. '
            'Installieren: python -m pip install vtk'
        ) from exc
    return vtk, numpy_to_vtk


def _fluid_grid(sim: Simulation, width: float, nz: int):
    """Erzeuge Hexaeder für echte Fluidzellen, nicht für das Hindernis."""
    vtk, _ = _vtk_import()
    g = sim.g
    z_edges = np.linspace(0., width, nz + 1)
    points = vtk.vtkPoints()
    points.SetDataTypeToDouble()
    for z in z_edges:
        for y in g.ye:
            for x in g.xe:
                points.InsertNextPoint(float(x), float(y), float(z))
    grid = vtk.vtkUnstructuredGrid()
    grid.SetPoints(points)
    ni, nj = g.nx + 1, g.ny + 1

    def point_id(i, j, k):
        return (k * nj + j) * ni + i

    fluid_ji = np.argwhere(g.fluid)
    for k in range(nz):
        for j, i in fluid_ji:
            j, i = int(j), int(i)
            voxel = vtk.vtkHexahedron()
            ids = (
                point_id(i, j, k), point_id(i+1, j, k),
                point_id(i+1, j+1, k), point_id(i, j+1, k),
                point_id(i, j, k+1), point_id(i+1, j, k+1),
                point_id(i+1, j+1, k+1), point_id(i, j+1, k+1),
            )
            for slot, idx in enumerate(ids):
                voxel.GetPointIds().SetId(slot, idx)
            grid.InsertNextCell(voxel.GetCellType(), voxel.GetPointIds())
    return grid


def _add_cell_data(grid, sim, nz):
    """Druck und Geschwindigkeit unverändert aus der Python-Pipeline."""
    _, np_to_vtk = _vtk_import()
    u, v = cell_velocity(sim)
    mask = sim.g.fluid
    # Reihenfolge: für jede z-Schicht jeweils alle Fluidzellen (j, i).
    u_cell = np.tile(u[mask], nz)
    v_cell = np.tile(v[mask], nz)
    pressure = np.tile(sim.p[mask], nz)
    vel = np.column_stack((u_cell, v_cell, np.zeros_like(u_cell)))
    speed = np.hypot(u_cell, v_cell)

    def add(name, data, active=None):
        arr = np_to_vtk(np.ascontiguousarray(data), deep=True)
        arr.SetName(name)
        grid.GetCellData().AddArray(arr)
        if active == 'vector':
            grid.GetCellData().SetVectors(arr)
        if active == 'scalar':
            grid.GetCellData().SetScalars(arr)

    add('Geschwindigkeit', vel, 'vector')
    add('Geschwindigkeitsbetrag', speed)
    add('Druck', pressure, 'scalar')

    # Namen des Vorlesungsbeispiels op_low/*.vtk, exakt derselbe Inhalt.
    # Das Original ist ein anderes 3D-Modell; seine temperature-Werte
    # werden NICHT kopiert oder künstlich eingeführt.
    add('veloc', vel)
    add('pressure', pressure)
    add('speed', speed)

    auswertung = fields(sim)
    wirbel = np.tile(auswertung['omega'][mask], nz)
    zurueck = np.tile(((u < 0) & mask &
                        (sim.g.x[np.newaxis, :] >= sim.par.x_step))[mask].astype(np.uint8), nz)
    add('Wirbelstaerke', wirbel)
    add('Rueckstroemung_Xnegativ', zurueck)

    # Globale Eigenschaften sind Feldmetadaten, keine zusätzlichen Zellwerte.
    messungen = sim.diagnostics()
    for name, value in (
        ('Simulationszeit', sim.t),
        ('Stufenhoehe', sim.par.h),
        ('Euler_Zeitschritte', sim.n),
        ('CG_Iterationen_Letzter_Schritt', messungen['iterations']),
        ('CG_Iterationen_Gesamt', messungen['iterations_total']),
        ('Druckresiduum', messungen['pressure_residual']),
        ('Druck_schritte_nicht_konvergiert', messungen['pressure_failed_count']),
    ):
        array = np_to_vtk(np.array([float(value)], dtype=np.float64), deep=True)
        array.SetName(name)
        grid.GetFieldData().AddArray(array)


def _prepare_interpolation(grid):
    """Punktdaten für räumliche Stromlinien aus Fluidzellwerten interpolieren."""
    vtk, _ = _vtk_import()
    cell_to_point = vtk.vtkCellDataToPointData()
    cell_to_point.SetInputData(grid)
    cell_to_point.SetPassCellData(True)
    cell_to_point.Update()
    result = vtk.vtkUnstructuredGrid()
    result.DeepCopy(cell_to_point.GetOutput())
    result.GetPointData().SetActiveVectors('Geschwindigkeit')
    result.GetPointData().SetActiveScalars('Druck')
    return result


def _write_vtu(dataset, path):
    vtk, _ = _vtk_import()
    writer = vtk.vtkXMLUnstructuredGridWriter()
    writer.SetFileName(str(path))
    writer.SetInputData(dataset)
    writer.SetDataModeToBinary()
    writer.SetCompressorTypeToZLib()
    if writer.Write() != 1:
        raise OSError(f'VTU nicht gespeichert: {path}')


def _write_streamlines(dataset, par, width, path):
    """3D-Linien aus dem extrudierten (u, v, 0)-Feld, OHNE neue CFD."""
    vtk, _ = _vtk_import()
    line = vtk.vtkLineSource()
    line.SetPoint1(0.2, par.h + min(.08, (par.ylength - par.h) * .2), width * 0.12)
    line.SetPoint2(0.2, par.ylength - .07, width * 0.88)
    line.SetResolution(28)
    tracer = vtk.vtkStreamTracer()
    tracer.SetInputData(dataset)
    tracer.SetSourceConnection(line.GetOutputPort())
    tracer.SetInputArrayToProcess(0, 0, 0, 0, 'Geschwindigkeit')
    tracer.SetIntegrationDirectionToForward()
    tracer.SetIntegratorTypeToRungeKutta4()
    tracer.SetMaximumPropagation(par.xlength + 3)
    tracer.Update()
    writer = vtk.vtkXMLPolyDataWriter()
    writer.SetFileName(str(path))
    writer.SetInputConnection(tracer.GetOutputPort())
    writer.SetDataModeToBinary()
    writer.SetCompressorTypeToZLib()
    if writer.Write() != 1:
        raise OSError(f'Stromlinien nicht gespeichert: {path}')


def _write_step_surface(par, width, path):
    vtk, _ = _vtk_import()
    cube = vtk.vtkCubeSource()
    cube.SetBounds(0, par.x_step, 0, par.h, 0, width)
    cube.Update()
    writer = vtk.vtkXMLPolyDataWriter()
    writer.SetFileName(str(path))
    writer.SetInputConnection(cube.GetOutputPort())
    if writer.Write() != 1:
        raise OSError(f'Geometrie nicht gespeichert: {path}')


def _write_pvd(records, out_file):
    root = ET.Element('VTKFile', type='Collection', version='0.1', byte_order='LittleEndian')
    collection = ET.SubElement(root, 'Collection')
    for time, name in records:
        ET.SubElement(collection, 'DataSet', timestep=f'{time:.12g}', group='', part='0', file=name)
    tree = ET.ElementTree(root)
    ET.indent(tree, space='  ')
    tree.write(out_file, encoding='utf-8', xml_declaration=True)


def export_paraview(*, h=1.0, end_time=0.5, frames=6, width=1.5,
                    depth_cells=5, output='paraview_ausgabe',
                    progress=None):
    """Simuliere ausschließlich Euler+CG und erzeuge eine ParaView-Zeitreihe.

    Args:
      h: konstante Stufenhöhe (Vielfaches von dy=0.1).
      end_time: Endzeit, einschließlich Endzustand.
      frames: Anzahl Ausgaben einschließlich t=0.
      width: rein grafische Kanaltiefe in z-Richtung.
      depth_cells: Anzahl extrudierter Zellen in z-Richtung.
    """
    if end_time <= 0:
        raise ValueError('end_time muss positiv sein.')
    if frames < 2:
        raise ValueError('frames muss mindestens 2 sein.')
    if width <= 0 or depth_cells < 1:
        raise ValueError('Breite und z-Zellzahl müssen positiv sein.')

    par = replace(Parameter(), method='euler', pressure_method='cg',
                  t_end=max(float(end_time), 0.1)).with_h(h)
    par.validate()
    sim = Simulation(par)
    outdir = Path(output)
    outdir.mkdir(parents=True, exist_ok=True)
    export_times = np.linspace(0., float(end_time), int(frames))
    records, records_lines, diagnostics = [], [], []
    original = _fluid_grid(sim, width, depth_cells)
    _write_step_surface(par, width, outdir / 'Stufenkörper.vtp')

    for n, t_target in enumerate(export_times):
        # Bei längeren Zeitreihen sind viele echte Zeitschritte je Ausgabebild nötig.
        while sim.t < t_target - 1e-10:
            # Export-Zeitpunkte dürfen die numerische Zeitschrittweite NICHT verändern.
            # Daher ist die tatsächliche Ausgabzeit nahe dem Wunschzeitpunkt.
            sim.step(count=1, target=float(end_time))
        grid = _vtk_import()[0].vtkUnstructuredGrid()
        grid.ShallowCopy(original)
        _add_cell_data(grid, sim, depth_cells)
        grid = _prepare_interpolation(grid)
        filename = f'Kanal_Fluss_{n:04d}.vtu'
        _write_vtu(grid, outdir / filename)
        records.append((float(sim.t), filename))
        lines_filename = f'Stromlinien_{n:04d}.vtp'
        _write_streamlines(grid, par, width, outdir / lines_filename)
        records_lines.append((float(sim.t), lines_filename))
        cell_u, cell_v = cell_velocity(sim)
        speed = np.hypot(cell_u, cell_v)[sim.g.fluid]
        diag = sim.diagnostics()
        diagnostics.append(dict(
            t=f'{sim.t:.10g}', zeitschritte=sim.n,
            mittlere_geschwindigkeit=float(speed.mean()),
            maximale_geschwindigkeit=float(speed.max()),
            mittlerer_druck=float(sim.p[sim.g.fluid].mean()),
            minimum_druck=float(sim.p[sim.g.fluid].min()),
            maximum_druck=float(sim.p[sim.g.fluid].max()),
            letzte_cg_iterationen=diag['iterations'],
            cg_iterationen_gesamt=diag['iterations_total'],
            druckresiduum=diag['pressure_residual'],
            druck_konvergiert=diag['pressure_converged'],
            nicht_konvergierte_druckschritte=diag['pressure_failed_count'],
        ))
        if progress:
            progress(n+1, len(export_times), float(sim.t), diag)

    _write_pvd(records, outdir / 'Kanal_Euler_CG_Zeitserie.pvd')
    _write_pvd(records_lines, outdir / 'Stromlinien_Euler_CG_Zeitserie.pvd')
    with (outdir / 'Messwerte.csv').open('w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=list(diagnostics[0]), delimiter=';')
        w.writeheader()
        w.writerows(diagnostics)
    metadata = dict(
        exporter='s13_paraview_export.py',
        zeitverfahren='Euler', druckloeser='CG',
        h=par.h, stufe_x=par.x_step, kanallaenge=par.xlength,
        kanalhoehe=par.ylength, kanalbreite_nur_fuer_anzeige=width,
        imax=par.imax, jmax=par.jmax, nz=depth_cells,
        ref_geschwindigkeit=par.U_ref, Re=par.Re,
        drucktoleranz=par.eps, cg_max_iterationen=par.itermax,
        zeitreihen=[dict(t=t, datei=path) for t, path in records],
        druckwarnung=('Hinweis: In Messwerte.csv sind Druckresiduum und Konvergenzstatus aufgeführt. '
                     'Nicht konvergierte Zeitschritte müssen ausdrücklich gekennzeichnet bleiben.'),
        wichtige_einschraenkung=(
            'Das Strömungsmodell ist zweidimensional. Die 2D-Ergebnisse werden '
            'über die z-Richtung kopiert; w=0. Das ist KEINE 3D-CFD-Simulation. '
            'Die Kanalbreite ist eine Visualisierungsvorgabe, kein 3D-Modellparameter.'
        ),
    )
    (outdir / 'Modellinfo.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    # V7: Aus den unveränderten numerischen Daten die fertige 3D-Szene vorbereiten.
    # Weder der Euler/CG-Zeitschritt noch die Druckwerte werden verändert.
    from s14_paraview_praesentation import prepare_visuals
    prepare_visuals(outdir)
    return dict(output=str(outdir.resolve()), frames=len(records),
                last_time=float(sim.t), last_diag=diagnostics[-1],
                fluid_cells=int(original.GetNumberOfCells()))


def main(argv=None):
    parser = argparse.ArgumentParser(description='Euler+CG-Ergebnisse als 3D-ParaView-Zeitreihe exportieren')
    parser.add_argument('--h', type=float, default=1.0, help='Konstante Stufenhöhe, z. B. 1.0')
    parser.add_argument('--t', type=float, default=0.5, help='Physikalische Endzeit, Standard 0.5')
    parser.add_argument('--frames', type=int, default=6, help='Anzahl Ausgaben inkl. t=0')
    parser.add_argument('--breite', type=float, default=1.5, help='Anzeigebreite in z-Richtung')
    parser.add_argument('--nz', type=int, default=5, help='Zellschichten in z-Richtung')
    parser.add_argument('--ausgabe', default='paraview_ausgabe', help='Ausgabeverzeichnis')
    args = parser.parse_args(argv)
    result = export_paraview(
        h=args.h, end_time=args.t, frames=args.frames,
        width=args.breite, depth_cells=args.nz, output=args.ausgabe,
        progress=lambda done, total, t, diag: print(
            f'{done}/{total} | t={t:.3f} | Druckresiduum={diag["pressure_residual"]:.3g} '
            f'| CG={diag["iterations"]}', flush=True),
    )
    print('ParaView-Zeitreihe:', Path(result['output']) / 'Kanal_Euler_CG_Zeitserie.pvd')
    return result


if __name__ == '__main__':
    main()


# Deutsche Erläuterung:
# Die Methode entspricht dem Euler-Verfahren mit CG-Drucklösung aus der
# bestehenden Python-Pipeline. Originalgrößen im xy-Querschnitt: L=10, H=2,
# Stufenbeginn x=2. Die Höhe h bleibt während eines Laufs konstant.
# Die aus dem 2D-MAC-Gitter interpolierten Geschwindigkeiten und Druckwerte
# werden gleichmäßig über eine neue z-Breite dargestellt. Deshalb ist w=0.
# Stream Tracer in ParaView verwendet die vektorielle Geschwindigkeit.
