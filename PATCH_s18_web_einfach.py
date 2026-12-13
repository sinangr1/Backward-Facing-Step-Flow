"""Einmaliger, konservativer Patch der bestehenden Web-API.

Im Hauptverzeichnis des Backward-Facing-Step-Flow-Repositories aufrufen:
    python PATCH_s18_web_einfach.py

Die vorhandene Datei s18_web_einfach.py bleibt vollständig erhalten,
zusätzliche Punktmessungen werden eingehängt. Vorher wird automatisch
s18_web_einfach.py.bak_druckpunkt angelegt.
"""
from pathlib import Path
import ast
import sys

SRC = Path(__file__).resolve().parent / 's18_web_einfach.py'
BACKUP = SRC.with_suffix('.py.bak_druckpunkt')
MARKER = '# DRUCKPUNKT_ERWEITERUNG_2026'


def must_replace(data, before, after, number=1):
    found = data.count(before)
    if found < number:
        raise RuntimeError(
            f'Backend ist anders aufgebaut als erwartet: {before.strip()[:90]!r} '
            f'(gefunden {found}, benötigt {number}). Keine Datei wurde geändert.'
        )
    return data.replace(before, after, number)


def patch(src):
    if MARKER in src:
        return src

    # Append at module import level without changing the computational methods.
    src = must_replace(src,
        'from s04_impuls import choose_dt\n',
        'from s04_impuls import choose_dt\nfrom s25_druckpunkt import druck_an_position  '+MARKER+'\n')

    src = must_replace(src,
        '        self.study = None\n',
        '        self.punkt_x, self.punkt_y = 4.0, 0.8\n'
        '        self.study = None\n')

    anchor = '        self.histories = {h: [] for h in VERGLEICHS_HOEHEN}\n'
    src = must_replace(src, anchor,
        anchor+'        self.punkt_historien = {h: [] for h in VERGLEICHS_HOEHEN}\n')
    reset_anchor = '            self.histories = {h: [] for h in VERGLEICHS_HOEHEN}\n'
    src = must_replace(src, reset_anchor,
        reset_anchor+'            self.punkt_historien = {h: [] for h in VERGLEICHS_HOEHEN}\n')

    insert_methods = '''    def set_druckpunkt(self, x, y):
        """Neue Messposition; nur die Punktkurve wird zurückgesetzt."""
        with self.lock:
            x, y = float(x), float(y)
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError('x und y müssen endliche Zahlen sein.')
            par = next(iter(self.sims.values())).par
            if not (0 <= x <= par.xlength and 0 <= y <= par.ylength):
                raise ValueError('Punkt liegt außerhalb des Kanals.')
            if (x, y) != (self.punkt_x, self.punkt_y):
                self.punkt_x, self.punkt_y = x, y
                self.punkt_historien = {h: [] for h in VERGLEICHS_HOEHEN}
                for h, sim in self.sims.items():
                    pwert = druck_an_position(sim, x, y)['p_star']
                    self.punkt_historien[h].append({'t': float(sim.t), 'p': pwert})
            return self.status()

'''
    src = must_replace(src, '    def status(self):\n',insert_methods+'    def status(self):\n')

    src = must_replace(src,
        "                'werte': werte,\n",
        """                'werte': werte,
                'punkt_position': {'x': self.punkt_x, 'y': self.punkt_y},
                'punkt_werte': {f'{h:.1f}': druck_an_position(sim, self.punkt_x, self.punkt_y)
                                for h, sim in self.sims.items()},
                'punkt_historien': {f'{h:.1f}': self.punkt_historien[h][-220:]
                                    for h in VERGLEICHS_HOEHEN},
""")

    src = must_replace(src,
        '                self.histories[h].append(messwerte(self.sims[h]))\n',
        '''                self.histories[h].append(messwerte(self.sims[h]))
                aktuell = druck_an_position(self.sims[h], self.punkt_x, self.punkt_y)
                self.punkt_historien[h].append({'t': float(self.sims[h].t), 'p': aktuell['p_star']})
''')

    src = must_replace(src,
        "                'aktuell_h': 0.5,\n",
        "                'punkt': {'x': self.punkt_x, 'y': self.punkt_y},\n"
        "                'aktuell_h': 0.5,\n")

    src = must_replace(src,
        '                results = hoehen_zeitstudie(fortschritt=update, abbruch=cancel)\n',
        """                results = hoehen_zeitstudie(
                    fortschritt=update, abbruch=cancel,
                    druckpunkt=(job['punkt']['x'], job['punkt']['y'])
                )
""")

    src = must_replace(src,
        "                if path == '/api/step':\n",
        """                if path == '/api/druckpunkt':
                    self.send(state.set_druckpunkt(payload.get('x'), payload.get('y')))
                    return

                if path == '/api/step':
""")
    ast.parse(src, filename=str(SRC))
    return src


def main():
    if not SRC.is_file():
        sys.exit('FEHLER: s18_web_einfach.py nicht gefunden. PATCH-Datei ins GitHub-Projekt-Hauptverzeichnis kopieren.')
    old = SRC.read_text(encoding='utf-8')
    if MARKER in old:
        print('Druckpunkt-Erweiterung ist bereits eingebaut – keine Änderung nötig.')
        return
    try:
        new = patch(old)
    except Exception as exc:
        sys.exit('FEHLER: ' + str(exc))
    BACKUP.write_text(old, encoding='utf-8')
    SRC.write_text(new, encoding='utf-8')
    print('FERTIG: s18_web_einfach.py ergänzt. Sicherung:', BACKUP.name)
    print('Webserver neu starten, dann Strg + F5.')


if __name__ == '__main__':
    main()
