# -*- coding: utf-8 -*-
"""Strömung über die Stufe – Euler, CG und Impulsterme auf allen sechs Seiten.
Start: python 00_pipeline.py
Die Anpassungen für die Webansicht gelten nur für den laufenden Prozess.
"""
import argparse
import csv
import sys
import json
from pathlib import Path
import tempfile
import threading
import http.client
import webbrowser
import shutil
import errno

FILES = ('s04_impuls.py', 's06_simulation.py', 's17_messwerte.py',
         's25_druckpunkt.py', 'webseite/steuerung.js')
MARK = 'BFS_IMPULS_TERME_V1'


# Der Operator auf dem versetzten Gitter liefert weiterhin zwei Werte.
# Die Impulsterme stammen aus dem Euler-Schritt vor der Druckkorrektur.
CAPTURE = '''    # BFS_IMPULS_TERME_V1: nur die inneren MAC-Flächen mit Impulsgleichung.
    if diagnostic_terms is not None:
        diagnostic_terms.update(
            c_u=adv_u, c_v=adv_v,
            d_u=par.nu * lap_u, d_v=par.nu * lap_v,
            r_u=du[:, 1:-1], r_v=dv[1:-1, :])
    return du, dv'''

HELPERS = '''
# Am Einlass und am Auslass gelten für u die Randbedingungen.
IMPULS_KEYS = ('c_u', 'c_v', 'd_u', 'd_v', 'r_u', 'r_v')


def _impuls_masks(g):
    return {'u': g.u_open[:, 1:-1], 'v': g.v_open[1:-1, :]}


def impuls_mittel(sim):
    """Pro Komponente der Mittelwert des Betrags auf offenen inneren Flächen."""
    terms = getattr(sim, 'impuls_last', None)
    masks = _impuls_masks(sim.g)
    result = {'impuls_t_start': getattr(sim, 'impuls_t_start', None)}
    for key in IMPULS_KEYS:
        mask = masks[key[-1]]
        data = terms[key][mask] if terms is not None else None
        result['mean_abs_' + key] = (float(np.mean(np.abs(data)))
                                      if data is not None and data.size else None)
    return result


def impuls_punkt(sim, j, i):
    """Vorzeichenbehaftete Punktwerte im Fluid, je Richtung gleiche Stützstellen.

    Nur die angrenzenden Flächen mit berechneter Impulsgleichung zählen.
    An Wänden wird einseitig ausgewertet, fehlende Werte bleiben None.
    """
    result = dict.fromkeys(IMPULS_KEYS)
    terms = getattr(sim, 'impuls_last', None)
    if terms is None or not sim.g.fluid[j, i]:
        return result
    masks = _impuls_masks(sim.g)
    for axis, candidates in (('u', ((j, i-1), (j, i))),
                             ('v', ((j-1, i), (j, i)))):
        mask = masks[axis]
        points = [(r, c) for r, c in candidates
                  if 0 <= r < mask.shape[0] and 0 <= c < mask.shape[1] and mask[r, c]]
        if not points:
            continue
        for prefix in ('c_', 'd_', 'r_'):
            key = prefix + axis
            result[key] = float(sum(terms[key][r, c] for r, c in points) / len(points))
    return result
'''

JS = r"""
// BFS_IMPULS_TERME_V1. C ist der Transportterm ohne vorangestelltes Minus.
const impulsDefs = [
  ['c_u', 'Konvektionsterm', 'Cᵤ', 'x'],
  ['c_v', 'Konvektionsterm', 'Cᵥ', 'y'],
  ['d_u', 'Diffusionsterm', 'Dᵤ', 'x'],
  ['d_v', 'Diffusionsterm', 'Dᵥ', 'y'],
  ['r_u', 'Rechte Seite', 'Rᵤ', 'x'],
  ['r_v', 'Rechte Seite', 'Rᵥ', 'y']
];
const impulsLocal = impulsDefs.map(([key, label, sym, axis]) =>
  [label + ' ' + sym + ' (' + axis + ')', key]);
const impulsMean = impulsDefs.map(([key, label, sym, axis]) =>
  [label + ' (' + axis + ') · Mittel |' + sym + '|', 'mean_abs_' + key]);
const impulsStudy = impulsLocal.map(([label,key]) => [label, 'probe_' + key]);
const impulsKeys = new Set([...impulsLocal,...impulsMean,...impulsStudy].map(row => row[1]));
function impulsFormat(n) {
  if (n == null || !Number.isFinite(n)) return '–';
  if (n !== 0 && (Math.abs(n) < 1e-5 || Math.abs(n) >= 1e5))
    return n.toExponential(3).replace('.', ',');
  return fmt(n, 7);
}
function impulsOptions(select, group, rows) {
  if (!select || !rows.length) return;
  const opt = document.createElement('optgroup');
  opt.label = group;
  for (const [title, key] of rows) opt.appendChild(new Option(title, key));
  select.appendChild(opt);
}
function impulsInfo(target, text) {
  const el = q(target);
  if (!el) return;
  const note = document.createElement('p');
  note.className = 'note';
  note.textContent = text;
  el.insertAdjacentElement('afterend', note);
}
"""
INIT = """impulsOptions(q('metric'), 'Impulsgleichungen · Feldmittel', impulsMean);
impulsOptions(q('height-metric'), 'Impulsgleichungen · Feldmittel', impulsMean);
impulsOptions(q('height-metric'), 'Impulsgleichungen · Studienpunkt', impulsStudy);
impulsInfo('stats', 'Impulsgleichungen vor der Druckkorrektur: Rᵤ = Dᵤ − Cᵤ und Rᵥ = Dᵥ − Cᵥ. Die Karten zeigen Mittelwerte der Beträge auf offenen inneren Gitterflächen. Die Terme stammen vom Beginn des letzten abgeschlossenen Euler-Schritts. Bei t = 0 liegt noch kein Schritt vor.');
impulsInfo('punkt-hinweis', 'C, D und R sind lokale Werte mit Vorzeichen aus dem letzten Euler-Schritt. Je Richtung zählen nur benachbarte offene Innenflächen. An einer Wand ist die Auswertung gegebenenfalls einseitig. Ein Strich bedeutet, dass kein Wert vorliegt.');
punktMetrikenSynchronisieren();"""

def build(src):
    out = dict(src)
    def change(name, old, new):
        if MARK in src[name]:
            return
        n = out[name].count(old)
        if n != 1 and name == FILES[4] and old.startswith(('Für den Druck','Druck der Parameterstudie','y=${fmt(stored.y','<b>${fmt','  const valueLabel')):
            return
        if n != 1:
            raise ValueError(f"{name}: Die folgende Stelle muss genau einmal vorkommen. Gefundene Treffer: {n}. Code: {old[:90]!r}")
        out[name] = out[name].replace(old, new, 1)

    op, sim, stats, probe, js = FILES
    change(op, 'def momentum_rhs(u, v, g, par):',
           'def momentum_rhs(u, v, g, par, *, diagnostic_terms=None):')
    change(op, '    return du, dv', CAPTURE)
    if MARK not in src[op]:
        out[op] = out[op].rstrip() + '\n\n' + HELPERS
    change(sim, '        self.F_last = None', '''        # BFS_IMPULS_TERME_V1
        self.impuls_last = None
        self.impuls_t_start = None
        self.F_last = None''')
    change(sim, '            rhs_now = momentum_rhs(self.u, self.v, self.g, self.par)',
           '''            step_terms = {}
            rhs_now = momentum_rhs(self.u, self.v, self.g, self.par,
                                   diagnostic_terms=step_terms)''')
    change(sim, '            self.t += dt', '''            self.impuls_last = step_terms
            self.impuls_t_start = float(self.t)
            self.t += dt''')
    change(stats, 'from s06_simulation import Simulation',
           '''from s06_simulation import Simulation
from s04_impuls import IMPULS_KEYS, impuls_mittel  # BFS_IMPULS_TERME_V1''')
    change(stats, "      'mittlerer_betrag_F':F_mittel,", """      **impuls_mittel(sim),
      'mittlerer_betrag_F':F_mittel,""")
    change(stats, "                werte['druck_am_punkt'] = messung['p_star']",
           """                werte['druck_am_punkt'] = messung['p_star']
                werte['probe_x'] = messung['x']
                werte['probe_y'] = messung['y']
                werte.update({'probe_' + key: messung[key] for key in IMPULS_KEYS})""")
    change(probe, 'from s05_druck import divergence',
           '''from s05_druck import divergence
from s04_impuls import IMPULS_KEYS, impuls_punkt  # BFS_IMPULS_TERME_V1''')
    change(probe, "    if result['status'] != 'ok':",
           """    result.update(impuls_punkt(sim, j, i))
    result['impuls_t_start'] = getattr(sim, 'impuls_t_start', None)
    if result['status'] != 'ok':""")
    change(probe, "        't': punkt['t'],", """        **{k: punkt[k] for k in IMPULS_KEYS},
        'impuls_t_start': punkt['impuls_t_start'],
        't': punkt['t'],""")
    change(js, 'const fmtMetric = (n, key) => ', JS + '''
const fmtMetric = (n, key) => impulsKeys.has(key) ? impulsFormat(n) : ''')
    change(js, "  ['Mittlerer Betrag |F|", "  ...impulsMean,\n  ['Mittlerer Betrag |F|")
    change(js, '  const valueLabel = value => {',
           '  const valueLabel = value => {\n    if (impulsKeys.has(metric)) return impulsFormat(value);')
    change(js, "    ['Wirbelstärke ω*', 'omega']", "    ['Wirbelstärke ω*', 'omega'],\n    ...impulsLocal")
    change(js, '<b>${fmt(d[key],7)}</b>', '<b>${fmtMetric(d[key],key)}</b>')
    change(js, '  const vorher = erlaubt.includes(select.value)',
           '  erlaubt.push(...impulsLocal.map(row => row[1]));\n  const vorher = erlaubt.includes(select.value)')
    change(js, '  select.value = vorher;', """  impulsOptions(select, 'Impulsgleichungen · Messpunkt', impulsLocal);
  select.value = vorher;""")
    change(js, "const probeSelected = key === 'druck_am_punkt';",
           "const probeSelected = key === 'druck_am_punkt' || key.startsWith('probe_');")
    change(js, 'Für den Druck am Punkt bitte zuerst die 9 Messpunkte berechnen.',
           'Für die Punktwerte bitte zuerst die 9 Messpunkte berechnen.')
    change(js, 'Druck der Parameterstudie am festen Punkt', 'Messwert am festen Studienpunkt')
    change(js, "y=${fmt(stored.y,2)} (p/(ρ U_ref²)).", "y=${fmt(stored.y,2)}.")
    change(js, '\npunktMetrikenSynchronisieren();', '\n' + INIT)
    # Die Tabelle erhält bei jedem Aufruf dieselben drei Abschnitte.
    # Frühere Fassungen des Skripts können zusätzliche Gruppen enthalten.
    import re
    gruppen = r"""for (const [title, cols] of [
       ['STRÖMUNG UND GEOMETRIE', mainColumns.filter(([k]) => !k.startsWith('mean_abs_'))],
       ['IMPULSGLEICHUNGEN · STUDIENPUNKT MIT VORZEICHEN' +
        (latestStudyPoint ? ' (x = ' + fmt(latestStudyPoint.x,2) + ', y = ' + fmt(latestStudyPoint.y,2) + ')' : ''),
        impulsStudy.map(([label,k]) => [k,label])],
       ['NUMERISCHE KONTROLLE', controlColumns.filter(([k]) => !k.startsWith('mean_abs_'))]
    ]) {"""
    muster = (r'for\s*\(\s*const\s*\[\s*title\s*,\s*cols\s*\]\s*of\s*'
              r'\[\s*\[\s*[^;]*?\bmainColumns\b[^;]*?\bcontrolColumns\b\s*\]\s*,?\s*\]\s*\)\s*\{')
    out[js], anzahl = re.subn(muster, lambda _: gruppen, out[js])
    if anzahl != 1:
        raise ValueError('Die Gruppierung der Vergleichstabelle in steuerung.js ist nicht eindeutig.')
    out[js] = out[js].replace('Nur sechs vom Nutzer gewuenschte Messgroessen oben', 'Messgrößen am Punkt und im Feld').replace('anderen sechs Optionen', 'anderen Optionen')
    out[js] = out[js].replace("'Konvektion', 'C", "'Konvektionsterm', 'C").replace("'Diffusion', 'D", "'Diffusionsterm', 'D")
    # Beispiele für die Dezimaldarstellung im ausgelieferten Skript vereinheitlichen.
    out[js] = re.sub(r'//\s*\w{3}:\s*0,0007[ \t]*$', '// Beispiel: 0,0007', out[js], flags=re.MULTILINE)
    for name, code in out.items():
        if name.endswith('.py'):
            compile(code, name, 'exec')
    return out


# Zuordnung wie bei den Zeitkurven: Hintergrund, Linie und dunkle Schrift.
HOEHENFARBEN = {
    0.5: ('#E3F2FF', '#247BB9', '#134F7B'),
    1.0: ('#FFF0DC', '#E28A34', '#814100'),
    1.5: ('#DCF6EF', '#087D79', '#075A56'),
}


def hoehenstil():
    """Die neun Messspalten sind in drei Gruppen mit je drei Zeiten angeordnet."""
    regeln = ['<style id="hoehenfarben">']
    for nr, (grund, akzent, schrift) in enumerate(HOEHENFARBEN.values(), 1):
        start = (nr - 1) * 3 + 1
        karten = [f'#stats > .stat-group:nth-child({nr})',
                  f'#punkt-werte > .punkt-card:nth-child({nr}):not(:only-child)',
                  f'#feldtest .zeitwerte > div:nth-child({nr})']
        kopf = f'#height-table .height-groups th:nth-child({nr+1})'
        zellen = [f'#height-table .time-groups th:nth-child({k})'
                  for k in range(start, start+3)]
        # Erste Spalte für Messgrößen und durchgehende Gruppenzeilen auslassen.
        zellen += [f'#study-body > tr:not(.matrix-group) > td:nth-child({k+1})'
                   for k in range(start, start+3)]
        regeln.append(',\n'.join(karten + [kopf] + zellen) + ' {'
                      f'--grund:{grund};--akzent:{akzent};--schrift:{schrift};'
                      'background:var(--grund);color:var(--schrift);'
                      'print-color-adjust:exact;-webkit-print-color-adjust:exact;}')
        regeln.append(',\n'.join(karten + [kopf]) + ' {border-top:4px solid var(--akzent);}')
    regeln.append("""
#stats .stat-group .stat {
  background:var(--grund);border:1px solid #16375024;color:var(--schrift)
}
#stats .stat-group-head, #stats .stat:not(.warn) strong,
#punkt-werte .punkt-card b, #punkt-werte .punkt-card strong {color:var(--schrift)}
#stats .stat span, #punkt-werte .punkt-werte-row span, #punkt-werte .punkt-card small {color:#40596B}
#feldtest .zeitwerte > div {font-variant-numeric:tabular-nums}
#height-table .time-groups th {border-bottom:2px solid var(--akzent)}
#height-table .time-groups th:nth-child(3n+1),
#height-table #study-body tr:not(.matrix-group) td:nth-child(3n+2) {border-left:2px solid #fff}
#height-table #study-body .pending-cell {color:#495E70}
#height-table #study-body .bad, #stats .stat.warn strong {color:#982A19!important;font-weight:800}
#height-table #study-body .bad, #stats .stat.warn {box-shadow:inset 0 0 0 2px #BC4936}
#height-table #study-body tr:not(.matrix-group):hover td:not(:first-child) {filter:brightness(.96)}
</style>
""")
    return '\n'.join(regeln)


HEADER = """
<div id="bfs-impuls" style="padding:12px 16px;background:#e4f5f2;color:#0c4856;margin:12px 0;border-left:4px solid #007c77">
  <strong>Impulsgleichungen · Punktwerte in der Tabelle</strong> &nbsp; Rᵤ = Dᵤ − Cᵤ &nbsp; und &nbsp; Rᵥ = Dᵥ − Cᵥ
  <div style="margin-top:7px;display:flex;flex-wrap:wrap;gap:8px 18px;font-size:0.93rem">
    <a style="color:#095278" href="#stats">Feldmittel</a>
    <a style="color:#095278" href="#punkt-werte">Messpunkt</a>
    <a style="color:#095278" href="#metric">Zeitverlauf</a>
    <a style="color:#095278" href="#impuls-werte">Impulsterme in der Tabelle</a>
    <a style="color:#095278" href="#study-run">Studie starten</a>
  </div>
  <div id="impuls-check" style="font-size:.84rem;margin-top:6px">Anzeige wird geprüft …</div>
</div>
<style>
#stats,#punkt-werte,#metric,#impuls-werte,#study-run{scroll-margin-top:95px}
#stats .stat span{white-space:normal;overflow-wrap:anywhere}
#impuls-werte td{background:#e8f1f7;color:#23506c}
#impuls-werte:target td{background:#d5e5ef}
#feldtest{margin:14px 0;padding:14px;border:1px solid #c9e0ea;border-radius:12px;background:#f5fafc;color:#133852}
.zeitwerte{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,255px),1fr));gap:12px;margin:10px 0;font-size:.88rem;line-height:1.55}
.zeitwerte>div{background:white;padding:10px;border-radius:8px;border:1px solid #d9e6ec}
</style>
""" + hoehenstil()
EXTRA = r"""
// Kontrolliert die tatsächlich erzeugten Tabellen und Menüs.
(function () {
  const info = q('impuls-check');
  if (!info) return;
  const area = q('study-body');
  const verify = () => {
    // Auch nach einer Aktualisierung während der Studie nur die Punktwerte zeigen.
    let mittel = false;
    const terms = [];
    for (const row of Array.from(area.rows)) {
      const first = row.cells[0];
      if (!first) continue;
      const text = first.textContent.trim().toUpperCase();
      if (row.classList.contains('matrix-group') || first.colSpan > 1) {
        mittel = text.includes('IMPULSGLEICHUNGEN') && /MITTLERE\s+BETR|FELDMITTEL/.test(text);
        if (text.includes('IMPULSGLEICHUNGEN') && text.includes('STUDIENPUNKT')) terms.push(row);
      }
      if (mittel || (/^(KONVEKTION|DIFFUSION|RECHTE SEITE)/.test(text) && text.includes('MITTEL'))) row.remove();
    }
    if (terms.length) terms[0].id = 'impuls-werte';
    const ready = terms.length === 1 &&
       q('metric').querySelectorAll('option[value^="mean_abs_"]').length >= 6 &&
       q('punkt-metric').querySelector('option[value="r_u"]') &&
       q('height-metric').querySelector('option[value="probe_r_v"]');
    info.textContent = ready
      ? '6 Terme aktiv · Konvektion, Diffusion und rechte Seite in x- und y-Richtung'
      : 'Die Impulswerte sind noch nicht vollständig geladen.';
  };
  new MutationObserver(verify).observe(area, {childList:true});
  verify();
})();
"""

# Zusatzdiagnose der Webansicht. Weder Schrittweite noch Löser werden verändert.
FELDTEST = '''
from collections import deque
import numpy as np
from s08_einzelseite import zeit_de


def pruefe_felder(sim):
    """Zeitliche Spannweite an jedem Ort, danach Maximum über das Fluid."""
    if sim.n == 0 or sim.n % 6:
        return
    if not hasattr(sim, '_zeitfenster'):
        sim._zeitfenster = deque()
    daten = sim._zeitfenster
    if daten and daten[-1][0] == sim.t:
        return
    U = sim.par.U_ref
    geschwindigkeit = np.concatenate((sim.u[sim.g.u_open], sim.v[sim.g.v_open])) / U
    druck = sim.p[sim.g.fluid] / (sim.par.rho * U**2)
    daten.append((float(sim.t), geschwindigkeit, druck))
    while len(daten) > 1 and sim.t - daten[1][0] >= 5.0:
        daten.popleft()
    if sim.t - daten[0][0] < 5.0:
        return
    du, dp = (float(np.max(np.ptp([s[i] for s in daten], axis=0))) for i in (1, 2))
    seit = getattr(sim, '_feldtest', {}).get('seit')
    if max(du, dp) >= 0.001:
        seit = None
    elif seit is None:
        seit = {'t': zeit_de(sim.t), 'n': int(sim.n)}
    sim._feldtest = dict(du=du, dp=dp, seit=seit, von=zeit_de(daten[0][0]), bis=zeit_de(sim.t))


def zeitbild(state, daten):
    """Messwerte und Diagramme unter derselben Sperre erstellen."""
    from base64 import b64encode
    seite = int(daten['seite'])
    if seite not in range(1, 7):
        raise ValueError('Ungültige Diagrammseite.')
    modus = daten.get('modus') or standardmodus(seite)
    if not erlaubter_modus(seite, modus):
        raise ValueError('Unbekannte Darstellung.')
    def bild(nr, art):
        return 'data:image/png;base64,' + b64encode(state.png(nr, art)).decode('ascii')
    with state.lock:
        aktion = daten.get('aktion', 'status')
        if aktion == 'schritt':
            stand = state.step(int(daten.get('schritte', 6)))
        elif aktion == 'reset':
            stand = state.reset()
        elif aktion == 'punkt':
            stand = state.set_druckpunkt(daten['x'], daten['y'])
        elif aktion == 'status':
            stand = state.status()
        else:
            raise ValueError('Ungültige Aktion.')
        stand['zeit_text'] = zeit_de(stand['t'])
        stand['feldtest'] = {f'{h:.1f}': getattr(sim, '_feldtest', None)
                             for h, sim in state.sims.items()}
        if any(zeit_de(sim.t) != stand['zeit_text'] or sim.n != stand['zeit_schritte']
               for sim in state.sims.values()):
            raise ValueError('Zeit oder Schrittzahl der Höhen stimmen nicht überein.')
        stand['bild'] = bild(seite, modus)
        if daten.get('strom'):
            stand['strombild'] = stand['bild'] if (seite, modus) == (3, 'strom') else bild(3, 'strom')
        return stand

'''

ZEIT_JS = r"""
// Erst nach dem Dekodieren des Bildes den gesamten Stand anzeigen.
let zeitFolge = Promise.resolve();
const zeitKanal = typeof BroadcastChannel === 'function' ? new BroadcastChannel('bfs-zeit-v4') : null;
function zeitbild(aktion = 'status', extra = {}) {
  async function laden() {
    const modus = q('visual-mode').value;
    const strom = q('punkt-metric').value === 'stromlinien';
    const stand = await api('/api/zeitbild', {aktion, seite, modus, strom, ...extra});
    if (zeitKanal && aktion !== 'status') zeitKanal.postMessage(aktion);
    const neu = q('diagramm').cloneNode(false);
    neu.loading = 'eager';
    neu.src = stand.bild;
    await neu.decode();
    if (strom) {
      const zusatz = new Image();
      zusatz.src = stand.strombild;
      await zusatz.decode();
      stand.stromBildNeu = zusatz;
    }
    if (modus !== q('visual-mode').value || strom !== (q('punkt-metric').value === 'stromlinien')) return;
    q('diagramm').replaceWith(neu);
    display(stand);
    feldtestAnzeigen(stand);
  }
  const auftrag = zeitFolge.then(laden);
  zeitFolge = auftrag.catch(() => {});
  return auftrag;
}
if (zeitKanal) {
  let offen = false, erneut = false;
  zeitKanal.onmessage = async ev => {
    if (ev.data === 'reset') stop();
    if (offen) { erneut = true; return; }
    offen = true;
    try {
      do { erneut = false; await zeitbild(); } while (erneut);
    } catch (e) { console.warn('Zeitabgleich fehlgeschlagen', e); }
    finally { offen = false; }
  };
}
function feldtestAnzeigen(stand) {
  let box = q('feldtest');
  if (!box) {
    box = document.createElement('section');
    box.id = 'feldtest';
    q('stats').insertAdjacentElement('beforebegin', box);
  }
  const zeilen = liveHeights.map(h => {
    const d = stand.feldtest[hKey(h)];
    const ok = d && d.seit;
    const text = !d ? 'Messfenster wird gefüllt' : ok
      ? 'Annähernd stationär seit t = ' + ok.t + ' · Schritt ' + ok.n
      : 'Noch zeitlich veränderlich';
    const wert = n => n.toExponential(3).replace('.', ',');
    return '<div><b>h = ' + fmt(h,1) + '</b><br><strong style="color:' +
      (ok ? '#006657' : '#8b4800') + '">' + text + '</strong>' +
      (d ? '<br>Max. Spannweite · u*, v* ' + wert(d.du) + ' · p* ' + wert(d.dp) +
           '<br>Messfenster von t = ' + d.von + ' bis ' + d.bis : '') + '</div>';
  });
  box.innerHTML = '<b>Stationarität der Strömung · t = ' + stand.zeit_text +
    ' · Schritt ' + stand.zeit_schritte + '</b><div class="zeitwerte">' + zeilen.join('') +
    '</div><small>Alle 6 Schritte erfasst. An jeder offenen Gitterfläche für u* und v* sowie in jeder Fluidzelle für p* muss die zeitliche Spannweite über mindestens 5 Zeiteinheiten unter 0,001 liegen. Die Anzeige wird laufend neu geprüft.</small>';
}
"""

def synchronisieren(root, edited, server):
    import re
    def ersetze(text, alt, neu):
        if text.count(alt) != 1:
            raise ValueError('Die Zeitansicht benötigt die Projektversion mit folgender Stelle: ' + alt[:85])
        return text.replace(alt, neu, 1)
    name = 's08_einzelseite.py'
    plot = (root/name).read_text(encoding='utf-8-sig')
    plot = ersetze(plot, '{sim.t:.2f}', '{zeit_de(sim.t)}   ·   Schritt {sim.n}')
    plot = plot.replace('{sim.t:.3f}', '{zeit_de(sim.t)}')
    # Nur die Überschriften einfärben. Die physikalische Farbskala bleibt erhalten.
    plot = plot.replace('            panel_title,\n            loc="left",',
                        '            panel_title,\n            loc="left",\n'
                        '            color=HOEHENFARBEN[float(sim.par.h)][2],\n'
                        '            bbox=dict(facecolor=HOEHENFARBEN[float(sim.par.h)][0],\n'
                        '                      edgecolor="none", boxstyle="round,pad=0.14"),')
    plot += '\n\nHOEHENFARBEN = ' + repr(HOEHENFARBEN) + '\n'
    edited[name] = plot + '''

def zeit_de(t):
    return format(float(t), '.3f').replace('.', ',')
'''
    server = ersetze(server, 'class Zustand:', FELDTEST + 'class Zustand:')
    stelle = '                    sim.step(1, target=new_t)'
    server = ersetze(server, stelle, stelle + '\n                    pruefe_felder(sim)')
    stelle = "                if path == '/api/druckpunkt':"
    server = ersetze(server, stelle, """                if path == '/api/zeitbild':
                    self.send(zeitbild(state, payload))
                    return
""" + stelle)
    js = edited[FILES[-1]]
    js = ersetze(js, 'function display(status) {', ZEIT_JS + '\nfunction display(status) {')
    js = re.sub(r'fmt\((?:d|status)\.t,\s*3\)', 'status.zeit_text', js)
    js = js.replace('<small>t = ${status.zeit_text}</small>',
                    '<small>t = ${status.zeit_text} · Schritt ${status.zeit_schritte}</small>')
    js = ersetze(js, "  q('diagramm').src = `/api/diagramm/${seite}?modus=${encodeURIComponent(mode)}&stand=${status.zeit_schritte}`;", '')
    js = ersetze(js, '    const url = `/api/diagramm/3?modus=strom&stand=${stand}`;', """    const url = status.strombild;
    if (status.stromBildNeu && bild !== status.stromBildNeu) {
      const neu = status.stromBildNeu;
      neu.id = bild.id;
      neu.alt = bild.alt;
      neu.style.cssText = bild.style.cssText;
      bild.replaceWith(neu);
      bild = neu;
    }""")
    js = ersetze(js, "    const r = await api('/api/step', {schritte: 6});\n    display(r);",
                 "    await zeitbild('schritt', {schritte: 6});")
    js = ersetze(js, "display(await api('/api/reset', {}))", "await zeitbild('reset')")
    js = ersetze(js, "const status = await api('/api/druckpunkt', {x,y});", "await zeitbild('punkt', {x,y});")
    js = ersetze(js, "    display(status);\n    matrixChart();", "    matrixChart();")
    js = js.replace("api('/api/status').then(display)", "zeitbild()")
    for alt in ('display(lastStatus)', 'punktCurves(lastStatus)'):
        js = ersetze(js, '{if (lastStatus) ' + alt + ';}', '{zeitbild().catch(e => alert(e.message));}')
    edited[FILES[-1]] = js
    compile(edited[name], name, 'exec')
    compile(server, 's18_web_einfach.py', 'exec')
    return server


def prepare(root, tmp):
    source = {f:(root/f).read_text(encoding='utf-8-sig') for f in FILES}
    edited = build(source)
    server = (root/'s18_web_einfach.py').read_text(encoding='utf-8-sig')
    server = synchronisieren(root, edited, server)
    js = edited[FILES[-1]]
    if 'IMPULSGLEICHUNGEN · MITTLERE BETRÄGE' in js or any(token not in js for token in ['...impulsLocal','...impulsMean',
             'IMPULSGLEICHUNGEN · STUDIENPUNKT',
             'impulsOptions(', 'Konvektionsterm', 'Diffusionsterm']):
        raise ValueError('In steuerung.js fehlen die erwarteten Einträge. Bitte die Dateiversion prüfen.')
    for name in ['startseite.html','einzelseite.html','stil.css']:
        f = root/'webseite'/name
        (tmp/'webseite').mkdir(exist_ok=True)
        shutil.copyfile(f,tmp/'webseite'/name)
    page = tmp/'webseite'/'einzelseite.html'
    html = page.read_text(encoding='utf-8-sig')
    if '</header>' not in html or '/assets/steuerung.js' not in html:
        raise ValueError('In einzelseite.html fehlt der Kopfbereich oder der Verweis auf steuerung.js.')
    html = html.replace('/assets/steuerung.js', '/assets/steuerung.js?v=farben5')
    page.write_text(html.replace('</header>','</header>'+HEADER,1),encoding='utf-8')
    edited[FILES[-1]] = js + '\n' + EXTRA
    for f, text in edited.items():
        (tmp/f).write_text(text, encoding='utf-8')
    # Den HTTP-Server des Projekts verwenden und vor dem Öffnen prüfen.
    bind = "server = ThreadingHTTPServer(('127.0.0.1', port), Handler)"
    if server.count(bind) != 1:
        raise ValueError('Die Version von s18_web_einfach.py stimmt nicht mit der erwarteten Version überein.')
    server = server.replace(bind, "return ThreadingHTTPServer(('127.0.0.1', port), Handler)")
    (tmp/'s18_web_einfach.py').write_text(server, encoding='utf-8')

def verify(port):
    def request(path, data=None):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
        try:
            c.request('GET' if data is None else 'POST', path,
                      None if data is None else json.dumps(data).encode(),
                      {'Content-Type':'application/json'})
            response = c.getresponse()
            text = response.read().decode('utf-8-sig')
            if response.status!=200:
                raise ValueError(path+' '+text[:200])
            return json.loads(text) if path.startswith('/api/') else text
        finally:
            c.close()
    for n in range(1,7):
        page = request('/seite/'+str(n))
        if 'id="hoehenfarben"' not in page or not all(f[0] in page for f in HOEHENFARBEN.values()):
            raise ValueError('Fehlende Höhenfarben auf Seite '+str(n))
        if 'Punktwerte in der Tabelle' not in page or 'id="bfs-impuls"' not in page or 'id="study-body"' not in page:
            raise ValueError('Die Tabelle fehlt auf Seite '+str(n))
    js = request('/assets/steuerung.js')
    if 'MITTLERE BETRÄGE' in js.upper() or MARK not in js or 'impuls-werte' not in js or 'impulsStudy.map' not in js:
        raise ValueError('Der Server liefert eine veraltete Version der Weboberfläche.')
    status = request('/api/zeitbild',{'aktion':'schritt', 'seite':1, 'schritte':2})
    if not status['bild'].startswith('data:image/png;base64,iVBOR') or status['zeit_schritte']!=2:
        raise ValueError('Das Vergleichsbild oder der Zeitschritt ist ungültig.')
    if status['zeit_text'] != format(status['t'],'.3f').replace('.',','):
        raise ValueError('Unterschiedliche Zeitangaben in der Live-Ansicht.')
    import math
    for h in ('0.5','1.0','1.5'):
        point = status['punkt_werte'][h]
        stats = status['werte'][h]
        for ax in 'uv':
            c,d,r = [point[z+'_'+ax] for z in 'cdr']
            if not math.isclose(d-c,r,abs_tol=1e-11):
                raise ValueError('Die Prüfung der Gleichung R = D − C ist fehlgeschlagen.')
            for z in 'cdr':
                k=z+'_'+ax
                if not math.isfinite(stats['mean_abs_'+k]) or not math.isfinite(point[k]):
                    raise ValueError('Fehlender Messwert für '+k)
                if k not in status['punkt_historien'][h][-1] or 'mean_abs_'+k not in status['historien'][h][-1]:
                    raise ValueError('Fehlende Diagrammdaten für '+k)
    request('/api/reset',{})

def launch(args):
    root = Path(__file__).resolve().parent
    if not (root/'s04_impuls.py').is_file():
        raise SystemExit('Bitte 00_pipeline.py im Projektordner speichern. Die Datei s04_impuls.py muss im selben Ordner liegen.')
    print('Projektordner:',root,flush=True)
    sys.dont_write_bytecode=True
    with tempfile.TemporaryDirectory(prefix='bfs_terme_') as td:
        tmp = Path(td)
        prepare(root,tmp)
        sys.path[:0] = [str(tmp),str(root)]
        import s18_web_einfach as app
        try:
            srv = app.server_start(port=args.anschluss, h=args.h, browser=False)
        except OSError as e:
            if e.errno not in (errno.EADDRINUSE,10048): raise
            raise SystemExit(f'Port {args.anschluss} ist bereits belegt. Bitte den bisherigen Server mit Strg+C (Ctrl+C) beenden und python 00_pipeline.py erneut ausführen.') from e
        port=srv.server_address[1]
        worker=threading.Thread(target=srv.serve_forever,daemon=True)
        worker.start()
        try:
            verify(port)
            url=f'http://127.0.0.1:{port}/seite/1?v=farben5'
            print('Tabelle: Impulsterme am Studienpunkt. Prüfung erfolgreich. Alle 6 Seiten, 3 Stufenhöhen, 6 Impulsterme und die Diagrammdaten sind verfügbar.',flush=True)
            if args.test: return
            print('Weboberfläche:',url,'\nZum Beenden Strg+C drücken.', flush=True)
            if not args.kein_browser: webbrowser.open(url)
            while worker.is_alive():
                worker.join(1.0)
        finally:
            srv.shutdown()
            srv.server_close()


class DeutscheArgumente(argparse.ArgumentParser):
    def format_help(self):
        text = super().format_help()
        return 'Aufruf: ' + text.split(': ', 1)[-1]

    def error(self, message):
        import re
        optionen = ', '.join(dict.fromkeys(re.findall(r'--[a-z][a-z-]*', message)))
        hinweis = f' Betroffene Optionen: {optionen}.' if optionen else ''
        self.exit(2, f'Ungültige oder unvollständige Befehlszeile.{hinweis} '
                     'Die verfügbaren Optionen stehen unter python 00_pipeline.py --help.\n')


def main():
    p = DeutscheArgumente(description='Strömung über eine rückwärtsgewandte Stufe mit Euler und CG', add_help=False)
    p._optionals.title = 'Optionen'
    p.add_argument('-h', '--help', action='help', help='Diese Hilfe anzeigen und das Programm beenden')
    p.add_argument('--h',type=float,default=1.0,choices=[.5,1.,1.5],help='Stufenhöhe für den ParaView-Export')
    p.add_argument('--t',type=float,default=.5,help='Zielzeit bei CSV- und ParaView-Export')
    p.add_argument('--anschluss',type=int,default=8765,help='Port des lokalen Servers (Standardwert 8765)')
    p.add_argument('--kein-browser',action='store_true',help='Den Browser nicht automatisch öffnen')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--test',action='store_true',help='Webseiten und Messwerte prüfen und beenden')
    mode.add_argument('--hoehen-csv',type=str,metavar='DATEI',help='Messwerte für drei Stufenhöhen als CSV speichern')
    mode.add_argument('--zeitmatrix-csv',type=str,metavar='DATEI',help='Je drei Stufenhöhen und Zeitpunkte als CSV speichern')
    mode.add_argument('--paraview',action='store_true',help='Daten für ParaView exportieren')
    mode.add_argument('--paraview-sync',action='store_true',help='Web-Zeit-Höhen-Matrix als ParaView-Daten exportieren')
    p.add_argument('--pv-sync-ausgabe',default='paraview_pipeline_sync',metavar='ORDNER',help='Zielordner für die synchronisierte Ausgabe')
    p.add_argument('--pv-intervall',type=float,default=1.0,help='Abstand der CFD-Aufnahmen')
    p.add_argument('--pv-frames',type=int,default=11,help='Anzahl der Aufnahmen für ParaView')
    p.add_argument('--pv-ausgabe',default='paraview_ausgabe',metavar='ORDNER',help='Zielordner für ParaView')
    args=p.parse_args()
    if args.zeitmatrix_csv or args.hoehen_csv:
        from s17_messwerte import hoehenstudie,hoehen_zeitstudie
        def progress(frac,msg,*_):
            print(f'\r{frac*100:.1f}% {msg}',end='',flush=True)
        vals = (hoehen_zeitstudie(fortschritt=progress) if args.zeitmatrix_csv
                else hoehenstudie(args.t,fortschritt=progress))
        path=Path(args.zeitmatrix_csv or args.hoehen_csv)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(vals[0]),delimiter=';')
            writer.writeheader()
            writer.writerows(vals)
        print('\nGespeichert:',path.resolve())
        return
    if args.paraview_sync:
        from s20_paraview_pipeline_sync import export_pipeline_synchron
        result=export_pipeline_synchron(args.pv_sync_ausgabe,intervall=args.pv_intervall,
                 progress=lambda h,t,i,phase:print(f'h={h:.1f} / t={t:.3f} / CFD-Aufnahme={i} ({phase})',flush=True))
        print('Web-identischer ParaView-Export:',result)
        return
    if args.paraview:
        from s13_paraview_export import export_paraview
        result=export_paraview(h=args.h,end_time=args.t,frames=args.pv_frames,
                               output=args.pv_ausgabe,
                               progress=lambda i,n,t,diag:print(f'{i}/{n} t={t:.4f} CG={diag["iterations"]} Residuum={diag["pressure_residual"]:.5g}',flush=True))
        print('ParaView-Daten:',result['output'])
        return
    launch(args)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Der Server wurde beendet.')
    except (ValueError, FileNotFoundError, ImportError) as exc:
        raise SystemExit(f'Start fehlgeschlagen: {exc}') from exc
