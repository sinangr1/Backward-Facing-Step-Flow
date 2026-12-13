"""Live-Punktsonde für die bestehenden Euler+CG-Felder.

Misst nur an der jeweils nächstgelegenen Gitterzelle. Keine zusätzliche
Druckberechnung, kein neuer CFD-Zeitschritt. Hindernis -> null-Werte.
"""
import numpy as np
from s07_auswertung import fields
from s05_druck import divergence


def _endlich_oder_none(value):
    if value is None:
        return None
    value = float(value)
    return value if np.isfinite(value) else None


def druck_an_position(sim, x, y):
    """Aktuelle lokale Feldwerte; 'p' unnormiert, 'p_star' dimensionslos.

    Die übrigen Feldwerte sind dimensionslos wie in der CFD-Visualisierung:
      u,v,F,G und speed / U_ref; omega * L_ref / U_ref.
    Die Divergenzen sind dimensionsbehaftete direkte Differenzen (wie im Solver).
    """
    g, par = sim.g, sim.par
    x, y = float(x), float(y)
    if not np.isfinite([x, y]).all():
        raise ValueError('x und y müssen endlich sein.')
    if not (0.0 <= x <= par.xlength and 0.0 <= y <= par.ylength):
        raise ValueError(f'Position außerhalb des Kanals: 0 ≤ x ≤ {par.xlength:g}, 0 ≤ y ≤ {par.ylength:g}.')

    i = int(np.argmin(np.abs(g.x - x)))
    j = int(np.argmin(np.abs(g.y - y)))
    result = {
        'x': float(g.x[i]), 'y': float(g.y[j]), 't': float(sim.t),
        'status': 'ok' if bool(g.fluid[j, i]) else 'hindernis',
        'p': None, 'p_star': None,
        'u': None, 'v': None, 'speed': None, 'omega': None,
        'F': None, 'G': None,
        'div_vor_cg': None, 'div_nach_korrektur': None,
    }
    if result['status'] != 'ok':
        return result

    feld = fields(sim)
    result['p'] = _endlich_oder_none(sim.p[j, i])
    result['p_star'] = _endlich_oder_none(
        sim.p[j, i] / (par.rho * par.U_ref**2)
    )
    result['u'] = _endlich_oder_none(feld['uc'][j, i] / par.U_ref)
    result['v'] = _endlich_oder_none(feld['vc'][j, i] / par.U_ref)
    result['speed'] = _endlich_oder_none(feld['speed'][j, i])
    result['omega'] = _endlich_oder_none(feld['omega'][j, i])

    # Vorläufige Euler-Geschwindigkeiten: Staggered-MAC-Kanten -> Zellmitte.
    F = getattr(sim, 'F_last', None)
    G = getattr(sim, 'G_last', None)
    if F is not None and G is not None:
        result['F'] = _endlich_oder_none(0.5 * (F[j, i] + F[j, i+1]) / par.U_ref)
        result['G'] = _endlich_oder_none(0.5 * (G[j, i] + G[j+1, i]) / par.U_ref)
        result['div_vor_cg'] = _endlich_oder_none(divergence(F, G, g)[j, i])

    result['div_nach_korrektur'] = _endlich_oder_none(
        divergence(sim.u, sim.v, g)[j, i]
    )
    return result


def punkt_reihe(sim, x, y):
    """Eine Zeitreihenprobe; 'p' bleibt kompatibel mit alter Druckpunkt-Kurve."""
    punkt = druck_an_position(sim, x, y)
    return {
        't': punkt['t'],
        'p': punkt['p_star'],  # Historie: p war bereits normierter Druck!
        'u': punkt['u'], 'v': punkt['v'], 'speed': punkt['speed'],
        'omega': punkt['omega'], 'F': punkt['F'], 'G': punkt['G'],
        'div_vor_cg': punkt['div_vor_cg'],
        'div_nach_korrektur': punkt['div_nach_korrektur'],
    }
