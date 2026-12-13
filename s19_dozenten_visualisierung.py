"""Didaktische Visualisierung der echten Euler+CG-Felder.

Übernommen sind die *Darstellungsprinzipien* aus den Kursbeispielen:
- plot_heat*.py: farbkodierte Werte (hier pcolormesh statt imshow, damit
  die reale rechteckige Kanalkoordinate und Stufenmaske erhalten bleiben).
- plot_contour*.py: contourf / contour mit Niveaulinien.
- plot_glyph*.py: quiver mit u/v und optionaler Geschwindigkeitsfarbe.
- plot_stream*.py: streamplot, optional mit gewählten Startpunkten.
Die Kursdateien sind KEINE Druck- oder Geschwindigkeitsdaten unserer Simulation.
"""
import numpy as np
from matplotlib.colors import Normalize, ListedColormap
from diagramme_gemeinsam import channel, meshplot, SPEED_LIMIT, PRESSURE_LIMIT, OMEGA_LIMIT
from s07_auswertung import fields
from s24_rueckstroemung import stromlinien_annotieren
from diagramm_01_geschwindigkeitsbetrag import draw as heat_geschwindigkeit
from diagramm_02_druckverteilung import draw as heat_druck
from diagramm_03_stromlinien import draw as strom_original, strom_startpunkte
from diagramm_04_wandschubspannung import draw as wand_original
from diagramm_05_wirbelstaerke import draw as heat_wirbel
from diagramm_06_druckverlauf import draw as druckprofil_original

MODI_PRO_SEITE = {
  1: [('heat', 'Heatmap'), ('heat_glyph', 'Heatmap + farbige Glyphen')],
  2: [('heat', 'Heatmap'), ('heat_kontur', 'Heatmap + Konturlinien'),
      ('kontur', 'Konturflächen + Konturlinien')],
  3: [('strom', 'Stromlinien'), ('strom_farbe', 'Farbige Stromlinien'),
      ('strom_start', 'Stromlinien mit Startpunkten'),
      ('strom_glyph', 'Stromlinien + farbige Glyphen'),
      ('glyph', 'Farbige Glyphen (Geschwindigkeitsvektoren)')],
  4: [('wand', 'Wandschubspannung (Wandlinien)')],
  5: [('heat', 'Heatmap'), ('heat_kontur', 'Heatmap + Konturlinien')],
  6: [('profil', 'Druckprofil (Liniengrafik)')],
}


def standardmodus(seite):
    return MODI_PRO_SEITE[seite][0][0]


def erlaubter_modus(seite, modus):
    return modus in {m for m, _ in MODI_PRO_SEITE[seite]}


def contour_grenzen(sims, seite):
    """Eine gemeinsame Niveauskala für alle drei Höhen statt je Höhe eigener Werte."""
    key = 'pressure' if seite == 2 else 'omega'
    lower, upper = PRESSURE_LIMIT if seite == 2 else OMEGA_LIMIT
    vals = []
    for sim in sims:
        data = fields(sim)[key]
        x = data[np.isfinite(data)]
        if x.size:
            vals.extend([float(np.min(x)), float(np.max(x))])
    if not vals:
        return None
    lo = max(lower, min(vals))
    hi = min(upper, max(vals))
    if hi - lo < 1e-7:
        return None
    return np.linspace(lo, hi, 9)


def _glyphen(ax, sim, f, stride_x=5, stride_y=2):
    """Farbiges quiver-Feld aus Zellmittelpunkt-u/v, keine rohen MAC-Kantenwerte."""
    g = sim.g
    sy, sx = slice(None, None, stride_y), slice(None, None, stride_x)
    mask = g.fluid[sy, sx]
    u = np.ma.masked_where(~mask, f['uc'][sy, sx])
    v = np.ma.masked_where(~mask, f['vc'][sy, sx])
    speed = np.ma.masked_where(~mask, np.hypot(u, v) / sim.par.U_ref)
    q = ax.quiver(g.x[sx], g.y[sy], u, v, speed,
                  cmap='turbo', norm=Normalize(*SPEED_LIMIT),
                  pivot='mid', scale=18, width=.0034, zorder=11,
                  headwidth=3.3, headlength=4.2)
    return q


def _strom(ax, sim, f, *, colored=False, show_seeds=False):
    g = sim.g
    ax.pcolormesh(g.xe, g.ye,
        np.ma.masked_where(~g.fluid, np.ones(g.fluid.shape)),
        cmap=ListedColormap(['#ecf7ff']), vmin=0, vmax=2, shading='flat')
    uc = np.where(g.fluid, f['uc'], 0.0)
    vc = np.where(g.fluid, f['vc'], 0.0)
    # Gleiche adaptive Startpunkte wie im Standard-Stromlinienmodus.
    # Auch Rückströmungszellen direkt hinter kleinen Stufen werden erfasst.
    start = strom_startpunkte(sim, uc)
    speed = np.hypot(uc, vc) / sim.par.U_ref
    kw = dict(density=1.4, start_points=start, linewidth=.85, arrowsize=.85,
              minlength=.015, maxlength=8)
    if colored:
        kw.update(color=speed, cmap='turbo', norm=Normalize(*SPEED_LIMIT))
    else:
        kw.update(color='#135e9a')
    ax.streamplot(g.x, g.y, uc, vc, **kw)
    if show_seeds:
        ax.scatter(start[:,0],start[:,1],color='#e8591f',s=13,zorder=14,
                   label='Startpunkte')
    channel(ax,sim,'3 · Stromlinien')
    stromlinien_annotieren(ax, sim, f)


def draw(ax, sim, seite, modus, levels=None):
    """Zeichnet Unterrichtstechniken ausschließlich aus berechneten Feldern."""
    if not erlaubter_modus(seite, modus):
        raise ValueError('Unbekannte Darstellungsart für diese Seite.')
    f = fields(sim)
    if seite == 1:
        m = heat_geschwindigkeit(ax,sim,f)
        if modus == 'heat_glyph':
            _glyphen(ax,sim,f)
        return m
    if seite in (2,5):
        field = f['pressure' if seite == 2 else 'omega']
        if seite == 2 and modus == 'kontur':
            # Unterricht contourf: die Treppengeometrie bleibt ausgeblendet.
            masked = np.ma.masked_invalid(field)
            m = ax.contourf(sim.g.x,sim.g.y,masked,levels=np.linspace(*PRESSURE_LIMIT,21),
                           cmap='coolwarm',norm=Normalize(*PRESSURE_LIMIT),extend='both')
            channel(ax,sim,'2 · Druckverteilung (Konturen)')
        else:
            m = heat_druck(ax,sim,f) if seite == 2 else heat_wirbel(ax,sim,f)
        if modus in ('heat_kontur','kontur') and levels is not None:
            ax.contour(sim.g.x,sim.g.y,np.ma.masked_invalid(field),
                       levels=levels,colors='#172a44',linewidths=.56,alpha=.86,zorder=9)
        return m
    if seite == 3:
        if modus == 'strom':
            return strom_original(ax,sim,f)
        if modus == 'glyph':
            g=sim.g
            ax.pcolormesh(g.xe,g.ye,np.ma.masked_where(~g.fluid,np.ones(g.fluid.shape)),
                          cmap=ListedColormap(['#ecf7ff']),vmin=0,vmax=2,shading='flat')
            _glyphen(ax,sim,f)
            channel(ax,sim,'3 · Geschwindigkeitsvektoren (Glyphen)')
            return None
        _strom(ax,sim,f,colored=modus=='strom_farbe',show_seeds=modus=='strom_start')
        if modus == 'strom_glyph':
            _glyphen(ax,sim,f)
        return None
    if seite == 4:
        return wand_original(ax,sim,f)
    if seite == 6:
        return druckprofil_original(ax,sim,f)
    raise ValueError('Diagrammnummer außerhalb des Bereichs 1–6.')
