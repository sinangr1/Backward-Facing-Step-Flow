"""Lokale Webpräsentation: sechs Diagrammseiten mit drei festen Höhen parallel.

Sicherheitsprinzip: Jede numerische Rechnung nutzt Parameter(method='euler',
pressure_method='cg'). Browser-Formulare können die Verfahren nicht ändern.

V12:
- Live-Ansicht zeigt immer drei parallele Simulationen für h = 0,5 / 1,0 / 1,5.
- Eine gemeinsame Start/Pause/Reset-Steuerung bewegt alle drei Läufe synchron.
"""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from threading import RLock, Thread, Event
from io import StringIO
import webbrowser, json, csv, time, uuid, math, re

from s17_messwerte import simulation, messwerte, hoehen_zeitstudie, HOEHEN
from s08_einzelseite import SEITEN, vergleichsbild_als_png
from s19_dozenten_visualisierung import MODI_PRO_SEITE, standardmodus, erlaubter_modus
from s04_impuls import choose_dt
from s25_druckpunkt import druck_an_position, punkt_reihe  # DRUCKPUNKT_ERWEITERUNG_2026
# PUNKTGRAFIK_ERWEITERUNG_2026
from s03_randbedingungen import apply_bc

ROOT = Path(__file__).parent / 'webseite'
VERGLEICHS_HOEHEN = tuple(HOEHEN)


class Zustand:
    def __init__(self):
        self.lock = RLock()
        self.sims = {h: simulation(h) for h in VERGLEICHS_HOEHEN}
        self.histories = {h: [] for h in VERGLEICHS_HOEHEN}
        self.punkt_historien = {h: [] for h in VERGLEICHS_HOEHEN}
        self.punkt_x, self.punkt_y = 4.0, 0.8
        self.study = None
        self.caches = {}

    def _common_time(self):
        return min(sim.t for sim in self.sims.values())

    def _common_step(self):
        return min(sim.n for sim in self.sims.values())

    def set_druckpunkt(self, x, y):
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
                    self.punkt_historien[h].append(punkt_reihe(sim, x, y))
            return self.status()

    def status(self):
        with self.lock:
            werte = {f'{h:.1f}': messwerte(sim) for h, sim in self.sims.items()}
            historien = {f'{h:.1f}': self.histories[h][-220:] for h in VERGLEICHS_HOEHEN}
            return {
                'werte': werte,
                'punkt_position': {'x': self.punkt_x, 'y': self.punkt_y},
                'punkt_werte': {f'{h:.1f}': druck_an_position(sim, self.punkt_x, self.punkt_y)
                                for h, sim in self.sims.items()},
                'punkt_historien': {f'{h:.1f}': self.punkt_historien[h][-220:]
                                    for h in VERGLEICHS_HOEHEN},
                'historien': historien,
                'hoehen': list(VERGLEICHS_HOEHEN),
                't': float(self._common_time()),
                'zeit_schritte': int(self._common_step()),
            }

    def reset(self):
        with self.lock:
            self.sims = {h: simulation(h) for h in VERGLEICHS_HOEHEN}
            self.histories = {h: [] for h in VERGLEICHS_HOEHEN}
            self.punkt_historien = {h: [] for h in VERGLEICHS_HOEHEN}
            self.caches = {}
            return self.status()

    def step(self, count):
        """Zeigt tatsächlich denselben Zeitpunkt für alle Höhen (nicht dieselbe Schrittanzahl bei unterschiedlichem dt)."""
        if not 1 <= count <= 20:
            raise ValueError('Pro Anfrage höchstens 20 Zeitschritte.')
        with self.lock:
            for _ in range(count):
                # Eine sichere gemeinsame Schrittweite für alle drei unabhängigen Läufe.
                for sim in self.sims.values():
                    apply_bc(sim.u, sim.v, sim.g, sim.par)
                dt = 0.98 * min(choose_dt(sim.u,sim.v,sim.g,sim.par) for sim in self.sims.values())
                new_t = self._common_time() + dt
                for sim in self.sims.values():
                    sim.step(1, target=new_t)
                if max(sim.t for sim in self.sims.values()) - min(sim.t for sim in self.sims.values()) > 1e-8:
                    raise ArithmeticError('Die gemeinsamen Zeitschritte sind nicht synchron.')
            for h in VERGLEICHS_HOEHEN:
                self.histories[h].append(messwerte(self.sims[h]))
                self.punkt_historien[h].append(
                    punkt_reihe(self.sims[h], self.punkt_x, self.punkt_y)
                )
            self.caches = {}
            return self.status()

    def png(self, seite, modus=None):
        if modus is None:
            modus = standardmodus(seite)
        if not erlaubter_modus(seite, modus):
            raise ValueError('Diese Darstellungsart ist für dieses Diagramm nicht verfügbar.')
        with self.lock:
            key = (seite, modus) + tuple((h,self.sims[h].n,round(self.sims[h].t,7)) for h in VERGLEICHS_HOEHEN)
            if key not in self.caches:
                self.caches[key] = vergleichsbild_als_png(self.sims, seite, modus=modus)
            return self.caches[key]

    def new_study(self):
        """Genau 3 Höhen × 3 Zeiten; die Live-Simulation bleibt davon unabhängig."""
        with self.lock:
            if self.study and self.study['status'] == 'laeuft':
                raise ValueError('Die Zeit-Höhen-Studie läuft bereits.')
            cancel = Event()
            self.study = {
                'id': str(uuid.uuid4()),
                'status': 'laeuft',
                'fortschritt': 0.0,
                'nachricht': 'Start bei h = 0,5, t = 0',
                'ergebnisse': [],
                'zeitpunkte': [5, 10, 20],
                'hoehen': [0.5, 1.0, 1.5],
                'punkt': {'x': self.punkt_x, 'y': self.punkt_y},
                'aktuell_h': 0.5,
                'aktuell_t': 0.0,
                'start': time.monotonic(),
                'stop': cancel,
            }
            job = self.study

        def update(frac, msg, results, h, t):
            with self.lock:
                job['fortschritt'] = float(frac)
                job['nachricht'] = msg
                job['ergebnisse'] = results
                job['aktuell_h'] = float(h)
                job['aktuell_t'] = float(t)

        def worker():
            try:
                results = hoehen_zeitstudie(
                    fortschritt=update, abbruch=cancel,
                    druckpunkt=(job['punkt']['x'], job['punkt']['y'])
                )
                with self.lock:
                    job.update(
                        status='fertig',
                        fortschritt=1,
                        ergebnisse=results,
                        aktuell_h=None,
                        aktuell_t=None,
                        nachricht='Alle 9 Messpunkte vollständig berechnet.',
                    )
            except InterruptedError:
                with self.lock:
                    job.update(status='abgebrochen', nachricht='Berechnung abgebrochen. Zwischenergebnisse sind keine vollständige Studie.')
            except Exception as exc:
                with self.lock:
                    job.update(status='fehler', nachricht=f'Fehler: {exc}')

        Thread(target=worker, daemon=True).start()
        return {'id': job['id'], 'status': job['status']}

    def study_info(self):
        with self.lock:
            if not self.study:
                return {'status': 'nicht_gestartet', 'ergebnisse': []}
            s = self.study
            return {k: v for k, v in s.items() if k not in ('stop', 'start')} | {'laufzeit_s': time.monotonic() - s['start']}



def server_start(port=8765, h=None, browser=True):
    state = Zustand()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def send(self, data, kind='application/json; charset=utf-8', status=200):
            if not isinstance(data, bytes):
                if kind.startswith('application/json'):
                    data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode('utf-8')
                elif isinstance(data, str):
                    data = data.encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def data(self):
            length = int(self.headers.get('Content-Length', '0'))
            if length > 2048:
                raise ValueError('Anfrage zu groß.')
            return json.loads(self.rfile.read(length) or b'{}')

        def do_GET(self):
            path = urlparse(self.path).path
            try:
                if path == '/':
                    self.send((ROOT / 'startseite.html').read_bytes(), 'text/html; charset=utf-8')
                    return
                match = re.fullmatch(r'/seite/([1-6])', path)
                if match:
                    n = int(match[1])
                    title, desc, *_ = SEITEN[n]
                    html = (ROOT / 'einzelseite.html').read_text(encoding='utf-8')
                    modes = ''.join(f'<option value="{mode}">{label}</option>' for mode,label in MODI_PRO_SEITE[n])
                    for k, v in {'%%NUM%%': str(n), '%%TITEL%%': title, '%%BESCHREIBUNG%%': desc, '%%VISUALISIERUNGSOPTIONEN%%': modes}.items():
                        html = html.replace(k, v)
                    self.send(html, 'text/html; charset=utf-8')
                    return
                if path in ('/assets/stil.css', '/assets/steuerung.js'):
                    data = (ROOT / Path(path).name).read_bytes()
                    self.send(data, 'text/css; charset=utf-8' if path.endswith('css') else 'application/javascript; charset=utf-8')
                    return
                if path == '/api/status':
                    self.send(state.status())
                    return
                if path == '/api/hoehen/status':
                    self.send(state.study_info())
                    return
                match = re.fullmatch(r'/api/diagramm/([1-6])', path)
                if match:
                    opts=parse_qs(urlparse(self.path).query)
                    modus=opts.get('modus',[standardmodus(int(match[1]))])[0]
                    self.send(state.png(int(match[1]), modus), 'image/png')
                    return
                if path == '/api/hoehen/csv':
                    job = state.study_info()
                    if job['status'] != 'fertig':
                        self.send({'fehler': 'Die Höhenstudie ist noch nicht vollständig.'}, status=409)
                        return
                    f = StringIO()
                    results = job['ergebnisse']
                    writer = csv.DictWriter(f, fieldnames=list(results[0]), delimiter=';')
                    writer.writeheader()
                    writer.writerows(results)
                    self.send('\ufeff' + f.getvalue(), 'text/csv; charset=utf-8')
                    return
                self.send({'fehler': 'Nicht gefunden'}, status=404)
            except Exception as exc:
                self.send({'fehler': str(exc)}, status=500)

        def do_POST(self):
            try:
                payload = self.data()
                path = urlparse(self.path).path
                if path == '/api/druckpunkt':
                    self.send(state.set_druckpunkt(payload.get('x'), payload.get('y')))
                    return

                if path == '/api/step':
                    self.send(state.step(int(payload.get('schritte', 5))))
                    return
                if path == '/api/reset':
                    self.send(state.reset())
                    return
                if path == '/api/hoehen/start':
                    self.send(state.new_study())
                    return
                if path == '/api/hoehen/stop':
                    with state.lock:
                        if state.study and state.study['status'] == 'laeuft':
                            state.study['stop'].set()
                    self.send({'abbruch_angefordert': True})
                    return
                self.send({'fehler': 'Unbekannter Befehl'}, status=404)
            except (ValueError, TypeError) as exc:
                self.send({'fehler': str(exc)}, status=400)
            except Exception as exc:
                self.send({'fehler': str(exc)}, status=500)

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    print(f'Einfacher Euler+CG-Kanal: http://127.0.0.1:{port}/', flush=True)
    if browser:
        webbrowser.open(f'http://127.0.0.1:{port}/')
    try:
        server.serve_forever()
    finally:
        server.server_close()
