#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Erlaubt die vorhandene Punktmessung auf allen sechs Diagrammseiten.

Wichtig: Keine Aenderung am CG-Solver, der API, der Messwertauswahl
oder an der darunterliegenden LIVE-DIAGNOSTIK. Nur ein CSS-Filter im
bereits gemeinsam genutzten HTML-Template wird entfernt.
"""
from pathlib import Path
from datetime import datetime
import re
import shutil
import sys

MARKER = "PUNKTGRAFIK_ALLE_SECHS_SEITEN_2026"
# Auch mit unterschiedlichen Leerzeichen tolerant, aber nur fuer die
# konkrete, bekannte Sperre der Seiten 1, 3, 4 und 5.
HIDE_RULE = re.compile(
    r'body\s*:\s*not\(\s*\[\s*data-seite\s*=\s*[\"\']2[\"\']\s*\]\s*\)'
    r'\s*:\s*not\(\s*\[\s*data-seite\s*=\s*[\"\']6[\"\']\s*\]\s*\)'
    r'\s*\.punkt-panel\s*\{\s*display\s*:\s*none\s*;?\s*\}',
    flags=re.IGNORECASE,
)

def find_template(here):
    for folder in (here, here.parent, here.parent.parent):
        candidate = folder / 'webseite' / 'einzelseite.html'
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        'webseite/einzelseite.html fehlt. Bitte beide Installer-Dateien in den '
        'Projekt-Hauptordner neben dem Ordner webseite legen.'
    )

def upgrade(text):
    required = ('class="punkt-panel"', 'id="punkt-werte"',
                'id="punkt-kurve"', 'id="probe-apply"', 'data-seite="%%NUM%%"')
    missing = [item for item in required if item not in text]
    if missing:
        raise ValueError('Das Punktgrafik-Template ist nicht kompatibel. Fehlend: '
                         + ', '.join(missing))
    if MARKER in text:
        return text, False
    modified, count = HIDE_RULE.subn('/* ' + MARKER + ': Punktmessung auf allen 6 Seiten sichtbar. */', text)
    if count != 1:
        raise ValueError(
            'Die erwartete CSS-Sperre wurde nicht genau einmal gefunden '
            f'(gefunden: {count}). Keine Datei wurde veraendert.'
        )
    return modified, True

def main():
    template = find_template(Path(__file__).resolve().parent)
    original = template.read_text(encoding='utf-8-sig')
    updated, changed = upgrade(original)
    if not changed:
        print('BEREITS AKTUELL: Punktmessung ist auf allen 6 Seiten sichtbar.')
        return 0
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = template.with_name(template.name + '.bak_alle_seiten_' + stamp)
    shutil.copy2(template, backup)
    tmp = template.with_name(template.name + '.tmp_alle_seiten')
    tmp.write_text(updated, encoding='utf-8')
    tmp.replace(template)
    print('FERTIG: Punktmessung inklusive Punkt-Zeitgrafik auf allen 6 Seiten freigeschaltet.')
    print('Aktualisiert:', template)
    print('Sicherung:', backup)
    print('Keine CFD-, Python-API- oder JavaScript-Dateien geaendert.')
    print('Webserver neu starten und STRG + F5 druecken.')
    return 0

if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('FEHLER:', str(exc))
        sys.exit(1)
