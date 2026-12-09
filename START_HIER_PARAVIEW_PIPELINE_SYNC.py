"""ParaView 5.12.1: synchronisierte Python-Pipeline-Daten für h=0,5/1,0/1,5.

In ParaView: View -> Python Shell -> Run Script -> diese Datei auswählen.
Bitte eine NEUE ParaView-Sitzung benutzen (vorherige Einzelansicht schließen).

Nach dem Laden in der Python Shell:
    PV_MODUS('geschwindigkeit')   # gleiche Farblegende in allen drei Ansichten
    PV_MODUS('druck')
    PV_MODUS('stromlinien')
    PV_MODUS('gesamt')
    PV_ZEIT(5)                   # genau dieselbe CFD-Berechnung wie die Web-Tabelle
    PV_ZEIT(10)
    PV_ZEIT(20)
    PV_ANIMATION(400)             # 400 gleichmaessige Bild-Frames von t=0 bis t=20
    PV_MESSWERT()                # Messsonde x=3,y=0.5,z=0.75
    PV_TABELLE()                 # Gesamtwerte aus derselben Web-Zeit-Hoehen-Berechnung
    PV_KAMERA('2d')              # oder '3d'

Wissenschaftlicher Hinweis: die CFD-Rechnung ist ZWEIDIMENSIONAL, das
3D-Wasservolumen ist eine geometrische Extrusion mit Geschwindigkeit_z = 0.
"""
from pathlib import Path
import csv
from paraview.simple import (
    OpenDataFile, Show, Hide, ColorBy, GetColorTransferFunction,
    GetAnimationScene, CreateView, CreateLayout, SetActiveView,
    SetActiveSource, Render, RenderAllViews, GetActiveView,
    TemporalInterpolator,
    Glyph, Contour,
    Text,
    GetScalarBar,
)

DATEN_ORDNER = ''  # Optional: vollständigen Pfad zu paraview_pipeline_sync eintragen.
HOEHEN = (0.5, 1.0, 1.5)
ZEITEN = (0., 5., 10., 20.)  # offiziell vergleichbare Web-Zeitpunkte
ANIMATIONS_BILDER = 400
ANIMATIONS_BEGINN = 0.0
ANIMATIONS_ENDE = 20.0


def finde_ordner():
    if DATEN_ORDNER:
        folder = Path(DATEN_ORDNER).expanduser()
        if not (folder / 'hoehe_0_5' / 'Volumen_Euler_CG.pvd').is_file():
            raise FileNotFoundError('Falscher DATEN_ORDNER: ' + str(folder))
        return folder
    bases=[]
    if '__file__' in globals():
        try:
            bases.append(Path(__file__).resolve().parent)
        except Exception:
            pass
    bases += [Path.cwd(), Path.home()/'Desktop',Path.home()/'Downloads']
    for base in bases:
        for folder in (base/'paraview_pipeline_sync',base):
            if (folder/'hoehe_0_5'/'Volumen_Euler_CG.pvd').is_file():
                return folder
    # Der Script-Pfad wird beim ParaView-Run-Script nicht immer in __file__ gesetzt.
    for package in ('PyQt5.QtWidgets','PySide2.QtWidgets','PySide6.QtWidgets'):
        try:
            import importlib
            module = importlib.import_module(package)
            selected = module.QFileDialog.getExistingDirectory(
                None, 'Bitte paraview_pipeline_sync auswählen')
            if selected:
                folder=Path(selected)
                if (folder/'hoehe_0_5'/'Volumen_Euler_CG.pvd').is_file():
                    return folder
                raise FileNotFoundError('Datenordner enthält keine Höhe-0,5-Daten: '+str(folder))
        except ImportError:
            continue
    raise FileNotFoundError('3-Höhen-Daten nicht gefunden. ZIP vollständig entpacken und DATEN_ORDNER setzen.')


def optional(obj, prop, val):
    try:
        if obj.GetProperty(prop) is not None:
            setattr(obj, prop, val)
            return True
    except (AttributeError, ValueError, TypeError, RuntimeError):
        pass
    return False


def solid_color(source, view, rgb, opacity=1.0):
    rep=Show(source, view)
    rep.Representation='Surface'
    # ParaView 5.12.1: ColorBy(rep, None) kann wegen Association NONE abstuerzen.
    # Eine leere Datenfeldbezeichnung waehlt direkt eine einfarbige Darstellung.
    rep.ColorArrayName = ['POINTS', '']
    rep.DiffuseColor=list(rgb)
    rep.AmbientColor=list(rgb)
    rep.Opacity=opacity
    optional(rep,'Specular',.2)
    return rep



def make_layout():
    """Drei RenderViews untereinander; ein gemeinsamer Zeitschieber."""

    layout = CreateLayout('Euler + CG – Stufenhoehenvergleich')

    layout.SplitVertical(0, 1.0/3.0)
    layout.SplitVertical(2, 0.5)

    views = [CreateView('RenderView') for _ in HOEHEN]

    for cell, view in zip((1, 5, 6), views):
        layout.AssignView(cell, view)

        view.ViewSize = [1200, 300]

        optional(view, 'UseColorPaletteForBackground', 0)
        optional(view, 'UseGradientBackground', 0)
        optional(view, 'Background', [.88, .93, .97])
        optional(view, 'OrientationAxesVisibility', 0)
        optional(view, 'UseFXAA', 1)

    return layout, views



def setup_view(data, view, height, druckbereich):
    solid_color(data['stufe'],view,(.53,.56,.62),1)
    solid_color(data['kanten'],view,(.17,.24,.31),.96)
    solid_color(data['waende'],view,(.46,.73,.82),.12)
    solid_color(data['volumen'],view,(.22,.64,.82),.045)
    section=Show(data['schnitt'],view)
    section.Representation='Surface'
    ColorBy(section,('POINTS','Geschwindigkeitsbetrag'))
    section.Opacity=.96
    section.SetScalarBarVisibility(view,True)
    linien=Show(data['linien'],view)
    linien.Representation='Surface'
    # Keine problematische ColorBy(..., None)-Operation auf neuen Darstellungen.
    linien.ColorArrayName = ['POINTS', '']
    linien.DiffuseColor=[.05,.34,.55]
    optional(linien,'LineWidth',2.8)
    wirbel=solid_color(data['wirbel'],view,(1.,.48,.10),.96)
    # Geschwindigkeitsvektoren (Glyph)
    glyph = Glyph(Input=data['schnitt'], GlyphType='Arrow')
    glyph.OrientationArray = ['POINTS', 'Geschwindigkeit']
    glyph.ScaleArray = ['POINTS', 'No scale array']
    glyph.ScaleFactor = 0.20
    glyph.GlyphMode = 'Uniform Spatial Distribution (Surface Sampling)'
    glyph.MaximumNumberOfSamplePoints = 500
    glyph.Seed = 1
    glyph_rep = solid_color(glyph, view, (1., 1., 1.), 1.)
    Hide(glyph, view)
    # Druck-Isolinien (Contour)
    contour = Contour(Input=data['schnitt'])
    contour.ContourBy = ['POINTS', 'Druck']
    # 25 gleichmaessig verteilte Druckwerte
    p_min, p_max = druckbereich
    contour.Isosurfaces = [
        p_min + i * (p_max - p_min) / 24
        for i in range(25)
    ]
    contour_rep = solid_color(contour, view, (0.75, 1.0, 0.0), 1.)
    optional(contour_rep, 'LineWidth', 3.0)
    Hide(contour, view)

    
    # Beschriftung der Stufenhoehe
    label = Text()
    label.Text = f'Stufenhöhe h = {height:.1f}'

    label_rep = Show(label, view)
    label_rep.WindowLocation = 'Upper Left Corner'
    label_rep.Color = [0., 0., 0.]
    label_rep.FontSize = 16
    label_rep.Bold = 1

    SetActiveView(view)
    SetActiveSource(data['schnitt'])
    view.CameraParallelProjection=1
    view.CameraFocalPoint=[5,1,.75]
    view.CameraPosition=[11,5.6,14.8]
    view.CameraViewUp=[0,1,0]
    view.CameraParallelScale=7.0
    return {'schnitt': section,
        'linien': linien,
        'wirbel': wirbel,
        'glyph': glyph_rep,
        'kontur': contour_rep}


def laden():
    folder=finde_ordner()
    print('V15 | Quelle der Web-CFD-Daten:', folder, flush=True)
    for h in HOEHEN:
        d=folder/f'hoehe_{h:.1f}'.replace('.','_')
        for name in ('Volumen_Euler_CG.pvd','Mittelschnitt_Euler_CG.pvd',
                     'Stromlinien_Euler_CG.pvd','Rueckstroemung_Euler_CG.pvd',
                     'Stufenkoerper.vtp','Kanalwaende.vtp','Kanalkanten.vtp'):
            if not (d/name).is_file():
                raise FileNotFoundError(str(d/name))
    layout,views=make_layout()
    with (folder/'Alle_CFD_Aufnahmen.csv').open(encoding='utf-8-sig', newline='') as fh:
        alles = list(csv.DictReader(fh, delimiter=';'))
    if not alles:
        raise RuntimeError('Die CFD-Zeitreihe hat keine numerisch berechneten Werte.')
    pmin = min(float(r['min_druck']) for r in alles)
    pmax = max(float(r['max_druck']) for r in alles)
    umax = max(float(r['maximale_geschwindigkeit']) for r in alles)
    sp = max((pmax-pmin)*.04, .0001)
    skalen = {'druck':(pmin-sp,pmax+sp), 'geschwindigkeit':(0.,umax*1.04)}
    datasets={}
    displays={}
    for h,view in zip(HOEHEN,views):
        d=folder/f'hoehe_{h:.1f}'.replace('.','_')
        dat={
          'volumen':OpenDataFile(str(d/'Volumen_Euler_CG.pvd')),
          'schnitt':OpenDataFile(str(d/'Mittelschnitt_Euler_CG.pvd')),
          'linien':OpenDataFile(str(d/'Stromlinien_Euler_CG.pvd')),
          'wirbel':OpenDataFile(str(d/'Rueckstroemung_Euler_CG.pvd')),
          'stufe':OpenDataFile(str(d/'Stufenkoerper.vtp')),
          'waende':OpenDataFile(str(d/'Kanalwaende.vtp')),
          'kanten':OpenDataFile(str(d/'Kanalkanten.vtp')),
        }
        # Nur Datensaetze mit zeitlich UNVERAENDERLICHER Geometrie interpolieren.
        # Mittelschnitt und Volumen besitzen in allen echten CFD-Aufnahmen dieselben
        # Punkte/Zellen. Stromlinien/Rueckstroemung besitzen wechselnde Topologie
        # und werden deshalb nur an den tatsächlich exportierten CFD-Zeiten gezeigt.
        dat['schnitt_roh'] = dat['schnitt']
        dat['volumen_roh'] = dat['volumen']
        dat['schnitt'] = TemporalInterpolator(Input=dat['schnitt_roh'])
        dat['volumen'] = TemporalInterpolator(Input=dat['volumen_roh'])
        datasets[h]=dat
        displays[h]=setup_view(dat,view,h,skalen['druck'])
    scene=GetAnimationScene()
    scene.UpdateAnimationUsingDataTimeSteps()
    # 400 Wiedergabebilder, jedoch echte Feldaufnahmen aus dem Python-Lauf.
    # "Sequence" mit 400 Frames verteilt die Wiedergabe zwischen t=0 und t=20.
    # Die beiden TemporalInterpolator-Filter interpolieren nur Geschwindigkeit
    # und Druck; sie fuehren KEINE neuen CFD-Simulationen durch.
    scene.PlayMode = 'Sequence'
    scene.StartTime = ANIMATIONS_BEGINN
    scene.EndTime = ANIMATIONS_ENDE
    scene.NumberOfFrames = ANIMATIONS_BILDER
    optional(scene, 'LockStartTime', 1)
    optional(scene, 'LockEndTime', 1)
    scene.AnimationTime = ANIMATIONS_BEGINN
    global PV_VERGLEICH
    PV_VERGLEICH=dict(folder=folder, layout=layout, views=views, skalen=skalen,
                     datasets=datasets, displays=displays, scene=scene)
    PV_MODUS('gesamt')
    print('\nV14 EULER + CG: DREI HOEHEN GELADEN (0,5 / 1,0 / 1,5)')
    print('DREI unabhängige CFD-Rechnungen, gleiche Zeitleiste, gleiche Farbskala.')
    print('PV_MODUS("druck") / PV_MODUS("geschwindigkeit") / PV_MODUS("stromlinien")')
    print('PV_MODUS("glyph") / PV_MODUS("kontur")')
    print('PV_ZEIT(5), PV_ZEIT(10), PV_ZEIT(20), PV_MESSWERT(), PV_TABELLE()')
    print('Animation: SEQUENCE = 400 Frames (Index 0..399), CFD-Zeit 0..20.')
    print('Geschwindigkeit/Druck: zwischen gespeicherten ECHTEN CFD-Zuständen interpoliert.')
    print('Stromlinien/Rueckstroemung: echte gespeicherte Zustandsformen, nicht interpoliert.')
    print('CSV: ' + str(folder/'Vergleich_Punktwerte_x3_y0_5_z0_75.csv'))
    print('Gesamtwerte: ' + str(folder/'Vergleich_9_Messpunkte_WIE_WEB.csv'))
    print('Exakte tabellarische Checkpoints aus der Web-Rechenroutine: t=5/10/20.')
    print('KEINE volle 3D-CFD-Rechnung: Daten entlang z nur kopiert; w=0.')
    return PV_VERGLEICH




def PV_ANIMATION(bilder=400):
    """Stellt 400 (oder frei waehlbare) Wiedergabe-Frames ein.

    Nur die zeitlich unveraenderlichen CFD-Netze sind interpoliert. Eine hoehere
    Framezahl vermehrt NICHT die Anzahl numerischer Euler+CG-Rechnungen.
    """
    bilder = int(bilder)
    if bilder < 2 or bilder > 2000:
        raise ValueError('Anzahl der Frames: 2..2000')
    scene = PV_VERGLEICH['scene']
    scene.PlayMode = 'Sequence'
    scene.StartTime = ANIMATIONS_BEGINN
    scene.EndTime = ANIMATIONS_ENDE
    scene.NumberOfFrames = bilder
    optional(scene, 'LockStartTime', 1)
    optional(scene, 'LockEndTime', 1)
    scene.AnimationTime = ANIMATIONS_BEGINN
    RenderAllViews()
    print(f'Animation auf {bilder} Frames gesetzt; Index 0..{bilder - 1}.')
    print('CFD-Zeit 0..20, echte numerische Feldaufnahmen; 400 Anzeigebilder.')
    return bilder


def PV_MODUS(modus):
    if modus not in (
        'gesamt', 'druck', 'geschwindigkeit',
        'stromlinien', 'glyph', 'kontur'
    ):
        raise ValueError(
            'Modus: gesamt, druck, geschwindigkeit, '
            'stromlinien, glyph, kontur'
        )

    if 'PV_VERGLEICH' not in globals():
        raise RuntimeError('Zuerst laden() aufrufen.')

    feld = 'Druck' if modus in ('druck', 'kontur') \
        else 'Geschwindigkeitsbetrag'

    lut = GetColorTransferFunction(feld)

    try:
        lut.ApplyPreset('Cool to Warm (Extended)', True)
    except Exception:
        pass

    # Gemeinsame Farbskala aller CFD-Aufnahmen
    bounds = (
        PV_VERGLEICH['skalen']['druck']
        if feld == 'Druck'
        else PV_VERGLEICH['skalen']['geschwindigkeit']
    )

    optional(lut, 'AutomaticRescaleRangeMode', 'Never')

    for h, view in zip(HOEHEN, PV_VERGLEICH['views']):
        reps = PV_VERGLEICH['displays'][h]

        # Alte Farbskala ausblenden
        reps['schnitt'].SetScalarBarVisibility(view, False)

        # Hintergrundfeld
        ColorBy(reps['schnitt'], ('POINTS', feld))

        reps['schnitt'].Opacity = (
            .08 if modus == 'stromlinien'
            else .55 if modus == 'gesamt'
            else .98
        )

        reps['schnitt'].SetScalarBarVisibility(view, True)


        # Lesbare Farblegende
        scalar_bar = GetScalarBar(lut, view)
        scalar_bar.TitleColor = [0., 0., 0.]
        scalar_bar.LabelColor = [0., 0., 0.]


        # Bestehende Visualisierungen
        reps['linien'].Visibility = int(
            modus in ('gesamt', 'stromlinien')
        )
        reps['wirbel'].Visibility = int(modus == 'gesamt')

        # Neue Visualisierungen
        reps['glyph'].Visibility = int(modus == 'glyph')
        reps['kontur'].Visibility = int(modus == 'kontur')
    
    lut.RescaleTransferFunction(*bounds)

    RenderAllViews()

    print('Alle drei Höhen:', modus, ' | identische Farbskala')



def PV_ZEIT(t):
    if not ANIMATIONS_BEGINN <= float(t) <= ANIMATIONS_ENDE:
        raise ValueError('Simulationszeit muss zwischen 0 und 20 liegen.')
    PV_VERGLEICH['scene'].AnimationTime=float(t)
    RenderAllViews()
    print('Alle drei Höhen bei t=',t)
    if float(t) in ZEITEN:
        PV_MESSWERT()
        PV_TABELLE()
    else:
        print('Zwischenzeit: Geschwindigkeit/Druck nur linear interpoliert.')
        print('Keine exakten Punktmesswerte fuer diese Zwischenzeit gespeichert.')


def PV_MESSWERT():
    """Zeigt die in VTK gemessenen Größen am festen Punkt (3;0,5;0,75)."""
    path=PV_VERGLEICH['folder']/'Vergleich_Punktwerte_x3_y0_5_z0_75.csv'
    t=round(float(PV_VERGLEICH['scene'].AnimationTime),6)
    with path.open(encoding='utf-8-sig',newline='') as fh:
        rows=list(csv.DictReader(fh,delimiter=';'))
    matched=[r for r in rows if abs(float(r['t'])-t)<1e-6]
    print('Messpunkt x=3.0, y=0.5, z=0.75 | t=',t)
    print('    h         Druck          u_x          u_y          |u|')
    for row in matched:
        print(f"  {float(row['h']):4.1f}     {float(row['druck_am_punkt']): .6f}"
              f"     {float(row['ux_am_punkt']): .6f}"
              f"     {float(row['uy_am_punkt']): .6f}"
              f"     {float(row['geschwindigkeitsbetrag_am_punkt']): .6f}")
    if not matched:
        print('Keine exakt gespeicherten Werte für diesen Zeitpunkt (Animations-Zwischenbild).')




def PV_TABELLE():
    """Für t=5/10/20 exakt dieselben globalen Zahlen wie in der Web-Tabelle."""
    if 'PV_VERGLEICH' not in globals():
        raise RuntimeError('Zuerst die Szene laden.')
    path = PV_VERGLEICH['folder'] / 'Vergleich_9_Messpunkte_WIE_WEB.csv'
    t = round(float(PV_VERGLEICH['scene'].AnimationTime), 6)
    with path.open(encoding='utf-8-sig', newline='') as fh:
        rows = [r for r in csv.DictReader(fh, delimiter=';') if abs(float(r['t']) - t) < 1e-6]
    if not rows:
        print('Keine exakten Web-Vergleichswerte bei t=', t, '(Zwischenbild)')
        return
    print('WEB = PARAVIEW | numerischer Vergleich, t =', t)
    print('  h       Mittel |u|      Mittel p       CG gesamt      Res.        Rueckstromflaeche')
    for r in sorted(rows, key=lambda row: float(row['h'])):
        print(f"  {float(r['h']):3.1f}     {float(r['mittlere_geschwindigkeit']):10.7f}  "
              f"{float(r['mittlerer_druck']):11.7f}    "
              f"{int(r['druckiterationen_gesamt']):7d}   "
              f"{float(r['druckresiduum']):.7f}     "
              f"{float(r['rueckstroemungsflaeche']):.4f}")
    print('Rechenzeit kann zwischen Runs abweichen. Feldwerte stammen aus demselben Solver.')


def PV_KAMERA(modus='3d'):

    if modus not in ('3d', '2d'):
        raise ValueError("'3d' oder '2d'")

    for view in PV_VERGLEICH['views']:

        view.CameraFocalPoint = [5, 1, .75]
        view.CameraViewUp = [0, 1, 0]

        view.CameraPosition = (
            [5, 1, 20] if modus == '2d'
            else [11, 5.6, 14.8]
        )

        view.CameraParallelProjection = 1

        view.CameraParallelScale = (
            1.3 if modus == '2d' else 3.0
        )

    RenderAllViews()

    print('Kamera:', modus)




# Nur in einer frischen ParaView-Sitzung laden;
# bestehende V13-Szene bleibt als Datei erhalten.

print('V15 | Pipeline-SYNC (gleiche Solver-Zeitgrenzen wie Web-Tabelle) | 400 Bilder.', flush=True)

PV_VERGLEICH = laden()
PV_KAMERA('2d')

