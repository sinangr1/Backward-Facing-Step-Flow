#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Passt NUR die Auswahl des vorhandenen Punktdiagramms an die Live-Diagnostik an."""
from pathlib import Path
from datetime import datetime
import os
import shutil
import sys

MARKER = '// PUNKT_MESSGROESSEN_SYNC_2026'
TARGET = 'function punktCurves(status) {'
NEXT = '\nasync function punktSetzen() {'

BLOCK = r'''// PUNKT_MESSGROESSEN_SYNC_2026
// Die allgemeine LIVE-DIAGNOSTIK ist die einzige Quelle fuer die globalen Menueeintraege.
// Neue Optionen dort erscheinen automatisch auch oben. Punktwerte bleiben lokal.
function punktMetrikenSynchronisieren() {
  const punktAuswahl = q('punkt-metric');
  const liveAuswahl = q('metric');
  if (!punktAuswahl || !liveAuswahl || punktAuswahl.dataset.messgroessenSync === 'ja') return;

  const punktGruppe = document.createElement('optgroup');
  punktGruppe.label = 'Lokale Messwerte am gewählten Punkt';
  while (punktAuswahl.firstChild) punktGruppe.appendChild(punktAuswahl.firstChild);
  punktAuswahl.appendChild(punktGruppe);

  const feldGruppe = document.createElement('optgroup');
  feldGruppe.label = 'Alle Messgrößen der LIVE-DIAGNOSTIK (Gesamtfeld)';
  Array.from(liveAuswahl.querySelectorAll('option')).forEach(original => {
    const option = document.createElement('option');
    option.value = 'gesamt:' + original.value;
    option.textContent = original.textContent.trim().replace(/\s+/g, ' ');
    feldGruppe.appendChild(option);
  });
  punktAuswahl.appendChild(feldGruppe);
  punktAuswahl.dataset.messgroessenSync = 'ja';
}

function punktCurves(status) {
  const select = q('punkt-metric');
  if (!q('punkt-kurve') || !select) return;
  const selection = select.value;
  const istGesamt = selection.startsWith('gesamt:');
  const gesamtKey = istGesamt ? selection.slice('gesamt:'.length) : null;
  // Druck am gewaehlten Punkt ist immer lokal, selbst im uebernommenen Live-Menue.
  const istLokal = !istGesamt || gesamtKey === 'druck_am_punkt';
  const key = istLokal ? (gesamtKey === 'druck_am_punkt' ? 'p' : selection) : gesamtKey;
  const daten = istLokal ? (status.punkt_historien || {}) : (status.historien || {});
  const series = liveHeights.map(h => ({
    label: `h = ${fmt(h, 1)}`,
    color: liveColors[hKey(h)],
    points: (daten[hKey(h)] || [])
      .filter(v => v[key] !== null && v[key] !== undefined && Number.isFinite(Number(v[key])))
      .map(v => [Number(v.t), Number(v[key]), key === 'druckresiduum' ? v.druckiterationen_letzter_schritt : null])
  }));
  svgSeriesChart('punkt-kurve', series, 'Simulationszeit t', null, key);
  const note = q('punkt-kurven-hinweis');
  if (!note) return;
  const zaehler = series.map(s => s.points.length).join(' / ');
  const pos = status.punkt_position;
  if (istLokal) {
    note.textContent =
      `Lokale Messposition x=${fmt(pos?.x,2)}, y=${fmt(pos?.y,2)} · ` +
      `${zaehler} Messpunkte für h = 0,5 / 1,0 / 1,5. ` +
      'Bei Hinderniszellen fehlt die entsprechende Kurve. Eine neue Punktwahl startet diese Messreihe neu.';
  } else {
    const label = select.selectedOptions[0]?.textContent?.trim() || gesamtKey;
    note.textContent =
      `Gesamtfeld-Messgröße: ${label}. ${zaehler} gespeicherte Werte. ` +
      'WICHTIG: Dieser Wert gilt für die ganze Strömung, nicht für den Punkt (x, y). ' +
      'Die bestehende LIVE-DIAGNOSTIK unten bleibt unveraendert.';
  }
}
'''


def patch_js(s):
    if MARKER in s:
        return s
    if s.count(TARGET) != 1 or s.count(NEXT) != 1:
        raise ValueError('Erwartete Funktion punktCurves nicht genau einmal gefunden; Dateien wurden NICHT geaendert.')
    start = s.index(TARGET)
    end = s.index(NEXT, start)
    s = s[:start] + BLOCK + s[end:]
    needle = "api('/api/status').then(display).catch(e => alert(e.message));"
    if s.count(needle) != 1:
        raise ValueError('Initialisierung der Live-Diagnostik nicht eindeutig; keine Aenderung.')
    s = s.replace(needle, "punktMetrikenSynchronisieren();\n" + needle, 1)
    return s


def patch_html(s):
    if 'id="punkt-metric"' not in s or 'id="metric"' not in s:
        raise ValueError('HTML hat nicht beide Messgroessen-Auswahlfelder; keine Aenderung.')
    s = s.replace('Messgröße am Punkt\n          <select id="punkt-metric">',
                  'Messgröße (Punkt / Gesamtfeld)\n          <select id="punkt-metric">')
    original = ('Rückströmungslänge, Rückströmungsfläche und CG-Iterationen\n'
                '        gelten nicht für einen einzelnen Punkt; sie stehen unverändert in der\n'
                '        Live-Diagnostik unten.')
    neu = ('Die Auswahl enthält lokale Punktmesswerte und dieselben globalen Messgrößen wie unten.\n'
           '        Rückströmungslänge, Rückströmungsfläche und CG-Iterationen gelten für das\n'
           '        gesamte Strömungsfeld und sind keine Messwerte am ausgewählten Punkt.')
    s = s.replace(original, neu)
    return s


def main():
    here = Path(__file__).resolve().parent
    roots = [here, here.parent, here.parent.parent]
    root = next((d for d in roots if (d / 'webseite/steuerung.js').is_file() and
                 (d / 'webseite/einzelseite.html').is_file()), None)
    if root is None:
        raise RuntimeError('webseite/steuerung.js nicht gefunden. Dieses Paket in den Projektordner entpacken.')
    jsfile = root / 'webseite/steuerung.js'
    htmlfile = root / 'webseite/einzelseite.html'
    before_js = jsfile.read_text(encoding='utf-8')
    before_html = htmlfile.read_text(encoding='utf-8')
    after_js = patch_js(before_js)
    after_html = patch_html(before_html)
    # Erste Prüfung VOR jeder Änderung.
    for token in (MARKER, 'status.historien', 'status.punkt_historien', 'punktMetrikenSynchronisieren();'):
        if token not in after_js:
            raise RuntimeError('JavaScript-Validierung fehlgeschlagen: ' + token)
    changes = [(jsfile, before_js, after_js), (htmlfile, before_html, after_html)]
    changes = [(p, old, new) for p, old, new in changes if old != new]
    if not changes:
        print('BEREITS AKTUELL: Keine Dateiaenderung notwendig.')
    else:
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        for path, old, new in changes:
            backup = path.with_name(path.name + '.bak_messgroessen_' + stamp)
            shutil.copy2(path, backup)
            temp = path.with_name(path.name + '.tmp_messgroessen')
            temp.write_text(new, encoding='utf-8')
            os.replace(temp, path)
            print('AKTUALISIERT:', path.relative_to(root))
            print('SICHERUNG:', backup.relative_to(root))
    print('\nFERTIG: Obere Auswahl zeigt alle Live-Diagnostik-Messgroessen + eigene Punktwerte.')
    print('Unteres Diagramm und Python-Solver wurden NICHT geaendert.')
    print('Webserver neu starten und STRG + F5 druecken.')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('FEHLER:', str(exc))
        sys.exit(1)
