"""Messgrößen für die Rezirkulationszone hinter einer rückwärtsgerichteten Stufe.

Nur Auswertung/Visualisierung vorhandener Euler+CG-Geschwindigkeiten.
Keine Änderung am numerischen Zeitschritt oder Drucklöser.

Rückströmungslänge L_r = x_r - x_step:
    x_r kommt aus der bestehenden Auswertung s07_auswertung.fields(),
    welche den Vorzeichenwechsel der unteren Wandschubspannung ermittelt.

Wirbelzentrum (x_c, y_c):
    Gitterbasierte Schätzung des Minimums der Stromfunktion ψ in der
    primären Rückströmungszone. ψ wird aus den MAC-u-Flüssen von der unteren
    Wand aus integriert. In einer inkompressiblen 2D-Strömung sind die
    Isolinien von ψ Stromlinien. Es handelt sich um eine diskrete Schätzung,
    nicht um einen analytisch exakten Wirbelmittelpunkt.

Wenn keine Wiederanlagerung erkannt wird, werden NULL-Werte geliefert.
"""
import numpy as np


def analysiere_rueckstroemung(sim, f):
    """Aus ``fields(sim)`` und ``sim.u`` die Primärwirbel-Kennwerte ableiten."""
    g, par = sim.g, sim.par
    leer = dict(rueckstroemungslaenge=None, wiederanlagerung_x=None,
                wirbelzentrum_x=None, wirbelzentrum_y=None)

    x_r = f.get('reattachment_x')
    if x_r is None or not np.isfinite(x_r):
        return leer
    x_r = float(x_r)
    if not (par.x_step + g.dx / 2 < x_r <= par.xlength):
        return leer

    # Rückströmung muss unmittelbar hinter der Stufe am unteren Wandbereich
    # vorhanden sein; sonst ist eine Nullstelle weiter hinten nicht eindeutig
    # als Wiederanlagerung des Primärwirbels interpretierbar.
    tau = f.get('bottom_tau')
    if tau is None:
        return leer
    tau = np.asarray(tau)
    nahe_stufe = ((g.x > par.x_step) & (g.x < x_r) &
                  np.isfinite(tau) & (tau < 0))
    if not np.any(nahe_stufe):
        return leer

    result = dict(leer)
    result['rueckstroemungslaenge'] = float(x_r - par.x_step)
    result['wiederanlagerung_x'] = x_r

    # ψ an den MAC-Gitterecken durch Integration der x-Geschwindigkeit.
    # Im hinteren Kanalabschnitt ist die untere Wand y=0; ψ=0 dort.
    # ``sim.u`` ist (ny,nx+1), daher die ψ-Werte auf (ny+1,nx+1).
    psi_ecken = np.vstack((
        np.zeros((1, g.nx + 1), dtype=float),
        np.cumsum(sim.u, axis=0) * g.dy,
    ))
    psi_zellmitte = 0.25 * (
        psi_ecken[:-1, :-1] + psi_ecken[1:, :-1] +
        psi_ecken[:-1, 1:] + psi_ecken[1:, 1:]
    )

    # Nur den Primärwirbel zwischen Stufenkante und Wiederanlagerung suchen.
    # Ein Minimum von ψ außerhalb dieses Gebietes wäre kein Primärwirbel.
    fenster = (
        g.fluid &
        (g.x[np.newaxis, :] > par.x_step) &
        (g.x[np.newaxis, :] < x_r) &
        (g.y[:, np.newaxis] < min(par.ylength - g.dy / 2,
                                par.h + 2 * g.dy))
    )
    if not np.any(fenster):
        return result
    kandidat = np.where(fenster, psi_zellmitte, np.inf)
    j, i = np.unravel_index(np.argmin(kandidat), kandidat.shape)
    # ψ<0 kennzeichnet die zur Wand-Streamfunktion ψ=0 rückläufige Blase.
    # Toleranz schützt vor Rundungsrauschen ohne physikalische Schwelle zu setzen.
    psi_toleranz = 1e-10 * max(float(par.U_ref * par.ylength), 1.0)
    if np.isfinite(kandidat[j, i]) and kandidat[j, i] < -psi_toleranz:
        result['wirbelzentrum_x'] = float(g.x[i])
        result['wirbelzentrum_y'] = float(g.y[j])
    return result


def stromlinien_annotieren(ax, sim, f):
    """Wiederanlagerung, L_r und geschätztes Wirbelzentrum einzeichnen."""
    messung = analysiere_rueckstroemung(sim, f)
    xr = messung['wiederanlagerung_x']
    if xr is None:
        return messung

    step = float(sim.par.x_step)
    laenge = messung['rueckstroemungslaenge']
    # Pfeil nur im hinteren Kanalabschnitt unterhalb des Wirbels.
    y_pfeil = max(0.032, 0.42 * sim.g.dy)
    ax.annotate('', xy=(xr, y_pfeil), xytext=(step, y_pfeil),
                arrowprops=dict(arrowstyle='<->', color='#d67a13', lw=2.1),
                zorder=19)
    ax.plot([xr, xr], [0, max(0.10, 1.15 * sim.g.dy)],
            ls='--', lw=1.0, color='#d67a13', zorder=18)
    ax.text((step + xr) / 2, y_pfeil + max(0.11, 1.18 * sim.g.dy),
            f'Lᵣ = {laenge:.2f}'.replace('.', ','), color='#a45d12',
            fontsize=9, fontweight='bold', ha='center', va='bottom', zorder=22,
            bbox=dict(boxstyle='round,pad=0.12', facecolor='white',
                      edgecolor='none', alpha=0.9))

    xc, yc = messung['wirbelzentrum_x'], messung['wirbelzentrum_y']
    if xc is not None and yc is not None:
        ax.plot(xc, yc, marker='o', markersize=8.0, markerfacecolor='#db3f3f',
                markeredgecolor='white', markeredgewidth=1.6, linestyle='None',
                zorder=24)
        ax.annotate('Wirbelzentrum', (xc, yc), xytext=(8, 12),
                    textcoords='offset points', fontsize=8.2,
                    color='#ae3030', fontweight='bold', zorder=25,
                    bbox=dict(boxstyle='round,pad=0.12', facecolor='white',
                              edgecolor='none', alpha=0.86))
    return messung
