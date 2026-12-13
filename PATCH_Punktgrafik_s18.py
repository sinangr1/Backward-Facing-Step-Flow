"""Punktzeitdiagramm nachrüsten, ohne bestehenden Solver anzufassen.

Voraussetzung: Die vorherige funktionierende Druckpunkt-API ist vorhanden.
Sichert s18_web_einfach.py als s18_web_einfach.py.bak_punktgrafik.
"""
from pathlib import Path
import ast
import sys

SRC = Path(__file__).resolve().parent / 's18_web_einfach.py'
BACKUP = SRC.with_name('s18_web_einfach.py.bak_punktgrafik')
MARKER = '# PUNKTGRAFIK_ERWEITERUNG_2026'


def ersetzen(src, alt, neu):
    n = src.count(alt)
    if n != 1:
        raise ValueError(
            'Die installierte Druckpunkt-API ist anders als erwartet ('
            + alt.strip().splitlines()[0][:85] + f'; gefunden {n}). '
            'Keine Änderung durchgeführt.'
        )
    return src.replace(alt, neu, 1)


def patch(src):
    if MARKER in src:
        return src
    if '# DRUCKPUNKT_ERWEITERUNG_2026' not in src:
        raise ValueError('Die vorherige Druckpunkt-API fehlt. Erst das bisherige Druckpunkt-Paket installieren.')

    # Alte Druck-Punktkurve bleibt funktionsfähig; der Messdatensatz enthält
    # nun zusätzlich lokale u, v, |u|, Wirbelstärke, F/G und Divergenz.
    src = ersetzen(src,
        'from s25_druckpunkt import druck_an_position  # DRUCKPUNKT_ERWEITERUNG_2026',
        'from s25_druckpunkt import druck_an_position, punkt_reihe  # DRUCKPUNKT_ERWEITERUNG_2026\n' + MARKER)

    src = ersetzen(src,
        "                    pwert = druck_an_position(sim, x, y)['p_star']\n"
        "                    self.punkt_historien[h].append({'t': float(sim.t), 'p': pwert})",
        "                    self.punkt_historien[h].append(punkt_reihe(sim, x, y))")

    src = ersetzen(src,
        "                aktuell = druck_an_position(self.sims[h], self.punkt_x, self.punkt_y)\n"
        "                self.punkt_historien[h].append({'t': float(self.sims[h].t), 'p': aktuell['p_star']})",
        "                self.punkt_historien[h].append(\n"
        "                    punkt_reihe(self.sims[h], self.punkt_x, self.punkt_y)\n"
        "                )")

    ast.parse(src, filename=str(SRC))
    return src


def main():
    if not SRC.is_file():
        sys.exit('FEHLER: s18_web_einfach.py fehlt. Bitte im Projekt-Hauptverzeichnis starten.')
    if not (SRC.parent/'s25_druckpunkt.py').is_file():
        sys.exit('FEHLER: s25_druckpunkt.py fehlt im gleichen Verzeichnis.')
    old = SRC.read_text(encoding='utf-8')
    if MARKER in old:
        print('FERTIG: Punktgrafik war bereits installiert – keine Änderung.')
        return
    try:
        new = patch(old)
    except Exception as exc:
        sys.exit('FEHLER: ' + str(exc))
    BACKUP.write_text(old, encoding='utf-8')
    SRC.write_text(new, encoding='utf-8')
    print('FERTIG: Lokale Punktmesswerte und Punkt-Zeitdiagramm eingebaut.')
    print('Sicherung:', BACKUP.name)
    print('Jetzt Webserver neu starten und Strg + F5 drücken.')

if __name__ == '__main__':
    main()
