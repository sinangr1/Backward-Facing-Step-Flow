"""ParaView 5.12: synchroner Vergleich gespeicherter Reynolds-Studien.
Im ParaView Python Shell mit Run Script starten. PV_LADEN(Pfad) wechselt Daten.
"""
from pathlib import Path
import json, csv, math
from paraview.simple import *

PV = None

def PV_LADEN(pfad):
    global PV
    base = Path(pfad).expanduser().resolve()
    cases = []
    for folder in (base/f'Re_{re}' for re in (10,100,200)):
        meta = json.loads((folder/'Modellinfo.json').read_text())
        cases.append((meta['parameter']['Re'], folder, meta))
    cases.sort(key=lambda c:c[0])
    if len(cases)!=3:
        raise ValueError('Drei vollständige Reynolds-Fälle erforderlich.')
    with (base/'Alle_CFD_Aufnahmen.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f, delimiter=';'))
    rows = [r for r in rows if r['fall'] in {folder.name for _,folder,_ in cases}]
    # Nur exakt gemeinsam gespeicherte Zeiten (keine zeitliche Interpolation).
    times = sorted(set.intersection(*(set(round(t,8) for t in m['exportzeiten']) for _,_,m in cases)))
    if not times: raise ValueError('Keine gemeinsamen Exportzeiten.')
    layout = CreateLayout(name='Reynolds-Studie')
    cells = []
    node = 0
    for i in range(len(cases)-1):
        layout.SplitVertical(node,1.0/(len(cases)-i))
        cells.append(2*node+1); node=2*node+2
    cells.append(node)
    views=[]; records=[]
    for cell,(_,folder,meta) in zip(cells,cases):
        p=meta['parameter']; nx,ny=p['imax'],p['jmax']
        view=CreateView('RenderView'); layout.AssignView(cell,view)
        view.UseColorPaletteForBackground=0; view.Background=[.88,.93,.97]
        view.OrientationAxesVisibility=0
        def reader(name): return OpenDataFile(str(folder/(name+'_Euler_CG.pvd')))
        section=reader('Mittelschnitt'); volume=reader('Volumen')
        # Oberseite der originalen Hexaeder: rechteckige Zellen, keine Schnitt-Triangulierung.
        mesh=ExtractSurface(Input=volume)
        rep=Show(section,view); meshrep=Show(mesh,view); meshrep.Representation='Surface With Edges'
        lines=reader('Stromlinien'); reverse=reader('Rueckstroemung'); reattach=reader('Wiederanlegung')
        glyph=Glyph(Input=section,GlyphType='Arrow'); glyph.OrientationArray=['POINTS','Geschwindigkeit']; glyph.ScaleArray=['POINTS','No scale array']; glyph.ScaleFactor=.18; glyph.GlyphMode='Uniform Spatial Distribution (Surface Sampling)'; glyph.MaximumNumberOfSamplePoints=400
        contour=Contour(Input=section); contour.ContourBy=['POINTS','Druck']
        extras={}
        for key,src,color in [('stromlinien',lines,[.05,.34,.55]),('rueck',reverse,[1,.48,.1]),('wiederanlegelaenge',reattach,[.15,.65,.1]),('glyph',glyph,[1,1,1]),('kontur',contour,[.1,.8,.1])]:
            r=Show(src,view); r.ColorArrayName=['POINTS','']; r.DiffuseColor=color; r.LineWidth=3; r.PointSize=8; extras[key]=r
        label=Text(); label.Text=''; lr=Show(label,view); lr.WindowLocation='Upper Left Corner'; lr.Color=[0,0,0]; lr.FontSize=13
        records.append(dict(view=view,rep=rep,mesh=meshrep,extras=extras,contour=contour,label=label,folder=folder.name,p=p))
        views.append(view)
    bounds={'Geschwindigkeitsbetrag':(0,max(float(r['maximale_geschwindigkeit']) for r in rows)*1.04), 'Druck':(min(float(r['min_druck']) for r in rows),max(float(r['max_druck']) for r in rows)), 'Wirbelstaerke':(-max(abs(float(r['maximale_wirbelstaerke'])) for r in rows),max(abs(float(r['maximale_wirbelstaerke'])) for r in rows))}
    for k,(lo,hi) in list(bounds.items()):
        if hi<=lo: bounds[k]=(lo-1e-6,hi+1e-6)
    for r in records:
        lo,hi=bounds['Druck']; r['contour'].Isosurfaces=[lo+i*(hi-lo)/24 for i in range(25)]
    scene=GetAnimationScene(); scene.UpdateAnimationUsingDataTimeSteps()
    PV=dict(records=records,rows=rows,times=times,scene=scene,bounds=bounds,layout=layout)
    PV_KAMERA(); PV_MODUS('geschwindigkeit'); PV_ZEIT(times[0])

def PV_KAMERA():
    for r in PV['records']:
        v=r['view']; v.CameraPosition=[5,1,20]; v.CameraFocalPoint=[5,1,.75]; v.CameraViewUp=[0,1,0]; v.CameraParallelProjection=1; v.CameraParallelScale=1.35
    RenderAllViews()

def PV_MODUS(modus):
    allowed=['gitter','geschwindigkeit','druck','glyph','kontur','stromlinien','wirbelstaerke','wiederanlegelaenge','gesamt']
    if modus not in allowed: raise ValueError(str(allowed))
    field={'druck':'Druck','kontur':'Druck','wirbelstaerke':'Wirbelstaerke'}.get(modus,'Geschwindigkeitsbetrag')
    lut=GetColorTransferFunction(field); lut.ApplyPreset('Cool to Warm (Extended)',True)
    for r in PV['records']:
        v=r['view']; rep=r['rep']; mesh=r['mesh']
        for name in PV['bounds']: GetScalarBar(GetColorTransferFunction(name),v).Visibility=0
        rep.Visibility=int(modus!='gitter'); mesh.Visibility=int(modus=='gitter')
        ColorBy(mesh,('CELLS','Geschwindigkeitsbetrag')); ColorBy(rep,('POINTS',field))
        rep.Opacity=.55 if modus in ('stromlinien','gesamt','wiederanlegelaenge') else 1
        (mesh if modus=='gitter' else rep).SetScalarBarVisibility(v,True)
        bar=GetScalarBar(GetColorTransferFunction('Geschwindigkeitsbetrag' if modus=='gitter' else field),v); bar.TitleColor=[0,0,0]; bar.LabelColor=[0,0,0]
        for k,extra in r['extras'].items(): extra.Visibility=int(k==modus or (modus=='gesamt' and k in ('stromlinien','rueck','wiederanlegelaenge')))
    lut.RescaleTransferFunction(*PV['bounds'][field]); lut.AutomaticRescaleRangeMode='Never'
    RenderAllViews()

def PV_ZEIT(t):
    t=float(t)
    match=[x for x in PV['times'] if abs(x-t)<1e-7]
    if not match: raise ValueError('Gemeinsame Exportzeiten: '+str(PV['times']))
    t=match[0]; PV['scene'].AnimationTime=t
    for r in PV['records']:
        p=r['p']; nx,ny=p['imax'],p['jmax']
        row=next((a for a in PV['rows'] if a['fall']==r['folder'] and abs(float(a['t'])-t)<1e-7),{})
        val=row.get('wiederanlegelaenge',''); lr='nicht bestimmt' if val in ('','None') else f'{float(val):.4f}'
        r['label'].Text=f'Re={p["Re"]:g} | Gitter {nx} x {ny} | dx={p["xlength"]/nx:g} | t={t:g} | Lr={lr}'
    RenderAllViews()

base=Path.home()/'CFD_new'
folder=base/'paraview_reynolds_studie'
if not folder.exists(): folder=base/'paraview_reynolds_test'
PV_LADEN(folder)
print('PV_MODUS("gitter"), PV_ZEIT(t), PV_KAMERA(); Zeiten:',PV['times'])
