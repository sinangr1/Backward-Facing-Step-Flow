"""EULER+CG: fotonahes 3D-LABORMODELL eines rueckwaertsgerichteten Stufenkanals.

ParaView 5.12.x: View > Python Shell > Run Script > START_HIER_PARAVIEW_V9.py
Voraussetzung: komplett entpackter Projektordner mit paraview_beispiel_t5/.

WICHTIG: Echte Daten: 2D Euler + CG, h=1.0, t=0..5 (11 CFD-Zustaende).
3D-Ausdehnung, Glas, Beton, Licht, Stahl und Partikel sind NUR VISUALISIERUNG.
Eine freie Wasseroberflaeche oder 3D-Fluidphysik wird NICHT berechnet.
"""
from pathlib import Path
import os
from paraview.simple import (OpenDataFile, Show, Hide, GetAnimationScene,
    GetActiveViewOrCreate, ColorBy, GetColorTransferFunction, Render, SetActiveSource,
    SaveScreenshot)

# Optionen fuer die Vorfuehrung; jederzeit in dieser Datei anpassbar.
MODUS = 'gesamt'        # 'gesamt', 'geschwindigkeit', 'druck', 'stromlinien'
HOHE_QUALITAET = False # True: OSPRay Path Tracer (nur wenn vorhanden, kann langsam sein)
ANZEIGE_ZEIT = 5.0
# Optional: bei Problemen mit der Ordnerauswahl hier den absoluten Pfad eintragen.
# Beispiel: DATEN_ORDNER = r'C:\Users\Name\Desktop\V9\paraview_beispiel_t5'
DATEN_ORDNER = ''


def suche_daten():
    if DATEN_ORDNER:
        d=Path(DATEN_ORDNER).expanduser()
        if (d/'Partikel_Euler_CG_60s.pvd').is_file(): return d
        raise FileNotFoundError('DATEN_ORDNER ungueltig: '+str(d))
    suchorte=[]
    if '__file__' in globals():
        try: suchorte.append(Path(__file__).resolve().parent)
        except Exception: pass
    suchorte += [Path.cwd(), Path.home()/'Desktop']
    for p in suchorte:
        for d in (p/'paraview_beispiel_t5',p):
            if (d/'Partikel_Euler_CG_60s.pvd').exists() and (d/'Studio_Stahl.vtp').exists():
                return d
    # In einigen ParaView-Versionen ist __file__ bei Run Script nicht definiert.
    for paket in ('PyQt5.QtWidgets','PySide2.QtWidgets','PySide6.QtWidgets'):
        try:
            from importlib import import_module
            qt=import_module(paket)
            folder=qt.QFileDialog.getExistingDirectory(None,'Bitte paraview_beispiel_t5 waehlen')
            if folder and (Path(folder)/'Partikel_Euler_CG_60s.pvd').exists():
                return Path(folder)
        except ImportError:
            continue
    raise FileNotFoundError('Datenordner nicht gefunden. ZIP vollstaendig entpacken und paraview_beispiel_t5 auswaehlen.')


def optional(proxy,name,value):
    try:
        if proxy.GetProperty(name) is not None:
            setattr(proxy,name,value)
            return True
    except (AttributeError,ValueError,TypeError,RuntimeError):
        pass
    return False


def material(src,view,name,color,opacity=1.0,metal=0.0,rough=.7):
    obj=Show(src,view)
    obj.Representation='Surface'
    obj.ColorArrayName = ['POINTS', '']; ColorBy(obj, None)
    obj.DiffuseColor=list(color)
    obj.AmbientColor=list(color)
    obj.Opacity=opacity
    optional(obj,'Interpolation','PBR')
    optional(obj,'Metallic',metal)
    optional(obj,'Roughness',rough)
    optional(obj,'Specular',.25 if rough>.2 else .55)
    optional(obj,'SpecularPower',72)
    return obj


def start_cfd(modus=MODUS,fotoreal=HOHE_QUALITAET):
    if modus not in ('gesamt','geschwindigkeit','druck','stromlinien'):
        raise ValueError('Modus muss gesamt / geschwindigkeit / druck / stromlinien sein')
    folder=suche_daten()
    files={
      'wasser':'Kanal_Euler_CG_Zeitserie.pvd',
      'schnitt':'Farbschnitt_Euler_CG_Zeitserie.pvd',
      'beton':'Kanal_Beton_und_Rahmen.vtp',
      'stufe':'Stufenkörper.vtp',
      'glas':'Kanalwaende.vtp',
      'rahmen':'Kanal_Glaskanten.vtp',
      'linien':'Stromlinien_Rohre_Euler_CG_Zeitserie.pvd',
      'wirbel':'Wirbel_Rohre_Euler_CG_Zeitserie.pvd',
      'partikel':'Partikel_Euler_CG_60s.pvd',
      'boden':'Studio_Boden.vtp',
      'stahl':'Studio_Stahl.vtp',
      'armaturen':'Studio_Armaturen.vtp',
      'details':'Studio_Details.vtp',
    }
    for name in files.values():
        if not (folder/name).is_file(): raise FileNotFoundError(str(folder/name))
    data={k:OpenDataFile(str(folder/f)) for k,f in files.items()}
    scene=GetAnimationScene()
    scene.UpdateAnimationUsingDataTimeSteps()
    optional(scene,'PlayMode','Sequence')
    optional(scene,'NumberOfFrames',601)
    optional(scene,'StartTime',0.0)
    optional(scene,'EndTime',5.0)
    scene.AnimationTime=float(ANZEIGE_ZEIT)
    view=GetActiveViewOrCreate('RenderView')
    view.ViewSize=[1600,950]
    optional(view,'UseColorPaletteForBackground',0)
    optional(view,'UseGradientBackground',1)
    optional(view,'Background',[0.78,.85,.91])
    optional(view,'Background2',[.12,.20,.29])
    optional(view,'OrientationAxesVisibility',1)
    optional(view,'UseFXAA',1)
    optional(view,'UseSSAO',1)
    optional(view,'UseShadows',1)

    # Materialien: Beton matt, Edelstahl hochglaenzend, Glas dezent durchsichtig.
    material(data['boden'],view,'Studio',(.12,.16,.20),1,.12,.9)
    material(data['stahl'],view,'Gebuersteter Stahl',(.39,.44,.48),1,.72,.24)
    material(data['armaturen'],view,'Stahlschrauben',(.7,.74,.77),1,.9,.16)
    material(data['details'],view,'Eckprofile',(.31,.35,.39),1,.72,.25)
    material(data['beton'],view,'Beton',(.44,.47,.50),1,0,.86)
    material(data['stufe'],view,'Stufe',(.48,.50,.53),1,0,.8)
    material(data['rahmen'],view,'Glaskante',(.18,.28,.32),.95,.58,.19)
    material(data['glas'],view,'Acryl',(.58,.80,.86),.11,0,.08)
    # Fluessigkeitsvolumen darf den Farbschnitt nicht verdecken.
    material(data['wasser'],view,'Wasser',(.13,.48,.62),.055,0,.08)

    # Im Kanal sind die berechneten Werte auf einer Mittel-Schnittebene sichtbar.
    sec=Show(data['schnitt'],view)
    sec.Representation='Surface'
    feld='Druck' if modus=='druck' else 'Geschwindigkeitsbetrag'
    ColorBy(sec,('POINTS',feld))
    lut=GetColorTransferFunction(feld)
    try: lut.ApplyPreset('Cool to Warm (Extended)',True)
    except Exception: pass
    if feld=='Druck':lut.RescaleTransferFunction(-.15,.70)
    else:lut.RescaleTransferFunction(0.,1.4)
    optional(lut,'AutomaticRescaleRangeMode','Never')
    sec.Opacity=.88 if modus in ('druck','geschwindigkeit') else .49
    sec.SetScalarBarVisibility(view,True)

    # Von echten Python-Geschwindigkeitsfeldern berechnete momentane Stromlinien.
    w=material(data['wirbel'],view,'Rueckstroemung',(1,.41,.13),.98,.12,.24)
    s=material(data['linien'],view,'Stromlinien',(.65,.96,1.),.82,.08,.3)
    if modus=='druck': Hide(data['wirbel'],view);Hide(data['linien'],view)
    if modus=='geschwindigkeit': Hide(data['wirbel'],view)
    if modus=='stromlinien':sec.Opacity=.15
    # Die Display-Partikel sind entlang interpolierter 2D-Strömungsdaten bewegt.
    p=Show(data['partikel'],view)
    try:
        p.Representation='Point Gaussian'
        p.ColorArrayName = ['POINTS', '']; ColorBy(p, None)
        p.DiffuseColor=[1.0,.82,.43]
        optional(p,'GaussianRadius',.024)
        p.Opacity=.95
    except Exception:
        p.Representation='Points';p.ColorArrayName = ['POINTS', '']; ColorBy(p, None)
        p.DiffuseColor=[1,.82,.43]
        optional(p,'PointSize',3)
    if modus=='druck':Hide(data['partikel'],view)

    # Studiolicht; Sonderfunktionen sind optional fuer ParaView 5.12.1.
    try:
        from paraview.simple import AddLight
        for pos,intensity,col in [([1.5,8.0,9.0],1.4,[1,0.97,.92]),
                                  ([11,5.5,-4.0],.7,[.66,.82,1.0]),
                                  ([-3,4,3],.7,[1.,.87,.72])]:
            l=AddLight(view)
            optional(l,'LightType','Scene Light')
            optional(l,'Position',pos)
            optional(l,'FocalPoint',[5,0.6,.75])
            optional(l,'Intensity',intensity)
            optional(l,'DiffuseColor',col)
    except Exception as exc:print('Hinweis: Zusatzlicht nicht verfuegbar:',str(exc)[:120])
    if fotoreal:
        if optional(view,'BackEnd','OSPRay pathtracer'):
            optional(view,'EnableRayTracing',1)
            optional(view,'SamplesPerPixel',4)
            print('OSPRay Path Tracing aktiv (langsam).')
        else:print('OSPRay nicht verfuegbar, normale PBR-Darstellung aktiv.')

    view.CameraParallelProjection=0
    view.CameraFocalPoint=[5.0,.24,.78]
    view.CameraPosition=[14.5,7.6,17.6]
    view.CameraViewUp=[0,1,0]
    optional(view,'CenterOfRotation',[5,0.6,.75])
    Render(view)
    SetActiveSource(data['schnitt'])
    print('EULER+CG KANAL GELADEN:',folder)
    print('Darstellung:',modus,' | Raytracing:',fotoreal)
    print('Fuer Druck: CFD_MODUS("druck") | Geschwindigkeit: CFD_MODUS("geschwindigkeit") | Stromlinien: CFD_MODUS("stromlinien")')
    print('60 Sekunden VIDEO: CFD_VIDEO() oder File > Save Animation, 10 fps und 600 Frames.')
    print('Wissenschaftlicher Hinweis: 2D Euler+CG, 11 gespeicherte CFD-Zeiten t=0..5, KEIN 3D-CFD und KEINE freie Wasseroberflaeche.')
    return {'view':view,'sources':data,'scene':scene,'schnitt':sec,
            'displays':{'schnitt':sec,'wirbel':w,'linien':s,'partikel':p}, 'folder':folder}


def CFD_MODUS(modus):
    """Druck, Geschwindigkeit und Stromlinien ohne Neuladen wechseln."""
    if modus not in ('gesamt','geschwindigkeit','druck','stromlinien'):
        raise ValueError('Modus: gesamt, geschwindigkeit, druck, stromlinien')
    state=CFD_ERGEBNIS
    view=state['view']
    rep=state['displays']
    feld='Druck' if modus=='druck' else 'Geschwindigkeitsbetrag'
    ColorBy(rep['schnitt'],('POINTS',feld))
    lut=GetColorTransferFunction(feld)
    try: lut.ApplyPreset('Cool to Warm (Extended)',True)
    except Exception: pass
    lut.RescaleTransferFunction(-.15,.70) if feld=='Druck' else lut.RescaleTransferFunction(0.,1.4)
    optional(lut,'AutomaticRescaleRangeMode','Never')
    rep['schnitt'].SetScalarBarVisibility(view, True)
    rep['schnitt'].Opacity=.15 if modus=='stromlinien' else (.49 if modus=='gesamt' else .88)
    rep['linien'].Visibility=1 if modus in ('gesamt','stromlinien') else 0
    rep['wirbel'].Visibility=1 if modus in ('gesamt','stromlinien') else 0
    rep['partikel'].Visibility=1 if modus in ('gesamt','geschwindigkeit','stromlinien') else 0
    Render(view)
    print('V9 Anzeige:',modus)


def CFD_VIDEO(datei=None):
    """600 Ausgabebilder mit 10 Bildern/s = 60 Sekunden Videodauer.

    Nur 11 Original-CFD-Schnappschuesse von t=0 bis 5 sind vorhanden;
    die Partikelpositionen sind daraus interpolierte Visualisierung.
    """
    from paraview.simple import SaveAnimation
    folder=CFD_ERGEBNIS['folder']
    pfad=Path(datei) if datei else folder/'Euler_CG_Kanal_60s.avi'
    szene=CFD_ERGEBNIS['scene']
    szene.PlayMode='Sequence'
    szene.NumberOfFrames=601
    SaveAnimation(str(pfad), CFD_ERGEBNIS['view'], FrameRate=10,
                  FrameWindow=[0,599], ImageResolution=[1280,720])
    print('Video gespeichert:',str(pfad))
    return pfad


# Nach dem Oeffnen steht CFD_MODUS('druck') etc. in der Python Shell bereit.
# Wiederholtes Run Script ist moeglich, am besten neue ParaView-Sitzung verwenden.
CFD_ERGEBNIS=start_cfd()
