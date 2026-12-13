"""3 · Stromlinien aus den numerisch berechneten Geschwindigkeiten.

Die Startpunkte werden auch unmittelbar hinter der Stufe und in tatsächlich
berechneten Rückströmungszellen gesetzt. So können kleine Rezirkulationszonen
bei h = 0,5 sichtbar werden, ohne das CFD-Feld zu verändern.
"""
import numpy as np
from matplotlib.colors import ListedColormap
from diagramme_gemeinsam import channel
from s24_rueckstroemung import stromlinien_annotieren


def strom_startpunkte(sim, uc):
    """Gemeinsame, geometrieabhängige Stromlinien-Startpunkte aller Modi.

    Die Rückströmungs-Startpunkte kommen ausschließlich aus Fluidzellen mit
    negativem x-Geschwindigkeitswert. Sie erzeugen keine künstlichen Wirbel.
    """
    g, par = sim.g, sim.par
    punkte = []
    bereits = set()

    def hinzufuegen(x, y):
        # Alle Punkte landen exakt auf gültigen Zellmittelpunkten im Fluid.
        i = int(np.argmin(np.abs(g.x - x)))
        j = int(np.argmin(np.abs(g.y - y)))
        if g.fluid[j, i] and (j, i) not in bereits:
            punkte.append((float(g.x[i]), float(g.y[j])))
            bereits.add((j, i))

    # Einlauf-Startpunkte wie bisher.
    for y in np.linspace(par.h + 0.5 * g.dy,
                         par.ylength - 0.5 * g.dy, 17):
        hinzufuegen(g.x[min(1, g.nx - 1)], y)

    # Neu: kleine Stufe -> Startpunkte unmittelbar hinter der Stufenkante.
    # Ihre x- und y-Abstände wachsen mit der Stufenhöhe.
    for delta_x in (0.2, 0.5, 1.0, 1.6):
        for anteil_h in (0.2, 0.5, 0.8):
            hinzufuegen(par.x_step + delta_x * par.h,
                       max(g.dy / 2, anteil_h * par.h))

    # Neu: zusätzliche Startpunkte aus den *tatsächlich berechneten*
    # negativen u-Zellen (Rückströmung hinter der Stufe).
    x_gebiet = (g.x >= par.x_step) & (g.x <= par.x_step + 4.0 * par.h)
    y_gebiet = g.y <= min(par.ylength, par.h + 0.5)
    rueck = (g.fluid & x_gebiet[np.newaxis, :]
             & y_gebiet[:, np.newaxis]
             & (uc < -0.01 * par.U_ref))
    jj, ii = np.where(rueck)
    if len(ii):
        # Über die x-Ausdehnung verteilen statt nur die ersten Zellen zu nehmen.
        reihenfolge = np.lexsort((jj, ii))
        auswahl = np.linspace(0, len(reihenfolge) - 1,
                             min(12, len(reihenfolge)), dtype=int)
        for index in reihenfolge[auswahl]:
            hinzufuegen(g.x[ii[index]], g.y[jj[index]])

    # Weiter stromabwärts zur Orientierung einige Linien behalten.
    for y in np.linspace(0.25, min(1.45, par.ylength - 0.5*g.dy), 5):
        hinzufuegen(par.x_step + 1.5, y)

    return np.asarray(punkte, dtype=float).reshape(-1, 2)


def draw(ax, sim, f):
    g = sim.g
    ax.pcolormesh(
        g.xe, g.ye,
        np.ma.masked_where(~g.fluid, np.ones(g.fluid.shape)),
        cmap=ListedColormap(['#ecf7ff']), vmin=0, vmax=2,
        shading='flat',
    )
    uc = np.where(g.fluid, f['uc'], 0.0)
    vc = np.where(g.fluid, f['vc'], 0.0)
    seeds = strom_startpunkte(sim, uc)
    ax.streamplot(
        g.x, g.y, uc, vc, color='#135e9a', density=1.6,
        start_points=seeds, linewidth=0.8, arrowsize=0.8,
        minlength=0.015, maxlength=8,
    )
    channel(ax, sim, '3 · Stromlinien')
    stromlinien_annotieren(ax, sim, f)
    return None


if __name__ == '__main__':
    from einzeldiagramm import run
    run(draw)
