"""Auswertung der CSV-Dateien aus s21_parameterstudie.py (ausgewählte PNG-Diagramme)."""
import argparse
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

METRIKEN = [
 ('wiederanlegelaenge','Wiederanlegelänge Lr'),
 ('rueckstroemungsflaeche','Rückströmungsfläche'),
 ('mittlere_geschwindigkeit','Mittlerer Geschwindigkeitsbetrag'),
 ('druckspanne','Druckspanne'),
 ('maximale_wirbelstaerke','Maximale Wirbelstärke'),
 ('rechenzeit_s','Kumulierte Laufzeit [s]'),
 ('druckiterationen_gesamt','Kumulierte CG-Iterationen'),
 ('relative_massenbilanzabweichung','Relative Massenbilanzabweichung'),
 ('maximale_divergenz','Maximale Divergenz'),
 ('nicht_konvergierte_druckschritte','Nicht konvergierte Druckschritte'),
]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv', nargs='+', type=Path)
    p.add_argument('--ausgabe', type=Path, default=Path('diagramme_parameterstudie'))
    p.add_argument('--zeit', type=float, help='Gemeinsamer Vergleichszeitpunkt; Standard: letzter gemeinsamer Zeitpunkt')
    a = p.parse_args()
    d = pd.concat([pd.read_csv(f, sep=';', encoding='utf-8-sig') for f in a.csv], ignore_index=True)
    if d.studie.nunique()!=1 or d.h.nunique()!=1:
        p.error('Nur eine Studienart und eine Stufenhöhe pro Auswertung verwenden.')
    grid = d.studie.iloc[0]=='gitter'
    zeitstudie = d.studie.iloc[0]=='zeitschritt'
    if zeitstudie and (d.Re.nunique()!=1 or 'tau' not in d):
        p.error('Zeitschrittstudie benötigt konstantes Re und tau-Spalte.')
    if grid and d.Re.nunique()!=1 or not grid and len(d[['imax','jmax']].drop_duplicates())!=1:
        p.error('Re bzw. Gitter muss konstant bleiben.')
    if not grid and not zeitstudie:
        d = d[d.Re.isin([10,100,200])].copy()
        if set(d.Re) != {10,100,200}: p.error('Re = 10, 100 und 200 erforderlich.')
    keys=['imax','jmax','Re','t'] + (['tau'] if zeitstudie else [])
    if d.duplicated(keys).any():
        p.error('Doppelte Messpunkte: nur eine CSV pro Fall verwenden.')
    d['fall'] = d.apply(lambda r: f'{int(r.imax)} × {int(r.jmax)}' if grid else (f'τ = {r.tau:g}' if zeitstudie else f'Re = {r.Re:g}'), axis=1)
    x='dx' if grid else ('tau' if zeitstudie else 'Re')
    groups=list(d.sort_values(x, ascending=not (grid or zeitstudie)).groupby('fall',sort=False))
    common=set.intersection(*(set(g.t) for _,g in groups))
    if not common: p.error('Keine gemeinsamen Messzeitpunkte.')
    t=max(common) if a.zeit is None else a.zeit
    if t not in common: p.error(f'Zeitpunkt nicht gemeinsam vorhanden: {sorted(common)}')
    end=d[d.t==t].sort_values(x,ascending=not (grid or zeitstudie))
    if a.ausgabe.exists() and any(a.ausgabe.iterdir()): p.error('Ausgabeordner nicht leer; neuen Ordner wählen.')
    a.ausgabe.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.size':11,'axes.grid':True,'grid.alpha':.25,'figure.figsize':(7.4,4.5)})
    def save(fig,name):
        fig.tight_layout()
        fig.savefig(a.ausgabe/f'{name}.png',dpi=300,bbox_inches='tight')
        plt.close(fig)
    zeit_ids = set() if grid else {1}
    vergleich_ids = {1,2,5,6} if grid else ({1,6} if zeitstudie else {1,2,4})
    for i,(col,label) in enumerate(METRIKEN,1):
        if col not in d: continue
        d[col]=pd.to_numeric(d[col],errors='coerce')
        if i in zeit_ids:
            fig,ax=plt.subplots()
            for name,g in groups:
                g=g.sort_values('t'); ax.plot(g.t,pd.to_numeric(g[col],errors='coerce'),'-o',label=name)
            ax.set(xlabel='Simulationszeit t',ylabel=label,title=f'{label} – zeitlicher Verlauf'); ax.legend()
            save(fig,f'{i:02d}_{col}_zeit')
        if i in vergleich_ids:
            fig,ax=plt.subplots()
            ax.plot(end[x],pd.to_numeric(end[col],errors='coerce'),'-o')
            ax.set(xlabel='Gitterweite Δx' if grid else ('Sicherheitsfaktor τ' if zeitstudie else 'Reynolds-Zahl Re'),ylabel=label,title=f'{label} bei t = {t:g}')
            if grid or zeitstudie: ax.invert_xaxis()
            save(fig,f'{i:02d}_{col}_vergleich')
    end.to_csv(a.ausgabe/'vergleich.csv',sep=';',index=False)
    if grid or zeitstudie:
        rows=[]
        for (_,coarse),(_,fine) in zip(end.iloc[:-1].iterrows(),end.iloc[1:].iterrows()):
            for col,label in METRIKEN:
                if col not in end: continue
                u,v=pd.to_numeric(coarse[col],errors='coerce'),pd.to_numeric(fine[col],errors='coerce')
                rows.append({'grob':coarse.fall,'fein':fine.fall,'groesse':label,'absolut':abs(u-v),'relativ_prozent':100*abs(u-v)/abs(v) if pd.notna(v) and v!=0 else float('nan')})
        pd.DataFrame(rows).to_csv(a.ausgabe/('zeitschrittdifferenzen.csv' if zeitstudie else 'gitterdifferenzen.csv'),sep=';',index=False)
    print(f'Auswertung bei t={t:g}: {len(groups)} Fälle. Ausgabe: {a.ausgabe}')
    if (d.nicht_konvergierte_druckschritte>0).any(): print('WARNUNG: Nicht alle Druckschritte konvergiert.')

if __name__=='__main__': main()
