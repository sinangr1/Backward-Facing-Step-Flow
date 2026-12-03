"""V8: 3D-Kanalgeometrie und bewegte Visualisierungsteilchen aus Euler/CG-Feldern.

Reale Modellquelle: Kanal_Euler_CG_Zeitserie.pvd (zweidimensionale NSE).
Wasser und Stromlinien bleiben aus der gegebenen 2D-Rechnung über z extrudiert.
Teilchenbewegung dient NUR der Visualisierung: Zwischen 11 gespeicherten
Zeitschritten werden Geschwindigkeiten linear interpoliert. Es findet KEINE
neue dreidimensionale Navier-Stokes-Rechnung statt.
"""
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy, numpy_to_vtk


def pvd_rows(pvd):
    root = ET.parse(pvd).getroot()
    return [(float(d.attrib['timestep']), d.attrib['file']) for d in root.findall('.//DataSet')]


def make_pvd(rows, output):
    root = ET.Element('VTKFile', type='Collection', version='0.1', byte_order='LittleEndian')
    coll = ET.SubElement(root, 'Collection')
    for time, name in rows:
        ET.SubElement(coll, 'DataSet', timestep=f'{time:.9f}', group='', part='0', file=name)
    ET.indent(root, space='  ')
    ET.ElementTree(root).write(output, encoding='utf-8', xml_declaration=True)


def write_poly(poly, filename):
    wr = vtk.vtkXMLPolyDataWriter()
    wr.SetFileName(str(filename))
    wr.SetInputData(poly)
    wr.SetDataModeToBinary()
    wr.SetCompressorTypeToZLib()
    if wr.Write() != 1:
        raise IOError(f'VTK-Schreibfehler: {filename}')


def make_architecture(folder):
    info = json.loads((folder / 'Modellinfo.json').read_text(encoding='utf-8'))
    L, H, X, h, W = (float(info[k]) for k in ('kanallaenge', 'kanalhoehe', 'stufe_x', 'h', 'kanalbreite_nur_fuer_anzeige'))
    assert 0 < X < L and 0 < h < H and W > 0

    app = vtk.vtkAppendPolyData()
    def concrete(x0,x1,y0,y1,z0,z1):
        cube = vtk.vtkCubeSource()
        cube.SetBounds(x0,x1,y0,y1,z0,z1)
        cube.Update()
        app.AddInputData(cube.GetOutput())
    # Bodenplatte, rückwärtige Stufe und Stufenkante - feste Kanalbauteile.
    concrete(-.07, L+.07, -.22, -.015, -.10, W+.10)
    concrete(-.07, X, -.015, h, -.10, W+.10)
    # Kleine tragende Randprofile entlang der äußeren Seiten; keine Vollwand davor.
    for z0,z1 in ((-.07,-.025),(W+.025,W+.07)):
        concrete(X,L,-.01,.09,z0,z1)
        concrete(0,X,h-.01,h+.09,z0,z1)
        concrete(0,L,H-.065,H+.015,z0,z1)
    for x0,x1 in ((-.06,-.01),(L+.01,L+.06)):
        for z0,z1 in ((-.07,-.025),(W+.025,W+.07)):
            concrete(x0,x1,max(.07,h) if x0<0 else .07,H,z0,z1)
    app.Update()
    cleaner = vtk.vtkCleanPolyData()
    cleaner.SetInputConnection(app.GetOutputPort())
    cleaner.Update()
    write_poly(cleaner.GetOutput(), folder / 'Kanal_Beton_und_Rahmen.vtp')

    # Zweite Geometrie: Wasseroberkante als gekapselte Rohr-Konturen, kein echter Wasserspiegel.
    reader = vtk.vtkXMLPolyDataReader()
    reader.SetFileName(str(folder / 'Kanalkanten.vtp'))
    reader.Update()
    tube = vtk.vtkTubeFilter()
    tube.SetInputConnection(reader.GetOutputPort())
    tube.SetRadius(.011)
    tube.SetNumberOfSides(8)
    tube.CappingOn()
    tube.Update()
    write_poly(tube.GetOutput(), folder / 'Kanal_Glaskanten.vtp')
    return dict(kanallaenge=L, kanalhoehe=H, stufe_x=X, stufe_h=h, breite=W)


def read_velocity_fields(folder, series):
    alltimes, allvelocities = [], []
    xs = ys = None
    for t, name in series:
        rd = vtk.vtkXMLUnstructuredGridReader()
        rd.SetFileName(str(folder / name))
        rd.Update()
        ds = rd.GetOutput()
        points = vtk_to_numpy(ds.GetPoints().GetData())
        vel = vtk_to_numpy(ds.GetPointData().GetArray('Geschwindigkeit'))
        slice_mask = np.abs(points[:, 2]) < 1.e-7
        xy = points[slice_mask, :2]
        uv = vel[slice_mask, :2]
        ix = np.round(xy[:, 0] / .1).astype(int)
        iy = np.round(xy[:, 1] / .1).astype(int)
        if xs is None:
            xs = np.unique(ix)
            ys = np.unique(iy)
            if len(xs) != 101 or len(ys) != 21:
                raise ValueError('Das V8-Partikelraster erwartet das originale 100x20-CFD-Gitter.')
        arr = np.zeros((21, 101, 2), dtype=np.float64)
        arr[iy, ix, :] = uv
        allvelocities.append(arr)
        alltimes.append(t)
    return np.array(alltimes), np.stack(allvelocities)


def bilinear_uv(field, xy):
    # Gleichmäßiges Original-Raster: 101 x 21 Knoten, dx=dy=0,1.
    xf = np.clip(xy[:, 0]*10., 0., 100.-1.e-8)
    yf = np.clip(xy[:, 1]*10., 0., 20.-1.e-8)
    i = xf.astype(int)
    j = yf.astype(int)
    ax = (xf-i)[:, None]
    ay = (yf-j)[:, None]
    return ((1-ax)*(1-ay)*field[j, i] + ax*(1-ay)*field[j, i+1]
           + (1-ax)*ay*field[j+1, i] + ax*ay*field[j+1, i+1])


def velocity_at(tt, xy, saved_times, fields):
    k = int(np.clip(np.searchsorted(saved_times, tt, side='right') - 1, 0, len(saved_times)-2))
    alpha = float(np.clip((tt-saved_times[k])/(saved_times[k+1]-saved_times[k]),0.,1.))
    return (1-alpha)*bilinear_uv(fields[k], xy) + alpha*bilinear_uv(fields[k+1], xy)


def particle_poly(xy, z, speeds):
    # Punktdaten sind Visualisierungspartikel, keine separat gelösten CFD-Partikel.
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.column_stack([xy,z]), deep=True))
    verts = vtk.vtkCellArray()
    for i in range(len(xy)):
        verts.InsertNextCell(1)
        verts.InsertCellPoint(i)
    poly = vtk.vtkPolyData()
    poly.SetPoints(pts)
    poly.SetVerts(verts)
    arr = numpy_to_vtk(np.asarray(speeds, dtype=np.float64), deep=True)
    arr.SetName('Geschwindigkeitsbetrag')
    poly.GetPointData().AddArray(arr)
    return poly


def make_particles(folder, *, frames=601, seed=2026):
    rows = pvd_rows(folder / 'Kanal_Euler_CG_Zeitserie.pvd')
    if len(rows) < 2:
        raise ValueError('Mindestens zwei echte CFD-Zeitstände benötigt.')
    sim_times, fields = read_velocity_fields(folder, rows)
    info = json.loads((folder / 'Modellinfo.json').read_text(encoding='utf-8'))
    step_h = float(info['h'])
    step_x = float(info['stufe_x'])
    width = float(info['kanalbreite_nur_fuer_anzeige'])
    rng = np.random.default_rng(seed)
    n = 190
    # Verschiedene Startorte: freier Einlauf + Zellen hinter der Stufe.
    xy = np.zeros((n,2))
    z = .13+ (width-.26)*rng.random(n)
    xy[:125,0] = rng.uniform(.07,1.85,125)
    xy[:125,1] = rng.uniform(step_h+.13,1.87,125)
    xy[125:,0] = rng.uniform(step_x+.17,step_x+2.25,n-125)
    xy[125:,1] = rng.uniform(.13,min(step_h-.1,.95),n-125)
    lines = []
    tt = np.linspace(float(sim_times[0]),float(sim_times[-1]),frames)
    for index,t in enumerate(tt):
        v = velocity_at(float(t),xy,sim_times,fields)
        speed = np.linalg.norm(v,axis=1)
        filename = f'Bewegte_Partikel_{index:04d}.vtp'
        write_poly(particle_poly(xy,z,speed),folder / filename)
        lines.append((float(t),filename))
        if index == frames-1:
            break
        dt = float(tt[index+1]-t)
        mid = xy + .5*dt*v
        vmid = velocity_at(float(t+.5*dt),mid,sim_times,fields)
        xy += dt*vmid
        # Nur Fluidbereich: harte Rücksetzung an frei gewählte Einlaufpunkte.
        invalid = (xy[:,0]>9.88) | (xy[:,0]<.0) | (xy[:,1]>1.98) | (xy[:,1]<.03) | ((xy[:,0]<step_x) & (xy[:,1] < step_h+.04))
        count = int(invalid.sum())
        if count:
            xy[invalid,0] = rng.uniform(.04,.2,count)
            xy[invalid,1] = rng.uniform(step_h+.14,1.85,count)
            z[invalid] = rng.uniform(.13,width-.13,count)
    make_pvd(lines,folder/'Partikel_Euler_CG_60s.pvd')
    metadata = {'quellen': 'Kanal_Euler_CG_Zeitserie.pvd, tatsächliche 2D-CFD-Geschwindigkeiten',
                'partikel_zeitpunkte': frames, 'simulationszeit_von': float(tt[0]),
                'simulationszeit_bis':float(tt[-1]), 'video_dauer_sekunden':60,
                'video_fps': int(round((frames-1)/60)),
                'physikalischer_hinweis': 'Visualisierung durch räumliche und zeitliche Interpolation aus 2D Euler/CG. Kein neuer 3D-Löser, keine neuen CFD-Zeitstände.'}
    (folder/'PartikelInfo.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8')
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--daten',default='paraview_beispiel_t5')
    parser.add_argument('--frames',type=int,default=601)
    args = parser.parse_args()
    folder=Path(args.daten).resolve()
    geom=make_architecture(folder)
    meta=make_particles(folder,frames=args.frames)
    print('Architektur:',geom)
    print('Partikel:',meta)


if __name__=='__main__':
    main()


# Erläuterung zur Vorführung (Deutsch):
# Die CFD-Felder u, v und p stammen aus der unveränderten 2D-Euler/CG-Pipeline.
# Der dreidimensionale Wasserkanal und die gläsernen Außenwände sind Ansichtsgeometrie.
# Die bewegten Leuchtpunkte folgen interpolierten CFD-Geschwindigkeiten in der 2D-Ebene.
# Sie sind KEINE unabhängige 3D-Simulation oder zusätzliche Drucklösung.
