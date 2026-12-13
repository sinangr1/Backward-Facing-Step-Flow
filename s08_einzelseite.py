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
    """Drei große Vergleichsdiagramme mit gemeinsamer Farbskala."""

    if isinstance(simulationen, dict):
        sims = [simulationen[h] for h in VERGLEICHS_HOEHEN]
    else:
        sims = sorted(simulationen, key=lambda s: s.par.h)

    titel = SEITEN[seitennummer][0]

    if modus is None:
        modus = standardmodus(seitennummer)

    if not erlaubter_modus(seitennummer, modus):
        raise ValueError("Ungültige Darstellungsart.")

    levels = (
        contour_grenzen(sims, seitennummer)
        if seitennummer in (2, 5)
        else None
    )

    # Büyük görsel: 3 satır, 1 sütun.
    fig = Figure(figsize=(14, 11), dpi=150, facecolor="white")
    FigureCanvasAgg(fig)

    axes = fig.subplots(3, 1, sharex=True)
    fig.subplots_adjust(
        left=0.08,
        right=0.87,
        bottom=0.08,
        top=0.88,
        hspace=0.48,
    )

    for index, (ax, sim) in enumerate(zip(axes, sims)):
        zeichne_unterricht(
            ax, sim, seitennummer, modus, levels
        )

        panel_title = (
            f"({'abc'[index]})  h = {sim.par.h:.1f}"
            f"   ·   t = {sim.t:.2f}"
        )

        if seitennummer == 6:
            panel_title += f"   ·   y = {fields(sim)['yline']:.2f}"

        # Eski ortalanmış başlığı kaldır.
        ax.set_title("")
        ax.set_title(
            panel_title,
            loc="left",
            fontsize=16,
            fontweight="bold",
            pad=10,
        )

        ax.tick_params(axis="both", labelsize=12)
        ax.xaxis.label.set_size(14)
        ax.yaxis.label.set_size(14)

        if index < 2:
            ax.set_xlabel("")

    # Üç panel için tek ortak renk çubuğu.
    farbinfo = FARBSKALEN.get(seitennummer)

    if seitennummer == 3 and modus in (
        "strom_farbe", "strom_glyph", "glyph"
    ):
        farbinfo = ("turbo", SPEED_LIMIT, "|u| / U_ref")

    if farbinfo is not None:
        cmap, grenzen, label = farbinfo
        colorbar_ax = fig.add_axes([0.91, 0.18, 0.018, 0.60])

        cb = fig.colorbar(
            ScalarMappable(
                norm=Normalize(*grenzen),
                cmap=cmap,
            ),
            cax=colorbar_ax,
        )
        cb.set_label(label, fontsize=14, labelpad=12)
        cb.ax.tick_params(labelsize=12)

    fig.suptitle(
        titel,
        fontsize=23,
        fontweight="bold",
        y=0.97,
    )

    fig.text(
        0.5, 0.925,
        f"Einfluss der Stufenhöhe · "
        f"Re = {sims[0].par.Re:g} · Euler + CG",
        ha="center",
        fontsize=13,
        color="#475569",
    )

    buf = BytesIO()
    fig.savefig(
        buf,
        format="png",
        facecolor="white",
        bbox_inches="tight",
        pad_inches=0.15,
    )
    return buf.getvalue()