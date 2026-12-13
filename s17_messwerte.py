"""Numerische Kennwerte einer einzigen Euler/CG-Strömung.

Die Werte werden direkt aus dem berechneten Druck- und Geschwindigkeitsfeld
entnommen. Die Vorlesungsfolien enthalten KEINE fertigen Ergebniszahlen.
"""
from dataclasses import replace
import time
import numpy as np
from s01_parameter import Parameter
from s06_simulation import Simulation
from s07_auswertung import fields,cell_velocity
from s24_rueckstroemung import analysiere_rueckstroemung
from s25_druckpunkt import druck_an_position

HOEHEN=(0.5,1.0,1.5)

def simulation(h=1.0,endzeit=500.0):
    par=replace(Parameter(),method='euler',pressure_method='cg',t_end=float(endzeit)).with_h(h)
    return Simulation(par)

def messwerte(sim):
    g=sim.g; feld=fields(sim); u,v=cell_velocity(sim)
    maske=g.fluid
    betrag=np.hypot(u,v)[maske]
    p=sim.p[maske]
    nach_stufe=g.x[np.newaxis,:]>=sim.par.x_step
    # Alle rückwärts gerichteten Zellgeschwindigkeiten hinter der Stufe.
    # Das ist NICHT gleichbedeutend mit der Fläche eines einzelnen Wirbels.
    rueck=(u<0)&maske&nach_stufe
    # Zusätzliche robuste Kennzahl: vernachlässigt sehr kleine negative Geschwindigkeiten.
    # Schwellenwert 1 % der Referenzgeschwindigkeit, KEIN willkürliches Wirbelmaß.
    rueck_deutlich=(u < -0.01*sim.par.U_ref)&maske&nach_stufe
    wirbel=np.abs(feld['omega'][maske])
    tau=feld['bottom_tau'][np.isfinite(feld['bottom_tau'])]
    d=sim.diagnostics()
    rueck_kennwerte = analysiere_rueckstroemung(sim, feld)

    # F und G sind die letzten vorläufigen Euler-Geschwindigkeiten
    # VOR der Druckkorrektur (auf den versetzten MAC-Gitterflächen).
    # Gemittelt werden nur die offenen Geschwindigkeitsflächen.
    # Bei t=0 wurde noch kein Euler-Schritt gerechnet -> kein Messwert.
    F=getattr(sim, 'F_last', None)
    G=getattr(sim, 'G_last', None)
    F_mittel=(float(np.mean(np.abs(F[g.u_open])))
              if F is not None and np.any(g.u_open) else None)
    G_mittel=(float(np.mean(np.abs(G[g.v_open])))
              if G is not None and np.any(g.v_open) else None)
    return {
      'h':float(sim.par.h),'t':float(sim.t),'zeitverfahren':'Euler','druckloeser':'CG',
      'zeit_schritte':int(sim.n),'mittlere_geschwindigkeit':float(betrag.mean()),
      'maximale_geschwindigkeit':float(betrag.max()),
      'mittlerer_betrag_F':F_mittel,'mittlerer_betrag_G':G_mittel,
      'mittlerer_druck':float(p.mean()),'min_druck':float(p.min()),'max_druck':float(p.max()),
      'druckspanne':float(np.ptp(p)),
      'rueckstroemungsflaeche':float(rueck.sum()*g.dx*g.dy),
      'deutliche_rueckstroemungsflaeche':float(rueck_deutlich.sum()*g.dx*g.dy),
      'maximale_wirbelstaerke':float(wirbel.max()),
      'rueckstroemungslaenge':rueck_kennwerte['rueckstroemungslaenge'],
      'wiederanlagerung_x':rueck_kennwerte['wiederanlagerung_x'],
      'wirbelzentrum_x':rueck_kennwerte['wirbelzentrum_x'],
      'wirbelzentrum_y':rueck_kennwerte['wirbelzentrum_y'],
      'mittlere_wandschubspannung':float(tau.mean()) if len(tau) else None,
      'offene_einlasshoehe':float(g.fluid[:,0].sum()*g.dy),
      'volumenstrom_einlass':float(d['q_in']),
      'volumenstrom_auslass':float(d['q_out']),
      'relative_massenbilanzabweichung':float(d['mass_error']),
      'maximale_divergenz':float(d['div_max']),
      # Ab dem ersten Euler-Schritt: Divergenz von F/G vor dem CG-Drucklöser.
      'maximale_divergenz_vor_cg':d['div_max_vor_cg'],
      'druckiterationen_letzter_schritt':int(d['iterations']),
      'druckiterationen_gesamt':int(d['iterations_total']),
      'druckresiduum':float(d['pressure_residual']),
      'nicht_konvergierte_druckschritte':int(d['pressure_failed_count']),
      'druck_schritte_gesamt':int(d['pressure_solve_count']),
      'letzter_druckschritt_konvergiert':bool(d['pressure_converged']),
      'alle_druckschritte_konvergiert':bool(d['pressure_failed_count']==0),
    }

def hoehenstudie(zeit=0.5,fortschritt=None,abbruch=None):
    """h=0,5/1,0/1,5: drei unabhängige Läufe ab t=0, Euler + CG."""
    if not np.isfinite(zeit) or not (0.05 <= zeit <= 500.0):
        raise ValueError('Zielzeit muss zwischen 0,05 und 500 liegen.')
    records=[]
    for idx,h in enumerate(HOEHEN):
        if abbruch is not None and abbruch.is_set(): raise InterruptedError('Abgebrochen.')
        sim=simulation(h,endzeit=zeit)
        started=time.perf_counter()
        while sim.t < zeit-1e-9:
            if abbruch is not None and abbruch.is_set(): raise InterruptedError('Abgebrochen.')
            sim.step(5,target=zeit)
            if fortschritt:
                fortschritt((idx+min(1.,sim.t/zeit))/3,
                           f'h={h:g}: t={sim.t:.3f}/{zeit:g}, {sim.n} Zeitschritte',list(records))
        result=messwerte(sim)
        result['rechenzeit_s']=time.perf_counter()-started
        result['abgeschlossen']=True
        records.append(result)
        if fortschritt: fortschritt((idx+1)/3,f'h={h:g} abgeschlossen',list(records))
    return records


# V11: Drei Stufenhöhen, drei festgelegte Simulationszeitpunkte.
# Pro Stufenhöhe wird nur EINE Euler+CG-Simulation gestartet.
# Die Messwerte werden exakt bei t = 5, 10 und 20 abgenommen.
ZEITPUNKTE=(5.0, 10.0, 20.0)

def hoehen_zeitstudie(fortschritt=None, abbruch=None, beobachter=None, druckpunkt=None):
    """Liefert neun numerisch berechnete Messwert-Schnappschüsse.

    Jede Stufenhöhe startet unabhängig mit den ursprünglichen Anfangswerten.
    Innerhalb der Höhe wird die Simulation zwischen den Messzeitpunkten
    fortgesetzt statt bei jedem t wieder bei t=0 zu starten.
    Das begrenzt unnötige Berechnungsarbeit und stellt identische Verfahren,
    Gitter und Drucktoleranz über alle neun Datenpunkte sicher.
    """
    records=[]
    max_t=ZEITPUNKTE[-1]
    for idx,h in enumerate(HOEHEN):
        if abbruch is not None and abbruch.is_set():
            raise InterruptedError('Berechnung abgebrochen.')
        sim=simulation(h,endzeit=max_t)
        start=time.perf_counter()
        # Derselbe Simulationslauf kann seine echten Zustände ohne weitere
        # Solver-Aufrufe an den ParaView-Exporter übergeben.
        if beobachter is not None:
            beobachter(sim, h, 'start')
        for ziel in ZEITPUNKTE:
            while sim.t < ziel-1e-9:
                if abbruch is not None and abbruch.is_set():
                    raise InterruptedError('Berechnung abgebrochen.')
                sim.step(5,target=ziel)
                if beobachter is not None:
                    beobachter(sim, h, 'zwischen')
                if fortschritt:
                    fortschritt((idx + min(1.0,sim.t/max_t))/len(HOEHEN),
                       f'h = {h:.1f}: t = {sim.t:.3f} / {ziel:g} · {sim.n} Zeitschritte',
                       list(records),h,float(sim.t))
            if beobachter is not None:
                beobachter(sim, h, 'messpunkt')
            werte=messwerte(sim)
            if druckpunkt is not None:
                messung = druck_an_position(sim, *druckpunkt)
                werte['druck_am_punkt'] = messung['p_star']
            werte['rechenzeit_s']=time.perf_counter()-start
            werte['abgeschlossen']=True
            records.append(werte)
            if fortschritt:
                fortschritt((idx + ziel/max_t)/len(HOEHEN),
                   f'h = {h:.1f}, t = {ziel:g}: Messwert gespeichert',
                   list(records),h,float(sim.t))
    assert len(records)==len(HOEHEN)*len(ZEITPUNKTE)
    return records
