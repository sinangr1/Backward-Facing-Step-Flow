"""Ein einziger CFD-Weg: Euler für die Impulsgleichungen, CG für den Druck.

Start: python 00_pipeline.py
Drei Höhen: python 00_pipeline.py --hoehen-csv ergebnisse.csv --t 0.5
ParaView: python 00_pipeline.py --paraview --h 1 --t 5 --pv-frames 11
"""
import argparse,csv
from pathlib import Path
from s17_messwerte import hoehenstudie,hoehen_zeitstudie

def main():
    p=argparse.ArgumentParser(description='Rückwärtsgerichtete Stufe · Euler + CG')
    p.add_argument('--h',type=float,default=1.0,choices=[.5,1.,1.5])
    p.add_argument('--t',type=float,default=.5,help='Zielzeit bei CSV- und ParaView-Export')
    p.add_argument('--anschluss',type=int,default=8765)
    p.add_argument('--kein-browser',action='store_true')
    p.add_argument('--hoehen-csv',type=str)
    p.add_argument('--zeitmatrix-csv',type=str,help='9 Werte: h=0,5/1/1,5 und t=5/10/20')
    p.add_argument('--paraview',action='store_true')
    p.add_argument('--paraview-sync',action='store_true',help='Exakt dieselben h/t-Laeufe wie die Web-Zeit-Hoehen-Matrix als ParaView-Daten exportieren')
    p.add_argument('--pv-sync-ausgabe',default='paraview_pipeline_sync')
    p.add_argument('--pv-intervall',type=float,default=1.0,help='Abstand fuer echte CFD-Zustandsbilder, ohne Aenderung der Euler-Zeitintegration')
    p.add_argument('--pv-frames',type=int,default=11)
    p.add_argument('--pv-ausgabe',default='paraview_ausgabe')
    args=p.parse_args()
    if sum(bool(x) for x in [args.hoehen_csv,args.zeitmatrix_csv,args.paraview,args.paraview_sync])>1:p.error('Nur einen Exporttyp gleichzeitig wählen.')
    if args.zeitmatrix_csv:
        vals=hoehen_zeitstudie(fortschritt=lambda f,msg,*_:print(f'\r{f*100:.1f}% {msg}',end='',flush=True))
        path=Path(args.zeitmatrix_csv);path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(vals[0]),delimiter=';');w.writeheader();w.writerows(vals)
        print('\nZeit-Höhen-Matrix gespeichert:',path.resolve());return
    if args.hoehen_csv:
        vals=hoehenstudie(args.t,fortschritt=lambda f,msg,_:print(f'\r{f*100:.1f}% {msg}',end='',flush=True))
        path=Path(args.hoehen_csv);path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(vals[0]),delimiter=';');w.writeheader();w.writerows(vals)
        print('\nGespeichert:',path.resolve());return
    if args.paraview_sync:
        from s20_paraview_pipeline_sync import export_pipeline_synchron
        result=export_pipeline_synchron(args.pv_sync_ausgabe,intervall=args.pv_intervall,
                 progress=lambda h,t,i,phase:print(f'h={h:.1f} / t={t:.3f} / CFD-Aufnahme={i} ({phase})',flush=True))
        print('Web-identischer ParaView-Export:',result)
        return
    if args.paraview:
        from s13_paraview_export import export_paraview
        result=export_paraview(h=args.h,end_time=args.t,frames=args.pv_frames,
                               output=args.pv_ausgabe,
                               progress=lambda i,n,t,diag:print(f'{i}/{n} t={t:.4f} CG={diag["iterations"]} Residuum={diag["pressure_residual"]:.5g}',flush=True))
        print('ParaView-Daten:',result['output']);return
    from s18_web_einfach import server_start
    server_start(port=args.anschluss,h=args.h,browser=not args.kein_browser)

if __name__=='__main__':main()
