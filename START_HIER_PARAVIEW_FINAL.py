"""ParaView 5.12.1, five CFD comparisons. Run in a fresh GUI Python Shell.
PV_MODUS(1..5) switches study; PV_ZEIT(t); PV_EXPORT('/path/to/frames')
Parameter studies interpolate fixed-topology flow fields between common stored snapshots. Lr uses a stored marker snapshot.
Switching deletes the current ParaView pipeline (use a dedicated session).
"""
from pathlib import Path
import csv, json, math, tempfile, xml.etree.ElementTree as ET
from paraview.simple import *
from paraview import NotSupportedException
BASE = (
    Path(__file__).resolve().parent
    if "__file__" in globals()
    else Path.cwd()
)
PV = None
TMP = tempfile.TemporaryDirectory(prefix='cfd_pvd_')
DARK=[.20,.27,.35]; LIGHT=[.88,.93,.97]; WHITE=[.96,.96,.96]
BLUE=[.04,.38,.58]; RED=[.83,.045,.12]

def opt(o,k,v):
    try: setattr(o,k,v)
    except (AttributeError,ValueError,TypeError,RuntimeError,NotSupportedException): pass

def solid(s,v,c):
    r=Show(s,v); r.ColorArrayName=['POINTS','']; r.DiffuseColor=c; r.AmbientColor=c
    opt(r,'Ambient',1.); opt(r,'Diffuse',0.); return r

def text(v,s,where,c):
    a=Text(); a.Text=s; r=Show(a,v); r.WindowLocation=where; r.Color=c; r.FontSize=19; return r

def clear():
    # Dedicated session: remove downstream filters before their inputs.
    for s in reversed(list(GetSources().values())): Delete(s)
    for v in list(GetViews()): Delete(v)
    for l in list(GetLayouts().values()): RemoveLayout(l)

def read(folder,name,times=None):
    p=folder/(name+'_Euler_CG.pvd')
    if times is not None:
        root=ET.parse(p); coll=root.getroot().find('Collection')
        for e in list(coll):
            if not any(abs(float(e.attrib['timestep'])-t)<1e-7 for t in times): coll.remove(e)
            else: e.set('file',str((folder/e.attrib['file']).resolve()))
        dest=Path(TMP.name)/(folder.parent.name+'_'+folder.name+'_'+name+'.pvd'); root.write(dest,encoding='utf-8',xml_declaration=True); p=dest
    return OpenDataFile(str(p))

def layout_views(n, legend=False):
    l=CreateLayout(name='CFD Vergleich'); cells=[]; node=0
    if legend:
        l.SplitVertical(0,.84); node=1
    for i in range(n-1):
        l.SplitVertical(node,1./(n-i)); cells.append(2*node+1); node=2*node+2
    cells.append(node); vs=[]
    for cell in cells:
        v=CreateView('RenderView'); l.AssignView(cell,v); v.UseColorPaletteForBackground=0
        opt(v,'BackgroundColorMode','Single Color'); v.OrientationAxesVisibility=0; opt(v,'InteractionMode','2D'); vs.append(v)
    lv=None
    if legend:
        lv=CreateView('RenderView'); l.AssignView(2,lv); lv.UseColorPaletteForBackground=0
        opt(lv,'BackgroundColorMode','Single Color'); lv.Background=DARK; lv.OrientationAxesVisibility=0
    l.SetSize(1920,1080); return l,vs,lv

def camera(v, grid=False):
    # Reserve top space for annotations and bottom space for the grid ruler.
    center_y=0.98 if grid else 1.10
    v.CameraPosition=[5,center_y,20]; v.CameraFocalPoint=[5,center_y,.75]; v.CameraViewUp=[0,1,0]; v.CameraParallelProjection=1
    v.CameraParallelScale=max(1.32 if grid else 1.20,5.20*float(v.ViewSize[1])/max(1,v.ViewSize[0]))

def flow_lines(vol,h,reverse):
    f=ProgrammableFilter(Input=vol); f.OutputDataSetType='vtkPolyData'
    f.Script='H = '+repr(float(h))+'\nREVERSE = '+repr(reverse)+'\n'+r"""
import vtk, math
src=self.GetInputDataObject(0,0)
out=self.GetOutputDataObject(0)
pts=vtk.vtkPoints(); lines=vtk.vtkCellArray()
vel=vtk.vtkDoubleArray(); vel.SetName('Geschwindigkeit'); vel.SetNumberOfComponents(3)
# Sample the actual midplane velocity, including weak developing reverse flow.
seeds=vtk.vtkPoints()
for j in range(1,31):
    for i in range(1,161): seeds.InsertNextPoint(2+i*7.99/161,H*j/31,.75)
cloud=vtk.vtkPolyData(); cloud.SetPoints(seeds)
probe=vtk.vtkProbeFilter(); probe.SetInputData(cloud); probe.SetSourceData(src); probe.Update()
p=probe.GetOutput(); u=p.GetPointData().GetArray('Geschwindigkeit'); mask=p.GetPointData().GetArray('vtkValidPointMask')
neg=[i for i in range(p.GetNumberOfPoints()) if u is not None and mask.GetTuple1(i) and u.GetTuple3(i)[0]<-1e-10]
chosen=[]
if REVERSE and neg:
    # Three separated seeds; no minimum vortex age or closure requirement.
    chosen=[min(neg,key=lambda i:u.GetTuple3(i)[0])]
    for frac in (.35,.7):
        xmin=min(p.GetPoint(i)[0] for i in neg); xmax=max(p.GetPoint(i)[0] for i in neg)
        q=min(neg,key=lambda i: (p.GetPoint(i)[0]-xmin-frac*(xmax-xmin))**2+(p.GetPoint(i)[1]-.3*H)**2)
        if all(math.dist(p.GetPoint(q),p.GetPoint(k))>.08*H for k in chosen): chosen.append(q)
starts=[p.GetPoint(i) for i in chosen] if REVERSE else [(.2,H+.07+j*(1.86-H)/6,.75) for j in range(7)]
for q in starts:
    tr=vtk.vtkStreamTracer(); tr.SetInputData(src); tr.SetStartPosition(*q)
    tr.SetInputArrayToProcess(0,0,0,0,'Geschwindigkeit'); tr.SetIntegratorTypeToRungeKutta45()
    tr.SetIntegrationDirectionToForward(); tr.SetMaximumPropagation(24 if REVERSE else 13); tr.SetMaximumNumberOfSteps(4000); tr.SetMaximumIntegrationStep(.2); tr.SetTerminalSpeed(1e-10); tr.Update()
    d=tr.GetOutput(); a=d.GetPointData().GetArray('Geschwindigkeit')
    for k in range(d.GetNumberOfCells() if a is not None else 0):
        ids=d.GetCell(k).GetPointIds(); path=[]; departed=False; closed=False
        for j in range(ids.GetNumberOfIds()):
            idx=ids.GetId(j); r=d.GetPoint(idx)
            if REVERSE and (r[0]<2 or r[1]<0 or r[1]>H): break
            path.append(idx)
            if REVERSE:
                dist=math.dist(q,r)
                if dist>.10*H: departed=True
                if departed and dist<.035*H: closed=True; break
        if REVERSE and not closed:
            # Keep developing reverse branches, plus a turning positive branch
            # only when it turns back again; never extend into the main flow.
            lastneg=max((j for j,idx in enumerate(path) if a.GetTuple3(idx)[0]<-1e-10),default=-1)
            path=path[:lastneg+1]
        if len(path)<2: continue
        lines.InsertNextCell(len(path))
        for idx in path:
            lines.InsertCellPoint(pts.InsertNextPoint(d.GetPoint(idx))); vel.InsertNextTuple(a.GetTuple3(idx))
out.SetPoints(pts); out.SetLines(lines); out.GetPointData().AddArray(vel)
"""
    return f

def tracer_pair(vol,v,h):
    for reverse,c in ((False,WHITE),(True,RED)):
        s=flow_lines(vol,h,reverse)
        tube=Tube(Input=s); tube.Radius=.012; tube.NumberofSides=10
        r=solid(tube,v,c); opt(r,'Ambient',.35); opt(r,'Diffuse',.65)
        g=Glyph(Input=s,GlyphType='Cone'); g.OrientationArray=['POINTS','Geschwindigkeit']; g.ScaleArray=['POINTS','No scale array']; g.ScaleFactor=.12
        g.GlyphMode='Uniform Spatial Distribution (Bounds Based)'; g.MaximumNumberOfSamplePoints=5 if reverse else 18; g.Seed=1
        solid(g,v,c)

def length_annotation(folder,times,v,label,ink, show_length=False):
    source=read(folder,'Wiederanlegung',times)
    f=ProgrammableFilter(Input=source); f.OutputDataSetType='vtkTable'
    f.Script='LABEL = '+repr(label)+'\n'+r"""
import vtk, math
src=self.GetInputDataObject(0,0); a=src.GetFieldData().GetArray('Wiederanlegelaenge')
value=a.GetTuple1(0) if a is not None and a.GetNumberOfTuples() else float('nan')
col=vtk.vtkStringArray(); col.SetName('Text'); col.InsertNextValue(LABEL+' | Lr (Aufnahme) = '+(format(value,'.3f') if math.isfinite(value) else '–'))
out=self.GetOutputDataObject(0); out.Initialize(); out.AddColumn(col)
"""
    # vtkTable with a string column can be displayed directly as text.
    r=Show(f,v,'TextSourceRepresentation'); r.WindowLocation='Upper Left Corner'; r.Color=ink; r.FontSize=19
    if show_length:
        r.FontSize=13
        line=ProgrammableFilter(Input=source); line.OutputDataSetType='vtkPolyData'
        line.Script=r"""
import vtk, math
src=self.GetInputDataObject(0,0); out=self.GetOutputDataObject(0)
pts=vtk.vtkPoints(); cells=vtk.vtkCellArray()
a=src.GetFieldData().GetArray('Wiederanlegepunkt')
x=a.GetTuple1(0) if a is not None and a.GetNumberOfTuples() else float('nan')
if math.isfinite(x) and 2 <= x <= 10:
    for p,q in [((2,-.12,.8),(x,-.12,.8)),((2,-.19,.8),(2,-.05,.8)),((x,-.19,.8),(x,-.05,.8))]:
        cells.InsertNextCell(2); cells.InsertCellPoint(pts.InsertNextPoint(p)); cells.InsertCellPoint(pts.InsertNextPoint(q))
out.Initialize(); out.SetPoints(pts); out.SetLines(cells)
"""
        gold=[1.,.79,.30]; r.Color=gold
        lr=solid(line,v,gold); lr.LineWidth=3
    return source

def regular_glyph(section,v):
    p=ProgrammableFilter(Input=section); p.OutputDataSetType='vtkPolyData'
    p.Script=r"""
import vtk, math
src=self.GetInputDataObject(0,0)
seeds=vtk.vtkPoints()
z=(src.GetBounds()[4]+src.GetBounds()[5])/2
for j in range(7):
    for i in range(35): seeds.InsertNextPoint(.18+i*9.64/34,.14+j*1.72/6,z)
cloud=vtk.vtkPolyData(); cloud.SetPoints(seeds)
probe=vtk.vtkProbeFilter(); probe.SetInputData(cloud); probe.SetSourceData(src); probe.Update()
d=probe.GetOutput(); a=d.GetPointData().GetArray('Geschwindigkeit'); m=d.GetPointData().GetArray('vtkValidPointMask')
pts=vtk.vtkPoints(); verts=vtk.vtkCellArray(); vel=vtk.vtkDoubleArray(); vel.SetName('Geschwindigkeit'); vel.SetNumberOfComponents(3)
for i in range(d.GetNumberOfPoints()):
    if a is None or m is None or not m.GetTuple1(i): continue
    u=a.GetTuple3(i)
    if math.hypot(u[0],u[1])<=1e-10: continue
    k=pts.InsertNextPoint(d.GetPoint(i)); verts.InsertNextCell(1); verts.InsertCellPoint(k); vel.InsertNextTuple(u)
out=self.GetOutputDataObject(0); out.Initialize(); out.SetPoints(pts); out.SetVerts(verts); out.GetPointData().AddArray(vel)
"""
    g=Glyph(Input=p,GlyphType='Arrow'); g.OrientationArray=['POINTS','Geschwindigkeit']; g.ScaleArray=['POINTS','No scale array']; g.ScaleFactor=.23; g.GlyphMode='All Points'
    opt(g.GlyphType,'TipRadius',.13); opt(g.GlyphType,'ShaftRadius',.045)
    return solid(g,v,WHITE)

def PV_MODUS(mode, interpolate=False):
    global PV
    names={'geschwindigkeit':1,'druck':2,'stromlinien':3,'gitter':4,'gesamt':5,'reynolds':5}
    mode=names.get(mode,mode)
    if mode not in (1,2,3,4,5): raise ValueError('PV_MODUS(1..5)')
    height=mode<=3; base=BASE/('paraview_pipeline_sync_fein' if height else 'paraview_gitterstudie_video' if mode==4 else 'paraview_reynolds_studie_video')
    if height: cases=[(base/f'hoehe_{h:.1f}'.replace('.','_'),h,f'Stufenhöhe h = {h:.1f}') for h in (.5,1.,1.5)]; times=None
    else:
        cases=[]; ts=[]
        for f in sorted(base.glob('Gitter_*' if mode==4 else 'Re_*')):
            m=json.loads((f/'Modellinfo.json').read_text()); p=m['parameter']; nx=p['imax']; ny=p['jmax']; re=p['Re']
            if mode==5 and re not in (10,100,200): continue
            cases.append((f,p['h'],f'Gitter {nx} × {ny} | dx = {p["xlength"]/nx:g}' if mode==4 else f'Re = {re:g}')); ts.append(set(round(t,8) for t in m['exportzeiten']))
        cases.sort(key=lambda a: int(a[0].name.split('_')[1].split('x')[0]))
        if len(cases)!=(4 if mode==4 else 3): raise ValueError('Unvollständige Studie: '+str(base))
        times=sorted(set.intersection(*ts))
        if not times: raise ValueError('Keine gemeinsamen Zeiten')
    for f,h,label in cases:
        for name in ('Volumen_Euler_CG.pvd','Mittelschnitt_Euler_CG.pvd','Stufenkoerper.vtp') + (('Wiederanlegung_Euler_CG.pvd',) if not height else ()):
            if not (f/name).exists(): raise FileNotFoundError(str(f/name))
    with (base/'Alle_CFD_Aufnahmen.csv').open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f,delimiter=';'))
    if not height: rows=[r for r in rows if r['fall'] in {f.name for f,_,_ in cases}]
    umax=max(float(r['maximale_geschwindigkeit']) for r in rows)*1.04; lo=min(float(r['min_druck']) for r in rows); hi=max(float(r['max_druck']) for r in rows)
    clear(); layout,views,legend_view=layout_views(len(cases), True); records=[]; field='Druck' if mode==2 else 'Geschwindigkeitsbetrag'; dark=True; ink=WHITE if dark else [.10,.17,.23]
    lut=GetColorTransferFunction(field)
    for (f,h,label),v in zip(cases,views):
        v.Background=DARK if dark else LIGHT
        raw=read(f,'Mittelschnitt',times); volraw=read(f,'Volumen',times) if mode in (3,4,5) else None
        section=raw if mode==1 and not interpolate else TemporalInterpolator(Input=raw)
        vol=TemporalInterpolator(Input=volraw) if volraw is not None else None
        step=OpenDataFile(str(f/'Stufenkoerper.vtp')); solid(step,v,[.53,.56,.62])
        rep=solid(section,v,[.94,.96,.98]); marker=None
        if mode in (1,2,3,4,5):
            ColorBy(rep,('POINTS',field)); opt(rep,'Ambient',1.); opt(rep,'Diffuse',0.)
        if mode==1:
            # Avoid interactive LOD switching while testing playback.
            opt(v,'LODThreshold',1e9)
            opt(v,'UseLODRendering',0)
            regular_glyph(section,v)
        if mode==2:
            c=Contour(Input=section); c.ContourBy=['POINTS','Druck']; c.Isosurfaces=[x for x in [-.25,-.2,-.15,-.1,-.05,0,.05,.1,.2,.3,.4,.5,.7,1.,1.4,1.8] if lo<x<hi]; solid(c,v,[.10,.12,.18]).LineWidth=2
        if mode==4:
            # Display only the front boundary of the extruded mesh, avoiding
            # overlapping front/back edges. Preserve original cell values.
            mesh=ExtractSurface(Input=vol)
            front=ProgrammableFilter(Input=mesh); front.OutputDataSetType='vtkPolyData'
            front.Script=r"""
import vtk
src=self.GetInputDataObject(0,0); out=self.GetOutputDataObject(0)
z=src.GetBounds()[5]; tol=1e-7*max(1.,abs(z))
ids=vtk.vtkIdList()
for i in range(src.GetNumberOfCells()):
    cell=src.GetCell(i)
    if cell.GetCellDimension()==2 and all(abs(src.GetPoint(cell.GetPointId(j))[2]-z)<tol for j in range(cell.GetNumberOfPoints())): ids.InsertNextId(i)
e=vtk.vtkExtractCells(); e.SetInputData(src); e.SetCellList(ids); e.Update()
g=vtk.vtkGeometryFilter(); g.SetInputConnection(e.GetOutputPort()); g.Update(); out.ShallowCopy(g.GetOutput())
"""
            rep.Visibility=0; rep=Show(front,v); rep.Representation='Surface'; ColorBy(rep,('CELLS',field)); opt(rep,'Ambient',1.); opt(rep,'Diffuse',0.)
            edges=ExtractEdges(Input=front); er=solid(edges,v,[.15,.13,.24]); er.LineWidth=1.
            er.Opacity=[.65,.40,.20,.09][len(records)]

        if mode in (3,5):
            tracer_pair(vol,v,h)
        if mode in (4,5):
            marker=length_annotation(f,times,v,label,ink,show_length=(mode==4))
        else:
            text(v,label,'Upper Left Corner',ink)
        clock=AnnotateTimeFilter(Input=section); clock.Format='t = {time:.2f}'; cr=Show(clock,v); cr.WindowLocation='Upper Right Corner'; cr.Color=ink; cr.FontSize=19
        records.append((v,rep,raw,volraw,marker))
    if mode in (1,4):
        lut.ApplyPreset('Plasma (matplotlib)',True); lut.RescaleTransferFunction(0,umax)
    if mode==2:
        lo=min(lo,-1e-6); hi=max(hi,1e-6); points=[(lo,[.08,.20,.55]),(0,[.79,.81,.85]),(hi,[.55,.025,.035])]
        for x,c in [(-.15,[.15,.40,.85]),(.15,[.91,.32,.30]),(.5,[.79,.065,.075])]:
            if lo<x<hi: points.append((x,c))
        lut.RGBPoints=[z for x,c in sorted(points) for z in [x,*c]]; lut.ColorSpace='RGB'; lut.RescaleTransferFunction(lo,hi)
    if mode in (3,5):
        shared_max=umax
        other=BASE/('paraview_reynolds_studie_video' if mode==3 else 'paraview_pipeline_sync_fein')/'Alle_CFD_Aufnahmen.csv'
        with other.open(encoding='utf-8-sig') as cf:
            shared_max=max(shared_max,1.04*max(float(row['maximale_geschwindigkeit']) for row in csv.DictReader(cf,delimiter=';')))
        lut.RGBPoints=[0.,.045,.09,.19, shared_max*.30,.08,.28,.43, shared_max*.65,.10,.48,.60, shared_max,.32,.78,.79]; lut.ColorSpace='RGB'; lut.RescaleTransferFunction(0,shared_max)
    if mode in (1,2,3,4,5):
        lut.AutomaticRescaleRangeMode='Never'
        for v,r,*_ in records: r.SetScalarBarVisibility(v,False)
        v,r,*_=records[-1];
        if legend_view is not None:
            v=legend_view; bar=GetScalarBar(lut,v); bar.Visibility=1
        else:
            r.SetScalarBarVisibility(v,True); bar=GetScalarBar(lut,v)
        heading='Druck' if mode==2 else 'Geschwindigkeit';
        if mode in (3,5): heading += '   |   Weiss: Hauptströmung   |   Rot: Rezirkulation / Rückströmung'
        heading_rep=text(legend_view,heading,'Upper Center',ink); heading_rep.FontSize=12
        bar.Title=''; bar.ComponentTitle=''; bar.TitleColor=ink; bar.LabelColor=ink; bar.Orientation='Horizontal'; bar.WindowLocation='Any Location'; bar.Position=[.18,.08]; opt(bar,'TitleFontSize',12); opt(bar,'LabelFontSize',12); bar.ScalarBarLength=.64; opt(bar,'ScalarBarThickness',12); opt(bar,'UseCustomLabels',1); opt(bar,'CustomLabels',[lo+(hi-lo)*i/4 for i in range(5)] if mode==2 else [(shared_max if mode in (3,5) else umax)*i/4 for i in range(5)]); opt(bar,'AutomaticLabelFormat',0); opt(bar,'LabelFormat','%.2f'); opt(bar,'RangeLabelFormat','%.2f')
    scene=GetAnimationScene(); scene.UpdateAnimationUsingDataTimeSteps(); scene.PlayMode='Sequence'; scene.StartTime=0; scene.EndTime=20 if height else times[-1]; scene.NumberOfFrames=400; opt(scene,'LockStartTime',1); opt(scene,'LockEndTime',1); scene.AnimationTime=0
    PV=dict(mode=mode,layout=layout,views=views,records=records,scene=scene,times=times)
    RenderAllViews(); PV_KAMERA(); PV_ZEIT(0)
    print('Modus',mode,'| Zeiten:', ('0..20, interpoliert' if mode!=1 or interpolate else '0..20, gespeicherte Aufnahmen') if height else times)

def PV_KAMERA():
    for v in PV['views']: camera(v,PV['mode']==4)
    RenderAllViews()

def PV_ZEIT(t):
    t=float(t); times=PV['times']
    if times is not None:
        if not times[0]<=t<=times[-1]: raise ValueError('Zeit außerhalb der Studie')
    elif not 0<=t<=20: raise ValueError('Zeit 0..20')
    PV['scene'].AnimationTime=t
    for v,r,raw,vol,marker in PV['records']:
        v.ViewTime=t
        if times is not None:
            for s in (raw,vol,marker):
                if s is not None: s.UpdatePipeline(t)
    RenderAllViews()

def PV_BLINK_TEST(interpolate=False):
    """Rebuild mode 1 with or without temporal interpolation."""
    PV_MODUS(1,interpolate=interpolate)

def PV_EXPORT(folder):
    """400 PNG frames; mode 1 uses stored snapshots by default."""
    folder=Path(folder).expanduser(); folder.mkdir(parents=True,exist_ok=True)
    PV_KAMERA()
    end=PV['times'][-1] if PV['times'] else 20
    times=[end*i/399 for i in range(400)]
    for i,t in enumerate(times):
        PV_ZEIT(t); SaveScreenshot(str(folder/f'frame.{i:04d}.png'),PV['layout'],ImageResolution=[1920,1080])
    print('Export:',len(times),'Bilder',folder)

PV_MODUS(1)
print('PV_MODUS(1..5), PV_ZEIT(t), PV_KAMERA(), PV_EXPORT(Ordner)')
