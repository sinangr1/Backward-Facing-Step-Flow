#!/usr/bin/env python3
"""Nachruestung: lokale Rueckstroemungs-Visualisierung und Live-Wiederanlagerungslaenge.
Im Hauptverzeichnis des Backward-Facing-Step-Flow-Repositories ausfuehren.
Erzeugt vor Aenderungen .bak_wirbellaenge-Dateien.
"""
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent

HELPER = '''"""Stromlinien / Rueckstroemungszone aus den numerisch berechneten Feldern.
Die farbige Zone ist kein kuenstlich gezeichneter Wirbel, sondern u_x < -0,005 U_ref.
"""
import numpy as np
from matplotlib.colors import ListedColormap, Normalize
from diagramme_gemeinsam import channel, SPEED_LIMIT


def _saatpunkte(sim, f):
    g, p = sim.g, sim.par
    punkte = []
    inlet_y = np.linspace(p.h + 0.5*g.dy, p.ylength - 0.5*g.dy, 17)
    punkte.extend((g.x[1], y) for y in inlet_y)

    # Keimzellen direkt hinter der Stufe, insbesondere fuer kleine Stufen.
    i0 = int(np.searchsorted(g.x, p.x_step))
    jmax = max(0, int(np.floor(p.h / g.dy)) - 1)
    for i in (i0, i0+2, i0+5, i0+10):
        if i >= g.nx:
            continue
        for j in np.unique(np.linspace(0, jmax, min(4, jmax+1), dtype=int)):
            punkte.append((g.x[i], g.y[j]))

    # Nur tatsaechlich berechnete, negativ gerichtete Geschwindigkeiten.
    # Auf den Raum hinter der Stufe beschraenkt; keine kuenstlichen Stromlinien.
    X = g.x[None, :]
    Y = g.y[:, None]
    maske = (g.fluid & (X > p.x_step) &
             (X < p.x_step + max(3.0*p.h, 1.5)) &
             (Y < min(1.25*p.h, p.ylength)) &
             (f['uc'] < -0.005*p.U_ref))
    ji = np.argwhere(maske)
    if ji.size:
        for idx in np.linspace(0, len(ji)-1, min(18, len(ji)), dtype=int):
            j, i = ji[idx]
            punkte.append((g.x[i], g.y[j]))

    for y in np.linspace(.25, 1.45, 7):
        punkte.append((p.x_step + 1.5, y))

    # Startpunkte in Festkoerperzellen und Doppelungen entfernen.
    ergebnis, gesehen = [], set()
    for x, y in punkte:
        i = int(np.argmin(np.abs(g.x - x)))
        j = int(np.argmin(np.abs(g.y - y)))
        if 0 <= i < g.nx and 0 <= j < g.ny and g.fluid[j, i] and (i, j) not in gesehen:
            ergebnis.append((g.x[i], g.y[j]))
            gesehen.add((i, j))
    return np.asarray(ergebnis, dtype=float).reshape(-1, 2)


def draw_streamlines(ax, sim, f, *, colored=False, show_seeds=False):
    g, p = sim.g, sim.par
    ax.pcolormesh(g.xe, g.ye,
                  np.ma.masked_where(~g.fluid, np.ones(g.fluid.shape)),
                  cmap=ListedColormap(['#ecf7ff']), vmin=0, vmax=2,
                  shading='flat', zorder=1)
    rueck = g.fluid & (f['uc'] < -0.005*p.U_ref)
    if np.any(rueck):
        ax.pcolormesh(g.xe, g.ye,
                      np.ma.masked_where(~rueck, np.ones(g.fluid.shape)),
                      cmap=ListedColormap(['#ffd6a0']), shading='flat',
                      vmin=0, vmax=2, zorder=1.5)
    u = np.ma.masked_where(~g.fluid, f['uc'])
    v = np.ma.masked_where(~g.fluid, f['vc'])
    seeds = _saatpunkte(sim, f)
    kwargs = dict(density=1.8, start_points=seeds, linewidth=0.85,
                  arrowsize=0.85, minlength=0.05, maxlength=14.0)
    if colored:
        kwargs.update(color=np.ma.masked_where(~g.fluid, np.hypot(f['uc'],f['vc'])/p.U_ref),
                      cmap='turbo', norm=Normalize(*SPEED_LIMIT))
    else:
        kwargs['color'] = '#135e9a'
    if len(seeds):
        ax.streamplot(g.x, g.y, u, v, **kwargs)
    if show_seeds and len(seeds):
        ax.scatter(seeds[:,0], seeds[:,1], c='#e8591f', s=9, zorder=14)

    xr = f.get('reattachment_x')
    if xr is not None and np.isfinite(xr) and xr > p.x_step:
        laenge = (xr - p.x_step)/p.L_ref
        ax.axvline(xr, color='#b54708', linewidth=1.2, linestyle='--', alpha=.8)
        aufschrift = f'L_R/L_ref = {laenge:.2f}'
    else:
        aufschrift = 'L_R: nicht nachgewiesen'
    ax.text(.985, .965, aufschrift, transform=ax.transAxes, ha='right', va='top',
            fontsize=8.5, color='#92400e',
            bbox=dict(facecolor='white', alpha=.88, edgecolor='none', pad=2))
    channel(ax, sim, '3 · Stromlinien')
    return None
'''


def file_text(name):
    path = ROOT / name
    if not path.is_file():
        raise FileNotFoundError(f'Datei fehlt: {path}')
    return path.read_text(encoding='utf-8')


def replace_once(s, old, new, name):
    if old not in s:
        if new in s:
            return s
        raise ValueError(f'Erwarteter Codeabschnitt nicht gefunden: {name}')
    if s.count(old) != 1:
        raise ValueError(f'Abschnitt nicht eindeutig: {name} ({s.count(old)} Treffer)')
    return s.replace(old, new, 1)


def build():
    results = {}

    # Physikalisch auswertbare Rezirkulationslaenge (Stufenkante bis Wiederanlagerung).
    name = 's07_auswertung.py'
    s = file_text(name)
    s = replace_once(s,
        'bottom_tau=bottom_tau,reattachment_x=xr)',
        'bottom_tau=bottom_tau,reattachment_x=xr,\n'
        '                reattachment_length=(float(xr-par.x_step) if xr is not None else None))',
        name)
    results[name] = s

    name = 's17_messwerte.py'
    s = file_text(name)
    s = replace_once(s,
        "'rueckstroemungsflaeche':float(rueck.sum()*g.dx*g.dy),",
        "'rueckstroemungsflaeche':float(rueck.sum()*g.dx*g.dy),\n"
        "        'rueckstroemungslaenge':(float(feld['reattachment_length']/sim.par.L_ref)\n"
        "                                 if feld['reattachment_length'] is not None else None),",
        name)
    results[name] = s

    # Gleiche wissenschaftliche Stromlinienlogik im Standardmodus und in den Lehrmodi.
    name = 'diagramm_03_stromlinien.py'
    s = file_text(name)
    if 'from s24_wirbelhilfen import draw_streamlines' not in s:
        s = replace_once(s, 'from diagramme_gemeinsam import channel',
                         'from diagramme_gemeinsam import channel\nfrom s24_wirbelhilfen import draw_streamlines', name)
    pat = re.compile(r'^def draw\(ax,sim,f\):.*?(?=^if __name__ == .__main__.\:)', re.S | re.M)
    if not pat.search(s):
        raise ValueError(f'Funktion draw nicht gefunden: {name}')
    s = pat.sub('def draw(ax,sim,f):\n    return draw_streamlines(ax, sim, f)\n\n', s, count=1)
    results[name] = s

    name = 's19_dozenten_visualisierung.py'
    s = file_text(name)
    if 'from s24_wirbelhilfen import draw_streamlines' not in s:
        s = replace_once(s, 'from s07_auswertung import fields',
                         'from s07_auswertung import fields\nfrom s24_wirbelhilfen import draw_streamlines', name)
    pat = re.compile(r'^def _strom\(ax, sim, f, \*, colored=False, show_seeds=False\):.*?(?=^def draw\()', re.S | re.M)
    if not pat.search(s):
        raise ValueError(f'Funktion _strom nicht gefunden: {name}')
    s = pat.sub('def _strom(ax, sim, f, *, colored=False, show_seeds=False):\n'
                '    return draw_streamlines(ax, sim, f, colored=colored, show_seeds=show_seeds)\n\n', s, count=1)
    results[name] = s

    name = 'webseite/steuerung.js'
    s = file_text(name)
    s = replace_once(s,
        "  ['Mittlerer Druck', 'mittlerer_druck'],",
        "  ['Mittlerer Druck', 'mittlerer_druck'],\n"
        "  ['Rückströmungslänge L_R / L_ref', 'rueckstroemungslaenge'],",
        name)
    # Avoid completely overlapping labels on a live chart with 220 points.
    s = replace_once(s,
        'const xTicks = tickValues && tickValues.length ? tickValues : [...new Set(all.map(a => a[0]))];',
        'const xTicks = tickValues && tickValues.length ? tickValues : '
        '(maxx > minx ? Array.from({length: 5}, (_, i) => minx + (maxx-minx)*i/4) : [minx]);',
        name)
    s = replace_once(s,
        't = ${fmt(xv, 0)}</text>`;',
        't = ${fmt(xv, 2)}</text>`;',
        name)
    s = replace_once(s,
        'function statHtmlForHeight(h, d) {',
        "function rueckstromLiveChart(status) {\n"
        "  const series = liveHeights.map(h => ({\n"
        "    label: `h = ${fmt(h, 1)}`, color: liveColors[hKey(h)],\n"
        "    points: (status.historien[hKey(h)] || [])\n"
        "      .filter(v => typeof v.rueckstroemungslaenge === 'number' && Number.isFinite(v.rueckstroemungslaenge))\n"
        "      .map(v => [v.t, v.rueckstroemungslaenge])\n"
        "  }));\n"
        "  svgSeriesChart('rueckstrom-kurve', series, 'Simulationszeit t');\n"
        "}\n"
        'function statHtmlForHeight(h, d) {',
        name)
    s = replace_once(s,
        '  liveCurves(status);',
        '  liveCurves(status);\n  rueckstromLiveChart(status);',
        name)
    s = replace_once(s,
        "  ['rueckstroemungsflaeche', 'Rückströmungsfläche (uₓ < 0)'],",
        "  ['rueckstroemungsflaeche', 'Rückströmungsfläche (uₓ < 0)'],\n"
        "  ['rueckstroemungslaenge', 'Rückströmungslänge L_R / L_ref'],",
        name)
    results[name] = s

    name = 'webseite/einzelseite.html'
    s = file_text(name)
    # Beide Auswahllisten enthalten dieselbe Optionsfolge.
    opt_alt = '<option value="rueckstroemungsflaeche">Rückströmungsfläche (uₓ &lt; 0)</option><option value="deutliche_rueckstroemungsflaeche">'
    opt_neu = ('<option value="rueckstroemungsflaeche">Rückströmungsfläche (uₓ &lt; 0)</option>'
               '<option value="rueckstroemungslaenge">Rückströmungslänge L_R / L_ref</option>'
               '<option value="deutliche_rueckstroemungsflaeche">')
    if s.count(opt_alt) != 2:
        raise ValueError('Die beiden Messgrößen-Auswahllisten wurden nicht erkannt.')
    s = s.replace(opt_alt, opt_neu, 2)
    s = replace_once(s,
        '<section class="panel" id="hoehen">',
        '<section class="panel" id="rueckstrom-live">'
        '<div class="sectionhead"><div><span class="eyebrow">LIVE · STRÖMUNGSABLÖSUNG</span>'
        '<h2>Rückströmungslänge hinter der Stufe</h2>'
        '<p>L_R = x_R − x_Stufe. x_R wird aus dem Vorzeichenwechsel der '
        'Wandschubspannung an der unteren Wand bestimmt. '
        'Fehlt ein Wiederanlagerungspunkt, bleibt der Messwert offen – kein künstlicher Wirbel.</p>'
        '</div></div><div class="chart"><svg id="rueckstrom-kurve" viewBox="0 0 900 270" '
        'role="img" aria-label="Rückströmungslänge für drei Stufenhöhen als Funktion der Zeit"></svg>'
        '</div></section>\n<section class="panel" id="hoehen">',
        name)
    results[name] = s
    return results


def main():
    if not (ROOT / 's07_auswertung.py').exists():
        print('Fehler: Diese Datei im Stammverzeichnis des GitHub-Projekts ablegen.', file=sys.stderr)
        return 2
    if (ROOT / 's24_wirbelhilfen.py').exists():
        print('Abbruch: s24_wirbelhilfen.py ist bereits vorhanden; nichts überschrieben.', file=sys.stderr)
        return 2
    try:
        results = build()   # VOR jeder Aenderung alle Dateien pruefen.
        compile(HELPER, 's24_wirbelhilfen.py', 'exec')
        for filename in ('s07_auswertung.py', 's17_messwerte.py',
                         'diagramm_03_stromlinien.py', 's19_dozenten_visualisierung.py'):
            compile(results[filename], filename, 'exec')
        for filename in results:
            bak = (ROOT / filename).with_name((ROOT / filename).name + '.bak_wirbellaenge')
            if bak.exists():
                raise FileExistsError(f'Backup-Datei existiert bereits: {bak}')
        for filename, content in results.items():
            file = ROOT / filename
            shutil.copy2(file, file.with_name(file.name + '.bak_wirbellaenge'))
            file.write_text(content, encoding='utf-8')
            print(f'OK: {filename}')
        (ROOT / 's24_wirbelhilfen.py').write_text(HELPER, encoding='utf-8')
        print('OK: s24_wirbelhilfen.py')
        print('\nFertig. Lokalen Webserver neu starten: python s18_web_einfach.py')
        print('Hinweis: L_R beschreibt die Wiederanlagerungslaenge, nicht den Wirbeldurchmesser.')
        return 0
    except Exception as exc:
        print(f'Abbruch (keine Dateiaenderung, falls Pruefung fehlgeschlagen): {exc}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
