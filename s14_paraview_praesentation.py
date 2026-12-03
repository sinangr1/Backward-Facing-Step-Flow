"""Erzeugt dekorative VTK-Darstellungsgeometrie aus vorhandenen 2D-Euler/CG-Exporten.

Ausgaben:
* Kanalwaende.vtp          – seitliche Glaswände, Boden und Decke (ohne Ein-/Auslass)
* Kanalkanten.vtp         – gut sichtbare Kanalkonturen
* Schnitt_Euler_CG_Zeitserie.pvd – farbiger Mittelschnitt (Geschwindigkeit und Druck)
* Stromlinien_Rohre_Euler_CG_Zeitserie.pvd – lesbare 3D-Rohre aus Original-Stromlinien

Es findet KEINE neue CFD-Berechnung und KEINE künstliche Änderung der Felddaten statt.
Die Breite z ist ausschließlich eine räumliche Darstellung der ursprünglichen 2D-Rechnung.
"""
from __future__ import annotations

import json
from pathlib import Path
from xml.etree import ElementTree as ET


def _vtk():
    try:
        import vtk
    except ImportError as exc:
        raise RuntimeError('VTK fehlt: python -m pip install vtk') from exc
    return vtk


def _read_vtu(filename):
    vtk = _vtk()
    reader = vtk.vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(filename))
    reader.Update()
    output = reader.GetOutput()
    if output.GetNumberOfCells() < 1:
        raise ValueError(f'Leerer Volumendatensatz: {filename}')
    return output


def _read_vtp(filename):
    vtk = _vtk()
    reader = vtk.vtkXMLPolyDataReader()
    reader.SetFileName(str(filename))
    reader.Update()
    return reader.GetOutput()


def _write_vtp(obj, path):
    vtk = _vtk()
    writer = vtk.vtkXMLPolyDataWriter()
    writer.SetFileName(str(path))
    writer.SetInputData(obj)
    writer.SetDataModeToBinary()
    writer.SetCompressorTypeToZLib()
    if writer.Write() != 1:
        raise OSError(f'Konnte VTP nicht speichern: {path}')


def _read_series(pvd):
    root = ET.parse(pvd).getroot()
    rows = [(float(node.attrib['timestep']), node.attrib['file'])
            for node in root.findall('.//DataSet')]
    if not rows:
        raise ValueError(f'Zeitreihe enthält keine Zeitschritte: {pvd}')
    return rows


def _write_series(records, destination):
    root = ET.Element('VTKFile', type='Collection', version='0.1', byte_order='LittleEndian')
    group = ET.SubElement(root, 'Collection')
    for t, name in records:
        ET.SubElement(group, 'DataSet', timestep=f'{t:.12g}', group='', part='0', file=name)
    tree = ET.ElementTree(root)
    ET.indent(tree, space='  ')
    tree.write(destination, encoding='utf-8', xml_declaration=True)


def _make_surface_and_lines(length, height, step_x, step_h, depth):
    vtk = _vtk()
    wall_pts = vtk.vtkPoints()
    wall_quads = vtk.vtkCellArray()

    def polygon(vertices):
        ids = []
        for x, y, z in vertices:
            ids.append(wall_pts.InsertNextPoint(x, y, z))
        quad = vtk.vtkPolygon()
        quad.GetPointIds().SetNumberOfIds(len(ids))
        for i, pt in enumerate(ids):
            quad.GetPointIds().SetId(i, pt)
        wall_quads.InsertNextCell(quad)

    # Glaswände folgen exakt der durch die Stufe freigegebenen Strömungsregion.
    for z in (0., depth):
        polygon([(0, step_h, z), (step_x, step_h, z),
                 (step_x, height, z), (0, height, z)])
        polygon([(step_x, 0, z), (length, 0, z),
                 (length, height, z), (step_x, height, z)])
    # Untere Wand nach der Stufe, obere Wand des geschlossenen Modellkanals.
    polygon([(step_x, 0, 0), (length, 0, 0),
             (length, 0, depth), (step_x, 0, depth)])
    polygon([(0, height, 0), (length, height, 0),
             (length, height, depth), (0, height, depth)])

    walls = vtk.vtkPolyData()
    walls.SetPoints(wall_pts)
    walls.SetPolys(wall_quads)

    edge_pts = vtk.vtkPoints()
    edge_cells = vtk.vtkCellArray()

    def line(p1, p2):
        l = vtk.vtkLine()
        l.GetPointIds().SetId(0, edge_pts.InsertNextPoint(*p1))
        l.GetPointIds().SetId(1, edge_pts.InsertNextPoint(*p2))
        edge_cells.InsertNextCell(l)

    for z in (0., depth):
        # Umriss des strömenden Kanals in der Längsebene.
        outline = [(0, step_h, z), (step_x, step_h, z), (step_x, 0, z),
                   (length, 0, z), (length, height, z), (0, height, z),
                   (0, step_h, z)]
        for a, b in zip(outline[:-1], outline[1:]):
            line(a, b)
    for x, y in ((0, step_h), (0, height), (step_x, step_h),
                 (step_x, 0), (step_x, height), (length, 0), (length, height)):
        line((x, y, 0), (x, y, depth))
    edges = vtk.vtkPolyData()
    edges.SetPoints(edge_pts)
    edges.SetLines(edge_cells)
    return walls, edges



def _sparse_main_tubes(raw, radius):
    """Nur ausgewählte Original-Stromlinien verwenden, damit die Szene lesbar bleibt."""
    vtk = _vtk()
    count = raw.GetNumberOfCells()
    chosen = vtk.vtkIdList()
    for i in range(0, count, max(1, round(count / 13))):
        chosen.InsertNextId(i)
    extract = vtk.vtkExtractCells()
    extract.SetInputData(raw)
    extract.SetCellList(chosen)
    extract.Update()
    surface = vtk.vtkGeometryFilter()
    surface.SetInputConnection(extract.GetOutputPort())
    surface.Update()
    pipe = vtk.vtkTubeFilter()
    pipe.SetInputConnection(surface.GetOutputPort())
    pipe.SetRadius(radius)
    pipe.SetNumberOfSides(10)
    pipe.CappingOn()
    pipe.Update()
    result = vtk.vtkPolyData()
    result.DeepCopy(pipe.GetOutput())
    return result


def _vortex_tubes(grid, step_x, step_h, depth, radius):
    """Zusätzliche Stromlinienstarts im Rückströmungsgebiet aus echtem Vektorfeld.

    Die Linien sind keine gezeichneten Kreise: vtkStreamTracer integriert die
    aus der Python-Rechnung stammenden Geschwindigkeiten ab gewählten Startpunkten.
    """
    vtk = _vtk()
    seeds = vtk.vtkPoints()
    vertices = vtk.vtkCellArray()
    for x in (step_x + 0.35, step_x + .75, step_x + 1.25, step_x + 1.7):
        for y in (step_h * .22, step_h * .42, step_h * .64):
            index = seeds.InsertNextPoint(float(x), float(y), depth * .51)
            vertex = vtk.vtkVertex()
            vertex.GetPointIds().SetId(0, index)
            vertices.InsertNextCell(vertex)
    source = vtk.vtkPolyData()
    source.SetPoints(seeds)
    source.SetVerts(vertices)
    trace = vtk.vtkStreamTracer()
    trace.SetInputData(grid)
    trace.SetSourceData(source)
    trace.SetInputArrayToProcess(0, 0, 0, 0, 'Geschwindigkeit')
    trace.SetIntegrationDirectionToBoth()
    trace.SetIntegratorTypeToRungeKutta4()
    trace.SetMaximumPropagation(11.)
    trace.SetMaximumNumberOfSteps(2000)
    trace.SetTerminalSpeed(1e-6)
    trace.Update()
    pipe = vtk.vtkTubeFilter()
    pipe.SetInputConnection(trace.GetOutputPort())
    pipe.SetRadius(radius * 1.4)
    pipe.SetNumberOfSides(10)
    pipe.CappingOn()
    pipe.Update()
    result = vtk.vtkPolyData()
    result.DeepCopy(pipe.GetOutput())
    return result


def prepare_visuals(folder, *, force=False):
    """Erzeugt für vorhandene CFD-Zeitreihen eine ParaView-Präsentation (ohne neue Simulation)."""
    vtk = _vtk()
    folder = Path(folder).resolve()
    info_file = folder / 'Modellinfo.json'
    info = json.loads(info_file.read_text(encoding='utf-8'))
    assert info['zeitverfahren'].lower() == 'euler'
    assert info['druckloeser'].lower() == 'cg'
    height = float(info['kanalhoehe'])
    length = float(info['kanallaenge'])
    step_h = float(info['h'])
    step_x = float(info['stufe_x'])
    depth = float(info['kanalbreite_nur_fuer_anzeige'])
    if not 0 < step_h < height or not 0 < step_x < length or depth <= 0:
        raise ValueError('Unzulässige Modellabmessungen in Modellinfo.json')

    walls, edges = _make_surface_and_lines(length, height, step_x, step_h, depth)
    _write_vtp(walls, folder / 'Kanalwaende.vtp')
    _write_vtp(edges, folder / 'Kanalkanten.vtp')

    records = _read_series(folder / 'Kanal_Euler_CG_Zeitserie.pvd')
    tracks = _read_series(folder / 'Stromlinien_Euler_CG_Zeitserie.pvd')
    if len(records) != len(tracks) or any(abs(a[0]-b[0])>1e-8 for a,b in zip(records, tracks)):
        raise ValueError('Volumen und Stromlinien müssen dieselbe Zeitachse haben.')

    slices = []
    tubes = []
    vortex_tubes = []
    for frame_idx, ((t, filename), (_, stream_filename)) in enumerate(zip(records, tracks)):
        grid = _read_vtu(folder / filename)
        plane = vtk.vtkPlane()
        plane.SetOrigin(0., 0., depth * 0.51)
        plane.SetNormal(0., 0., 1.)
        cutter = vtk.vtkCutter()
        cutter.SetInputData(grid)
        cutter.SetCutFunction(plane)
        cutter.GenerateTrianglesOn()
        cutter.Update()
        cut = vtk.vtkPolyData()
        cut.DeepCopy(cutter.GetOutput())
        for name in ('Druck', 'Geschwindigkeitsbetrag', 'Geschwindigkeit'):
            if cut.GetPointData().GetArray(name) is None:
                raise ValueError(f'Im farbigen Schnitt fehlt das Feld {name}.')
        cut_file = f'Farbschnitt_{frame_idx:04d}.vtp'
        _write_vtp(cut, folder / cut_file)
        slices.append((t, cut_file))

        raw = _read_vtp(folder / stream_filename)
        thick = _sparse_main_tubes(raw, radius=max(0.008, depth * 0.010))
        if raw.GetNumberOfPoints() and thick.GetNumberOfCells() == 0:
            raise ValueError(f'Stromlinien-Rohre wurden nicht erzeugt: {stream_filename}')
        tube_file = f'Stromlinien_Rohre_{frame_idx:04d}.vtp'
        _write_vtp(thick, folder / tube_file)
        tubes.append((t, tube_file))
        # Extra Stream-Tracer-Starts hinter der Stufe für sichtbarere Rückströmung.
        vortex = _vortex_tubes(grid, step_x, step_h, depth,
                              radius=max(0.008, depth * .010))
        vortex_file = f'Wirbel_Rohre_{frame_idx:04d}.vtp'
        _write_vtp(vortex, folder / vortex_file)
        vortex_tubes.append((t, vortex_file))

    _write_series(slices, folder / 'Farbschnitt_Euler_CG_Zeitserie.pvd')
    _write_series(tubes, folder / 'Stromlinien_Rohre_Euler_CG_Zeitserie.pvd')
    _write_series(vortex_tubes, folder / 'Wirbel_Rohre_Euler_CG_Zeitserie.pvd')
    presentation = dict(
        quellen=['Kanal_Euler_CG_Zeitserie.pvd', 'Stromlinien_Euler_CG_Zeitserie.pvd'],
        stil_daten=['Kanalwaende.vtp', 'Kanalkanten.vtp',
                    'Farbschnitt_Euler_CG_Zeitserie.pvd',
                    'Stromlinien_Rohre_Euler_CG_Zeitserie.pvd',
                    'Wirbel_Rohre_Euler_CG_Zeitserie.pvd'],
        visualisierungsart='Halbtransparentes Wasser + farbiger Schnitt + Strömungsrohre + Glaswände',
        simulationsmodell='2D Euler / CG; 3D-Darstellung durch Extrusion, w=0',
        keine_freie_oberflaeche=True,
        modellhinweis='Geschlossener Kanal mit oberer Wand, keine Flussoberflächen-Simulation.',
    )
    (folder / 'PraesentationInfo.json').write_text(
        json.dumps(presentation, ensure_ascii=False, indent=2), encoding='utf-8')
    return dict(folder=str(folder), frames=len(records), slices=len(slices), tubes=len(tubes), vortex=len(vortex_tubes),
                step_h=step_h, width=depth)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description='3D-Präsentationsgeometrie für vorhandene VTK-Euler/CG-Daten')
    p.add_argument('--daten', default='paraview_beispiel_t5')
    args = p.parse_args()
    print(prepare_visuals(args.daten))


# Deutsche Erklärung:
# Hier werden keine Geschwindigkeiten und keine Drücke neu ausgerechnet.
# Der Farbschnitt zeigt die tatsächlichen in der Euler/CG-Rechnung erzeugten Werte.
# Die Rohre entstehen aus bereits vorhandenen, räumlich dargestellten Stromlinien.
# Das dreidimensionale Kanalmodell stellt weiterhin nur ein extrudiertes 2D-Modell dar.
