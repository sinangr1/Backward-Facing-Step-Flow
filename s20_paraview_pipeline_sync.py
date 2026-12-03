"""ParaView-Export DIREKT aus demselben Euler+CG-Lauf wie die Web-Zeit/Höhen-Tabelle.

Es wird bewusst s17_messwerte.hoehen_zeitstudie() benutzt. Deren Zeitschritte,
Zeitgrenzen und Druckreferenz werden NICHT geändert. Ein Beobachter exportiert
nur den bereits numerisch berechneten Zustand nach jedem Block von fünf
Euler-Zeitschritten. Der Beobachter ruft keinen Solver auf.

Im Gegensatz zum alten V14-Export werden daher t=5/10/20 mit derselben
Zeitschrittsteuerung wie in der Web-Tabelle berechnet.

Das Vorlesungsbeispiel op_low/*.vtk ist ein fremdes 3D-Dataset und wird nicht als
Quelle der Strömungswerte dieses 2D-Modells verwendet. Kompatible VTK-Feldnamen
('veloc', 'pressure') und eine Legacy-VTK-Ausgabe zu t=5/10/20 sind vorhanden.
Eine Temperatur wird nicht erfunden.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import numpy as np
from s17_messwerte import hoehen_zeitstudie, messwerte, ZEITPUNKTE, HOEHEN
from s13_paraview_export import (
    _vtk_import, _fluid_grid, _add_cell_data, _prepare_interpolation,
    _write_vtu, _write_streamlines, _write_step_surface, _write_pvd,
)
from s14_paraview_praesentation import _make_surface_and_lines, _write_vtp, _vortex_tubes
from s19_paraview_3_hoehen import _cut, _probe

BREITE = 1.5   # Nur grafische Extrusion in z; KEIN 3D-CFD.
NZ = 3
PROBE = (3.0, 0.5, 0.75)


def _csv(path, rows):
    if not rows:
        raise ValueError('Leere Ergebnistabelle')
    with path.open('w', newline='', encoding='utf-8-sig') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), delimiter=';')
        writer.writeheader()
        writer.writerows(rows)


def _write_legacy_vtk(data, path):
    """Legacy UNSTRUCTURED_GRID, wie das vom Dozenten gelieferte op_low-Dataset."""
    vtk, _ = _vtk_import()
    writer = vtk.vtkUnstructuredGridWriter()
    writer.SetFileName(str(path))
    writer.SetFileTypeToBinary()
    writer.SetInputData(data)
    if writer.Write() != 1:
        raise OSError(f'Legacy-VTK konnte nicht gespeichert werden: {path}')


def _write_information(folder, par, snapshots, snapshots_interval):
    metadata = {
        'projekt': 'Rueckwaertsgerichtete Stufe, Euler + CG',
        'quelle_des_numerischen_laufs': 's17_messwerte.hoehen_zeitstudie',
        'zeitgitter_der_web_tabelle': list(ZEITPUNKTE),
        'exportierte_zeitpunkte': [r['t'] for r in snapshots],
        'snapshot_interval_gewuenscht': snapshots_interval,
        'hohe': par.h,
        'parameter': par.to_dict(),
        'euler': True,
        'cg': True,
        'auslassdruck_referenz': 0,
        'grafische_breite_z': BREITE,
        'z_schichten': NZ,
        'w_geschwindigkeit_z': 0,
        'physik': '2D inkompressibel, 3D lediglich Extrusion',
        'vorlesungsbeispiel': 'op_low verwendet Cell Data: veloc/pressure/temperature. Hier kein temperature-Feld.',
    }
    (folder / 'Modellinfo_PIPELINE.json').write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8')


def export_pipeline_synchron(ausgabe='paraview_pipeline_sync', *, intervall=1.0, progress=None):
    """Erzeugt echte 2D-Feldzustände und eindeutige Vergleichstabellen für drei Höhen.

    `intervall` bestimmt nur, wie oft aus einem bereits vorhandenen Solverzustand
    ein Bild gespeichert wird. Er verändert NICHT den Integrationszeitschritt.
    An t=5,10,20 werden die Schnappschüsse in jedem Fall exakt gespeichert.
    """
    if not np.isfinite(intervall) or not 0.1 <= float(intervall) <= 20:
        raise ValueError('Das Ausgabeintervall muss zwischen 0,1 und 20 liegen.')
    base = Path(ausgabe).expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    vtk, _ = _vtk_import()
    next_time = {}
    previous_times = {}
    collections = {}
    all_samples = []
    all_point_samples = []
    all_legacy = []
    prior_h = set()
    start = perf_counter()
    interval = float(intervall)

    def beobachten(sim, h, phase):
        """Nur Export, keine Veränderung von sim.u, sim.v, sim.p oder sim.t."""
        h = float(h)
        if h not in prior_h:
            prior_h.add(h)
            folder = base / f'hoehe_{h:.1f}'.replace('.', '_')
            folder.mkdir(parents=True, exist_ok=True)
            wall, edges = _make_surface_and_lines(
                sim.par.xlength, sim.par.ylength, sim.par.x_step, h, BREITE
            )
            _write_vtp(wall, folder/'Kanalwaende.vtp')
            _write_vtp(edges, folder/'Kanalkanten.vtp')
            _write_step_surface(sim.par, BREITE, folder/'Stufenkoerper.vtp')
            collections[h] = {
                'folder': folder,
                'mesh': _fluid_grid(sim, BREITE, NZ),
                'volumen': [], 'schnitt': [], 'strom': [], 'rueck': [],
                'eintraege': [],
            }
            next_time[h] = interval
            previous_times[h] = -1.0

        check = phase in ('start', 'messpunkt')
        interval_due = sim.t + 1e-9 >= next_time[h]
        if not check and not interval_due:
            return
        if abs(sim.t-previous_times[h]) < 1e-9:
            return
        if interval_due:
            while next_time[h] <= sim.t + 1e-9:
                next_time[h] += interval
        previous_times[h] = float(sim.t)
        rec = collections[h]
        folder = rec['folder']
        k = len(rec['eintraege'])
        tag = f'{k:03d}'

        raw = vtk.vtkUnstructuredGrid()
        raw.ShallowCopy(rec['mesh'])
        _add_cell_data(raw, sim, NZ)
        pointgrid = _prepare_interpolation(raw)

        volume = f'Volumen_{tag}.vtu'
        _write_vtu(pointgrid, folder/volume)
        rec['volumen'].append((float(sim.t), volume))
        cut = f'Mittelschnitt_{tag}.vtp'
        _write_vtp(_cut(pointgrid, BREITE/2), folder/cut)
        rec['schnitt'].append((float(sim.t), cut))
        line = f'Stromlinien_{tag}.vtp'
        _write_streamlines(pointgrid, sim.par, BREITE, folder/line)
        rec['strom'].append((float(sim.t), line))
        backwards = f'Rueckstroemung_{tag}.vtp'
        _write_vtp(_vortex_tubes(pointgrid, sim.par.x_step, sim.par.h, BREITE, 0.018), folder/backwards)
        rec['rueck'].append((float(sim.t), backwards))

        metrics = messwerte(sim)
        metrics['cfD_aufnahme_exakt'] = bool(phase == 'messpunkt' or phase == 'start' or np.any(np.isclose(sim.t, ZEITPUNKTE, atol=1e-9)))
        metrics['exportdatei'] = volume
        all_samples.append(metrics)
        record = {'t': float(sim.t), 'datei': volume, 'cg_gesamt': metrics['druckiterationen_gesamt'], 'druckresiduum': metrics['druckresiduum']}
        rec['eintraege'].append(record)
        # Messsonde aus dem interpolierten Punktdatenfeld: NICHT der Kanalmittelwert.
        all_point_samples.append({'h': h, 't': float(sim.t), **_probe(pointgrid, PROBE)})

        if np.any(np.isclose(sim.t, ZEITPUNKTE, atol=1e-9)):
            # Lesbares Legacy-VTK wie im Dozentenbeispiel; die Größen stammen
            # aus unserem Solver (kein Kopieren fremder Simulationswerte).
            # Punkt im Namen vermeiden, außer dem .vtk-Suffix.
            legacy = f'Euler_CG_h_{int(round(h*10)):02d}_t_{int(round(sim.t)):02d}.vtk'
            _write_legacy_vtk(raw, folder/legacy)
            all_legacy.append({'h':h,'t':float(sim.t),'datei':str(Path(folder.name)/legacy)})
        if progress:
            progress(h, sim.t, k+1, phase)

    # Die eigentliche Berechnung und die Messwerte sind GENAU DIESELBEN wie in der Web-Matrix.
    matrix = hoehen_zeitstudie(beobachter=beobachten)
    assert len(matrix) == len(HOEHEN) * len(ZEITPUNKTE)

    for h, rec in collections.items():
        folder = rec['folder']
        for typename, pvd in (
            ('volumen', 'Volumen_Euler_CG.pvd'),
            ('schnitt', 'Mittelschnitt_Euler_CG.pvd'),
            ('strom', 'Stromlinien_Euler_CG.pvd'),
            ('rueck', 'Rueckstroemung_Euler_CG.pvd'),
        ):
            _write_pvd(rec[typename], folder/pvd)
        # Überprüfe: Alle drei echten Vergleichszeiten liegen genau vor.
        timestamps = [x['t'] for x in rec['eintraege']]
        for t in ZEITPUNKTE:
            if not any(abs(tt-t) < 1e-9 for tt in timestamps):
                raise AssertionError(f'Bei h={h} fehlt der exakte Zeitpunkt t={t}.')
        _write_information(folder, sim_params_for_h(h), rec['eintraege'], interval)

    _csv(base/'Vergleich_9_Messpunkte_WIE_WEB.csv', matrix)
    _csv(base/'Alle_CFD_Aufnahmen.csv', all_samples)
    _csv(base/'Vergleich_Punktwerte_x3_y0_5_z0_75.csv', all_point_samples)
    _csv(base/'Dozentenformat_LegacyVTK_Dateien.csv', all_legacy)
    (base/'DATEN_INFO.md').write_text(
        '# Synchronisierte CFD-Ergebnisse für ParaView\n\n'
        'Alle drei unabhängigen Höhenläufe stammen aus exakt demselben '
        '`s17_messwerte.hoehen_zeitstudie()`-Berechnungsweg wie die Web-Tabelle. '
        'Die drei Vergleichszeitpunkte t=5/10/20 werden daher numerisch gleich '
        'berechnet; der Zwischenschnappschuss speichert nur vorhandene Solverzustände, '
        'ohne neue Zielzeitpunkte im Integrator einzuführen.\n\n'
        'Cell Data enthält `Druck` = `pressure`, `Geschwindigkeit` = `veloc`, '
        '`Geschwindigkeitsbetrag` = `speed`, `Wirbelstaerke` und `Rueckstroemung_Xnegativ`.\n\n'
        'Das Dozentenbeispiel `op_low` ist eine 3D-Berechnung mit anderen '
        'Variablen; `temperature` wird hier nicht ausgegeben, da unser Solver '
        'keine Temperaturgleichung löst.\n\n'
        'Der Mittelwert der Geschwindigkeit wird aus den Geschwindigkeitsbeträgen '
        'der FLUIDZELLEN auf dem ORIGINALEN 2D-Netz berechnet. '
        'Die ParaView-Extration ist nur eine Wiederholung entlang z mit w=0. '
        'Nicht die interpolierten Point-Data-Werte, sondern die Cell-Data-Felder '
        'sind für einen mathematisch genauen Vergleich der Mittelwerte zu verwenden.\n\n'
        '400 Bilder im ParaView-Player sind eine Darstellung. Die CFD-Zwischenwerte '
        'sind in dieser Ausgabe echte Solverzustände; zwischen ihnen kann das '
        'Renderprogramm interpolieren (keine zusätzlichen CFD-Rechnungen).\n\n'
        'Die Rechenzeit hängt von der Hardware sowie dem Exportaufwand ab '
        'und ist NICHT exakt mit einer separat gestarteten Web-Berechnung identisch.\n',
        encoding='utf-8'
    )
    return {'ordner':str(base), 'exportierte_feldzustände':len(all_samples),
            'matrix_werte':len(matrix), 'legacy_vtk_dateien':len(all_legacy),
            'dauer_s':perf_counter()-start}


def sim_params_for_h(h):
    from s17_messwerte import simulation
    return simulation(h, endzeit=ZEITPUNKTE[-1]).par


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='ParaView-Export exakt entlang des 3×3-Web-Rechenwegs')
    ap.add_argument('--ausgabe', default='paraview_pipeline_sync')
    ap.add_argument('--intervall', type=float, default=1.0,
                    help='Abstand zwischen gespeicherten echten CFD-Zuständen (ohne Solver-Neustart)')
    args = ap.parse_args()
    print(export_pipeline_synchron(args.ausgabe, intervall=args.intervall,
          progress=lambda h,t,k,phase: print(f'h={h:.1f}  t={t:.5f}  Datei={k:03d}  {phase}', flush=True)))
