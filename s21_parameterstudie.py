"""Unabhängige Gitter- und Reynolds-Studien mit Euler + CG."""
import argparse
import csv
import time
from pathlib import Path
from dataclasses import replace
import numpy as np
from s01_parameter import Parameter
from s06_simulation import Simulation
from s07_auswertung import fields
from s17_messwerte import messwerte


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--studie', choices=['gitter', 'reynolds', 'zeitschritt'], default='gitter')
    parser.add_argument('--zeiten', nargs='+', type=float, default=[5, 10, 20])
    parser.add_argument('--gitter', nargs=2, type=int, default=[100, 20])
    parser.add_argument('--nur-feingitter', action='store_true',
                        help='Nur das Gitter 400x80 bei Re=100 berechnen.')
    parser.add_argument('--eps', type=float, default=1e-3)
    parser.add_argument('--itermax', type=int, default=500)
    parser.add_argument('--tau', nargs='+', type=float, default=[0.5, 0.25, 0.125])
    parser.add_argument('--dt', type=float, default=0.05)
    parser.add_argument('--ausgabe', type=Path, default=Path('parameterstudien'))
    args = parser.parse_args()
    zeiten = sorted(set(args.zeiten))
    if not all(np.isfinite(t) and t > 0 for t in zeiten):
        parser.error('Zeiten müssen positiv und endlich sein.')
    if not (np.isfinite(args.eps) and args.eps > 0 and args.itermax > 0 and np.isfinite(args.dt) and args.dt > 0):
        parser.error('Ungültige Solverparameter.')
    if args.nur_feingitter and args.studie != 'gitter':
        parser.error('--nur-feingitter ist nur für die Gitterstudie verfügbar.')
    if args.studie == 'gitter':
        faelle = ([(400, 80, 100)] if args.nur_feingitter else
                  [(50, 10, 100), (100, 20, 100), (200, 40, 100), (400, 80, 100)])
    else:
        faelle = [(args.gitter[0], args.gitter[1], re) for re in (10, 50, 100, 200, 400)]
    if args.studie == 'zeitschritt':
        if not all(np.isfinite(t) and 0 < t <= 1 for t in args.tau):
            parser.error('Tau muss in (0, 1] liegen.')
        faelle = [(args.gitter[0], args.gitter[1], 100, tau) for tau in sorted(set(args.tau), reverse=True)]
    else:
        faelle = [(*fall, Parameter().tau) for fall in faelle]
    args.ausgabe.mkdir(parents=True, exist_ok=True)
    path = args.ausgabe / f'{args.studie}_vergleich.csv'
    # Nicht versehentlich frühere Ergebnisse überschreiben.
    with path.open('x', encoding='utf-8', newline='') as fh:
        writer = None
        for nx, ny, re, tau in faelle:
            par = replace(Parameter(), imax=nx, jmax=ny, Re=re, h=1.0,
                          t_end=zeiten[-1], eps=args.eps, itermax=args.itermax, dt=args.dt, tau=tau)
            start = time.perf_counter()
            sim = Simulation(par)
            laufzeit = time.perf_counter() - start
            print(f'\nGitter {nx}x{ny}, Re={re}, tau={tau}', flush=True)
            for ziel in zeiten:
                start = time.perf_counter()
                while sim.t < ziel - 1e-9:
                    sim.step(5, target=ziel)
                laufzeit += time.perf_counter() - start
                werte = messwerte(sim)
                feld = fields(sim)
                xr = feld['reattachment_x']
                lr = None if xr is None else xr - par.x_step
                negativ = bool(np.any(feld['bottom_tau'] < 0))
                status = 'gefunden' if xr is not None else ('kein_Nulldurchgang' if negativ else 'keine_negative_Wandschubspannung')
                werte.update(studie=args.studie, imax=nx, jmax=ny, Re=re,
                             dx=par.dx, dy=par.dy, nu=par.nu,
                             fluidzellen=int(sim.g.fluid.sum()), eps=par.eps,
                             itermax=par.itermax, dt_max=par.dt, tau=par.tau, dt_mittel=sim.t/sim.n,
                             wiederanlegepunkt=xr, wiederanlegelaenge=lr,
                             wiederanlegelaenge_normiert=None if lr is None else lr/par.h,
                             wiederanlegung_status=status, rechenzeit_s=laufzeit)
                if writer is None:
                    writer = csv.DictWriter(fh, fieldnames=list(werte), delimiter=';')
                    writer.writeheader()
                writer.writerow(werte)
                fh.flush()
                print(f't={sim.t:g}, Schritte={sim.n}, Lr={lr}, '
                      f'CG-Fehlschritte={werte["nicht_konvergierte_druckschritte"]}, '
                      f'Laufzeit={laufzeit:.2f}s', flush=True)
    print(f'CSV: {path}')


if __name__ == '__main__':
    main()
