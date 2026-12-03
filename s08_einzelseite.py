"""Zeichnet sechs Diagramme, erzeugt PNG-Ausgaben und bietet eine interaktive Matplotlib-Ansicht.

V12:
- Die Weboberfläche zeigt auf jeder Diagrammseite drei feste Stufenhöhen
  gleichzeitig: h = 0,5 / 1,0 / 1,5.
- Dafür gibt es zusätzlich eine zusammengesetzte PNG-Ausgabe mit drei Spalten.
"""
from io import BytesIO
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize

from s07_auswertung import fields
from s19_dozenten_visualisierung import draw as zeichne_unterricht, contour_grenzen, standardmodus, erlaubter_modus
from diagramme_gemeinsam import SPEED_LIMIT, PRESSURE_LIMIT, TAU_LIMIT, OMEGA_LIMIT
from diagramm_01_geschwindigkeitsbetrag import draw as zeichne_geschwindigkeit
from diagramm_02_druckverteilung import draw as zeichne_druck
from diagramm_03_stromlinien import draw as zeichne_stromlinien
from diagramm_04_wandschubspannung import draw as zeichne_wandschubspannung
from diagramm_05_wirbelstaerke import draw as zeichne_wirbelstaerke
from diagramm_06_druckverlauf import draw as zeichne_druckverlauf

SEITEN = {
    1: ('Geschwindigkeitsbetrag', 'Zeigt Bereiche mit hoher und niedriger Strömungsgeschwindigkeit.', zeichne_geschwindigkeit),
    2: ('Druckverteilung', 'Zeigt die räumliche Druckverteilung im Kanal.', zeichne_druck),
    3: ('Stromlinien', 'Zeigt die Strömungsrichtung und die Rückströmungszone.', zeichne_stromlinien),
    4: ('Wandschubspannung', 'Zeigt die Schubspannung an den Kanalwänden.', zeichne_wandschubspannung),
    5: ('Wirbelstärke', 'Zeigt, wo sich die Strömung stark dreht.', zeichne_wirbelstaerke),
    6: ('Druckverlauf', 'Zeigt den Druck entlang einer horizontalen Linie.', zeichne_druckverlauf),
}
FARBSKALEN = {
    1: ('turbo', SPEED_LIMIT, '|u| / U_ref'),
    2: ('coolwarm', PRESSURE_LIMIT, 'p / (ρ U_ref²)'),
    4: ('coolwarm', TAU_LIMIT, 'τ_w'),
    5: ('RdBu_r', OMEGA_LIMIT, 'ω_z · L_ref / U_ref'),
}
VERFAHREN_NAME = {'euler': 'Euler + CG'}
VERGLEICHS_HOEHEN = (0.5, 1.0, 1.5)


def diagramm_zeichnen(achse, simulation, seitennummer):
    if seitennummer not in SEITEN:
        raise ValueError('Die Diagrammnummer muss zwischen 1 und 6 liegen.')
    achse.clear()
    return SEITEN[seitennummer][2](achse, simulation, fields(simulation))


def farbskala_anlegen(figur, achse, seitennummer):
    if seitennummer not in FARBSKALEN:
        return None
    cmap, grenzen, etiket = FARBSKALEN[seitennummer]
    cb = figur.colorbar(
        ScalarMappable(norm=Normalize(*grenzen), cmap=cmap),
        ax=achse,
        shrink=.66,
        pad=.02,
        aspect=22,
    )
    cb.set_label(etiket, fontsize=9)
    return cb



def status_text(sim):
    d = sim.diagnostics()
    return (
        f'Verfahren: Euler + CG  ·  h={sim.par.h:.2f}  ·  '
        f't={sim.t:.3f}  ·  Schritt={sim.n}  ·  Re={sim.par.Re:g}\n'
        f'Massenbilanzabweichung={d["mass_error"]:.2e}  ·  Druckresiduum={d["pressure_residual"]:.2e}'
    )



def bild_als_png(sim, seitennummer):
    fig = Figure(figsize=(12.1, 4.6), dpi=108, facecolor='white')
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    fig.subplots_adjust(left=.07, right=.91, bottom=.23, top=.73)
    diagramm_zeichnen(ax, sim, seitennummer)
    farbskala_anlegen(fig, ax, seitennummer)
    fig.suptitle(
        f'{seitennummer}. {SEITEN[seitennummer][0]} · Euler + CG',
        fontsize=15,
        fontweight='bold',
        y=.97,
    )
    fig.text(.07, .055, status_text(sim), fontsize=9, color='#334155', linespacing=1.6)
    buf = BytesIO()
    fig.savefig(buf, format='png', facecolor='white')
    return buf.getvalue()



def vergleichsbild_als_png(simulationen, seitennummer, modus=None):
    """Erzeugt eine gemeinsame Grafik mit drei festen Stufenhöhen.

    `simulationen` kann ein Dict {h: sim} oder eine Liste/Tupel von Simulationen sein.
    """
    if isinstance(simulationen, dict):
        sims = [simulationen[h] for h in VERGLEICHS_HOEHEN]
    else:
        sims = list(simulationen)
        sims.sort(key=lambda s: s.par.h)

    titel = SEITEN[seitennummer][0]
    if modus is None: modus=standardmodus(seitennummer)
    if not erlaubter_modus(seitennummer,modus): raise ValueError('Ungültige Darstellungsart.')
    levels = contour_grenzen(sims,seitennummer) if seitennummer in (2,5) else None
    fig = Figure(figsize=(16.2, 6.1), dpi=108, facecolor='white')
    FigureCanvasAgg(fig)
    axes = fig.subplots(1, 3)
    fig.subplots_adjust(left=.045, right=.985, bottom=.16, top=.82, wspace=.28)

    for ax, sim in zip(axes, sims):
        zeichne_unterricht(ax, sim, seitennummer, modus, levels)
        if seitennummer in FARBSKALEN or (seitennummer == 3 and modus in ("strom_farbe", "glyph")):
            if seitennummer == 3:
                cb = fig.colorbar(ScalarMappable(norm=Normalize(*SPEED_LIMIT), cmap="turbo"),
                    ax=ax, shrink=.66, pad=.02, aspect=22)
                cb.set_label("|u| / U_ref", fontsize=9)
            else:
                farbskala_anlegen(fig, ax, seitennummer)
        ax.set_title(f'h = {sim.par.h:.1f}', fontsize=11, fontweight='bold', pad=16)
        ax.tick_params(labelsize=8)

    fig.suptitle(
        f'{seitennummer}. {titel} · Euler + CG · h = 0,5 / 1,0 / 1,5',
        fontsize=16,
        fontweight='bold',
        y=.96,
    )

    left = 0.045
    step = 0.318
    for index, sim in enumerate(sims):
        fig.text(left + index * step, 0.055, status_text(sim), fontsize=8.5, color='#334155', linespacing=1.5)

    buf = BytesIO()
    fig.savefig(buf, format='png', facecolor='white')
    return buf.getvalue()
