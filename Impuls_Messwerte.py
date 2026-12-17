# -*- coding: utf-8 -*-
"""Backward-Facing-Step-Flow: Impulsterme in allen sechs Webansichten.

Im Projektordner (neben 00_pipeline.py) ausführen:
    python Impuls_Messwerte.py --check
    python Impuls_Messwerte.py
    python Impuls_Messwerte.py --test
    python Impuls_Messwerte.py --restore
Der lokale Server muss beim Ändern der Dateien beendet sein.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import os
import shutil
import tempfile

FILES = ('s04_impuls.py', 's06_simulation.py', 's17_messwerte.py',
         's25_druckpunkt.py', 'webseite/steuerung.js')
MARK = 'BFS_IMPULS_TERME_V1'
BACKUP = '.bfs_impuls_v1_backup'

# Preserve the original staggered-grid operator and its two return values.
# Capture the actual arrays used in the current Euler update, before CG.
CAPTURE = '''    # BFS_IMPULS_TERME_V1: nur die inneren MAC-Flächen mit Impulsgleichung.
    if diagnostic_terms is not None:
        diagnostic_terms.update(
            c_u=adv_u, c_v=adv_v,
            d_u=par.nu * lap_u, d_v=par.nu * lap_v,
            r_u=du[:, 1:-1], r_v=dv[1:-1, :])
    return du, dv'''

HELPERS = '''
# Die Einlass- und Auslasswerte von u sind Randvorgaben, keine Impulsgleichungen.
IMPULS_KEYS = ('c_u', 'c_v', 'd_u', 'd_v', 'r_u', 'r_v')


def _impuls_masks(g):
    return {'u': g.u_open[:, 1:-1], 'v': g.v_open[1:-1, :]}


def impuls_mittel(sim):
    """Pro Komponente der Mittelwert des Betrags auf offenen inneren Flächen."""
    terms = getattr(sim, 'impuls_last', None)
    masks = _impuls_masks(sim.g)
    result = {'impuls_t_start': getattr(sim, 'impuls_t_start', None)}
    for key in IMPULS_KEYS:
        mask = masks[key[-1]]
        data = terms[key][mask] if terms is not None else None
        result['mean_abs_' + key] = (float(np.mean(np.abs(data)))
                                      if data is not None and data.size else None)
    return result


def impuls_punkt(sim, j, i):
    """Vorzeichenbehaftete Punktwerte im Fluid, je Richtung gleiche Stützstellen.

    Nur die angrenzenden Flächen mit berechneter Impulsgleichung zählen.
    An Wänden wird einseitig ausgewertet, fehlende Werte bleiben None.
    """
    result = dict.fromkeys(IMPULS_KEYS)
    terms = getattr(sim, 'impuls_last', None)
    if terms is None or not sim.g.fluid[j, i]:
        return result
    masks = _impuls_masks(sim.g)
    for axis, candidates in (('u', ((j, i-1), (j, i))),
                             ('v', ((j-1, i), (j, i)))):
        mask = masks[axis]
        points = [(r, c) for r, c in candidates
                  if 0 <= r < mask.shape[0] and 0 <= c < mask.shape[1] and mask[r, c]]
        if not points:
            continue
        for prefix in ('c_', 'd_', 'r_'):
            key = prefix + axis
            result[key] = float(sum(terms[key][r, c] for r, c in points) / len(points))
    return result
'''

JS = r"""
// BFS_IMPULS_TERME_V1. C ist der Transportterm ohne vorangestelltes Minus.
const impulsDefs = [
  ['c_u', 'Konvektionsterm', 'Cᵤ', 'x'],
  ['c_v', 'Konvektionsterm', 'Cᵥ', 'y'],
  ['d_u', 'Diffusionsterm', 'Dᵤ', 'x'],
  ['d_v', 'Diffusionsterm', 'Dᵥ', 'y'],
  ['r_u', 'Rechte Seite', 'Rᵤ', 'x'],
  ['r_v', 'Rechte Seite', 'Rᵥ', 'y']
];
const impulsLocal = impulsDefs.map(([key, label, sym, axis]) =>
  [label + ' ' + sym + ' (' + axis + ')', key]);
const impulsMean = impulsDefs.map(([key, label, sym, axis]) =>
  [label + ' (' + axis + ') · Mittel |' + sym + '|', 'mean_abs_' + key]);
const impulsStudy = impulsLocal.map(([label,key]) => [label, 'probe_' + key]);
const impulsKeys = new Set([...impulsLocal,...impulsMean,...impulsStudy].map(row => row[1]));
function impulsFormat(n) {
  if (n == null || !Number.isFinite(n)) return '–';
  if (n !== 0 && (Math.abs(n) < 1e-5 || Math.abs(n) >= 1e5))
    return n.toExponential(3).replace('.', ',');
  return fmt(n, 7);
}
function impulsOptions(select, group, rows) {
  if (!select || !rows.length) return;
  const opt = document.createElement('optgroup');
  opt.label = group;
  for (const [title, key] of rows) opt.appendChild(new Option(title, key));
  select.appendChild(opt);
}
function impulsInfo(target, text) {
  const el = q(target);
  if (!el) return;
  const note = document.createElement('p');
  note.className = 'note';
  note.textContent = text;
  el.insertAdjacentElement('afterend', note);
}
"""
INIT = """impulsOptions(q('metric'), 'Impulsgleichungen · Feldmittel', impulsMean);
impulsOptions(q('height-metric'), 'Impulsgleichungen · Feldmittel', impulsMean);
impulsOptions(q('height-metric'), 'Impulsgleichungen · Studienpunkt', impulsStudy);
impulsInfo('stats', 'Impulsgleichungen vor der Druckkorrektur: Rᵤ = Dᵤ − Cᵤ und Rᵥ = Dᵥ − Cᵥ. Die Karten zeigen Mittelwerte der Beträge auf offenen inneren Gitterflächen. Die Terme stammen vom Beginn des letzten Euler-Schritts zum angezeigten Zeitpunkt. Bei t = 0 liegt noch kein Schritt vor.');
impulsInfo('punkt-hinweis', 'C, D und R sind lokale Werte mit Vorzeichen aus dem letzten Euler-Schritt. Je Richtung zählen nur benachbarte offene Innenflächen. An einer Wand ist die Auswertung gegebenenfalls einseitig. Ein Strich bedeutet, dass kein Wert vorliegt.');
punktMetrikenSynchronisieren();"""

def build(src):
    out = dict(src)
    def change(name, old, new):
        n = out[name].count(old)
        if n != 1:
            raise ValueError(f"{name}: Beklenen kod {n} kez bulundu (1 gerekli): {old[:90]!r}")
        out[name] = out[name].replace(old, new, 1)

    op, sim, stats, probe, js = FILES
    change(op, 'def momentum_rhs(u, v, g, par):',
           'def momentum_rhs(u, v, g, par, *, diagnostic_terms=None):')
    change(op, '    return du, dv', CAPTURE)
    out[op] = out[op].rstrip() + '\n\n' + HELPERS
    change(sim, '        self.F_last = None', '''        # BFS_IMPULS_TERME_V1
        self.impuls_last = None
        self.impuls_t_start = None
        self.F_last = None''')
    change(sim, '            rhs_now = momentum_rhs(self.u, self.v, self.g, self.par)',
           '''            step_terms = {}
            rhs_now = momentum_rhs(self.u, self.v, self.g, self.par,
                                   diagnostic_terms=step_terms)''')
    change(sim, '            self.t += dt', '''            self.impuls_last = step_terms
            self.impuls_t_start = float(self.t)
            self.t += dt''')
    change(stats, 'from s06_simulation import Simulation',
           '''from s06_simulation import Simulation
from s04_impuls import IMPULS_KEYS, impuls_mittel  # BFS_IMPULS_TERME_V1''')
    change(stats, "      'mittlerer_betrag_F':F_mittel,", """      **impuls_mittel(sim),
      'mittlerer_betrag_F':F_mittel,""")
    change(stats, "                werte['druck_am_punkt'] = messung['p_star']",
           """                werte['druck_am_punkt'] = messung['p_star']
                werte['probe_x'] = messung['x']
                werte['probe_y'] = messung['y']
                werte.update({'probe_' + key: messung[key] for key in IMPULS_KEYS})""")
    change(probe, 'from s05_druck import divergence',
           '''from s05_druck import divergence
from s04_impuls import IMPULS_KEYS, impuls_punkt  # BFS_IMPULS_TERME_V1''')
    change(probe, "    if result['status'] != 'ok':",
           """    result.update(impuls_punkt(sim, j, i))
    result['impuls_t_start'] = getattr(sim, 'impuls_t_start', None)
    if result['status'] != 'ok':""")
    change(probe, "        't': punkt['t'],", """        **{k: punkt[k] for k in IMPULS_KEYS},
        'impuls_t_start': punkt['impuls_t_start'],
        't': punkt['t'],""")
    change(js, 'const fmtMetric = (n, key) => ', JS + '''
const fmtMetric = (n, key) => impulsKeys.has(key) ? impulsFormat(n) : ''')
    change(js, "  ['Mittlerer Betrag |F|", "  ...impulsMean,\n  ['Mittlerer Betrag |F|")
    change(js, '  const valueLabel = value => {',
           '  const valueLabel = value => {\n    if (impulsKeys.has(metric)) return impulsFormat(value);')
    change(js, "    ['Wirbelstärke ω*', 'omega']", "    ['Wirbelstärke ω*', 'omega'],\n    ...impulsLocal")
    change(js, '<b>${fmt(d[key],7)}</b>', '<b>${fmtMetric(d[key],key)}</b>')
    change(js, '  const vorher = erlaubt.includes(select.value)',
           '  erlaubt.push(...impulsLocal.map(row => row[1]));\n  const vorher = erlaubt.includes(select.value)')
    change(js, '  select.value = vorher;', """  impulsOptions(select, 'Impulsgleichungen · Messpunkt', impulsLocal);
  select.value = vorher;""")
    change(js, "['NUMERISCHE KONTROLLE', controlColumns]",
           """['IMPULSGLEICHUNGEN · MITTLERE BETRÄGE', impulsMean.map(([label,k]) => [k,label])],
    ['IMPULSGLEICHUNGEN · STUDIENPUNKT MIT VORZEICHEN' +
     (latestStudyPoint ? ' (x = ' + fmt(latestStudyPoint.x,2) + ', y = ' + fmt(latestStudyPoint.y,2) + ')' : ''),
     impulsStudy.map(([label,k]) => [k,label])], ['NUMERISCHE KONTROLLE', controlColumns]""")
    change(js, "const probeSelected = key === 'druck_am_punkt';",
           "const probeSelected = key === 'druck_am_punkt' || key.startsWith('probe_');")
    change(js, 'Für den Druck am Punkt bitte zuerst die 9 Messpunkte berechnen.',
           'Für die Punktwerte bitte zuerst die 9 Messpunkte berechnen.')
    change(js, 'Druck der Parameterstudie am festen Punkt', 'Messwert am festen Studienpunkt')
    change(js, "y=${fmt(stored.y,2)} (p/(ρ U_ref²)).", "y=${fmt(stored.y,2)}.")
    change(js, '\npunktMetrikenSynchronisieren();', '\n' + INIT)
    out[js] = out[js].replace('Nur sechs vom Nutzer gewuenschte Messgroessen oben', 'Messgrößen am Punkt und im Feld').replace('anderen sechs Optionen', 'anderen Optionen')
    for name, code in out.items():
        if name.endswith('.py'):
            compile(code, name, 'exec')
    return out

def validate(root):
    """Kurulumdan sonra projedeki gerçek simülasyonla kısa bir kontrol."""
    import sys
    sys.path.insert(0, str(root))
    import numpy as np
    from s17_messwerte import simulation, messwerte
    from s25_druckpunkt import druck_an_position, punkt_reihe
    from s04_impuls import IMPULS_KEYS, momentum_rhs
    def require(ok, why):
        if not ok:
            raise ValueError('Test başarısız: ' + why)
    for h in (0.5, 1.0, 1.5):
        s = simulation(h)
        require(all(messwerte(s)['mean_abs_'+k] is None for k in IMPULS_KEYS), 't=0')
        for _ in range(3):
            before = s.t
            u, v = s.u.copy(), s.v.copy()
            du, dv = momentum_rhs(u, v, s.g, s.par)
            s.step(1)
            dt = s.t - before
            means = messwerte(s)
            probe = druck_an_position(s, 4, 0.8)
            row = punkt_reihe(s, 4, 0.8)
            wall = druck_an_position(s, 0.2, 0.2)
            require(means['impuls_t_start'] == before, 'zaman')
            require(all(wall[k] is None for k in IMPULS_KEYS), 'engel')
            for k in IMPULS_KEYS:
                require(row[k] == probe[k] and np.isfinite(row[k]), 'nokta ' + k)
                require(means['mean_abs_'+k] >= 0., 'alan ' + k)
            for a, old, rhs, after, mask, sl in [
                ('u',u,du,s.F_last,s.g.u_open,np.s_[:,1:-1]),
                ('v',v,dv,s.G_last,s.g.v_open,np.s_[1:-1,:])]:
                m = mask[sl]
                c, d, r = (s.impuls_last[z+'_'+a][m] for z in 'cdr')
                np.testing.assert_allclose(r, d-c, atol=1e-12)
                np.testing.assert_allclose(r, rhs[sl][m], atol=1e-12)
                np.testing.assert_allclose(after[sl][m], old[sl][m]+dt*r, atol=1e-12)
                np.testing.assert_allclose(probe['r_'+a], probe['d_'+a]-probe['c_'+a], atol=1e-12)
                np.testing.assert_allclose(means['mean_abs_r_'+a], np.abs(r).mean())
            json.dumps([probe, row, means, wall], allow_nan=False)
        print(f'h={h}: R=D-C, F/G, alan ve nokta testleri tamam.')
    print('Test başarılı.')

def digest(data):
    return hashlib.sha256(data).hexdigest()

def swap(path, content):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fp:
            temp = Path(fp.name)
            fp.write(content)
        shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()

def commit(root, old, new):
    changed = []
    try:
        for name in FILES:
            p = root/name
            if p.read_bytes() != old[name]:
                raise ValueError(f'{name} işlem sırasında değişti.')
            swap(p, new[name])
            changed.append(name)
    except BaseException:
        for name in reversed(changed):
            swap(root/name, old[name])
        raise

def main():
    parser = argparse.ArgumentParser(description='Impulsterme · Backward-Facing-Step-Flow')
    parser.add_argument('--root', type=Path, help='00_pipeline.py dosyasının bulunduğu klasör')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Yazmadan uyumluluğu kontrol et')
    mode.add_argument('--diff', action='store_true', help='Değişiklikleri yazmadan göster')
    mode.add_argument('--restore', action='store_true', help='Yedeklenen sürüme geri dön')
    mode.add_argument('--test', action='store_true', help='Kurulu değişiklikleri üç yükseklikle test et')
    args = parser.parse_args()
    root = (args.root or (Path.cwd() if Path('00_pipeline.py').is_file()
                         else Path(__file__).parent)).resolve()
    if not (root/'00_pipeline.py').is_file():
        raise ValueError('Dosyayı 00_pipeline.py ile aynı klasöre yerleştirin veya --root kullanın.')
    backup = root/BACKUP
    if backup.is_symlink() or any((root/f).resolve() != root/f for f in FILES):
        raise ValueError('Bağlantılı dosya veya dizin bulundu. Otomatik yazma durduruldu.')
    old = {name:(root/name).read_bytes() for name in FILES}
    if args.restore:
        block = json.loads((backup/'manifest.json').read_text(encoding='utf-8'))
        restored = {name:(backup/name).read_bytes() for name in FILES}
        if all(restored[f] == old[f] for f in FILES):
            print('Özgün dosyalar zaten yerinde.')
            return
        for name in FILES:
            if [digest(restored[name]),digest(old[name])] != block[name]:
                raise ValueError(f'{name} veya yedeği değişti. Özel değişikliklerinizin üzerine yazılmadı.')
        commit(root,old,restored)
        print('Özgün dosyalar geri yüklendi. Sunucuyu yeniden başlatın.')
        return
    src = {n:raw.decode('utf-8-sig').replace('\r\n','\n') for n,raw in old.items()}
    if all(MARK in v for v in src.values()):
        if args.test:
            validate(root)
        else:
            print('Güncelleme zaten kurulu. Kontrol için --test kullanabilirsiniz.')
        return
    if args.test:
        raise ValueError('Önce güncellemeyi kurun.')
    if any(MARK in v for v in src.values()):
        raise ValueError('Kısmi kurulum bulundu. Yedek ve dosyaları karşılaştırın.')
    updated = build(src)
    if args.diff:
        for name in FILES:
            print(''.join(difflib.unified_diff(src[name].splitlines(True),
                        updated[name].splitlines(True), 'a/'+name, 'b/'+name)))
        return
    for name in FILES:
        print('OK', name)
    if args.check:
        print('Kod eşleşti. Dosyalara yazılmadı.')
        return
    new = {}
    for n,content in updated.items():
        encoding = 'utf-8-sig' if old[n].startswith(b'\xef\xbb\xbf') else 'utf-8'
        if b'\r\n' in old[n]:
            content = content.replace('\n','\r\n')
        new[n] = content.encode(encoding)
    manifest = {n:[digest(old[n]),digest(new[n])] for n in FILES}
    if backup.exists():
        if (not (backup/'manifest.json').is_file() or
            json.loads((backup/'manifest.json').read_text(encoding='utf-8')) != manifest or
            any((backup/n).read_bytes()!=old[n] for n in FILES)):
            raise ValueError(f'Farklı bir yedek var: {backup}. Önce bu klasörü başka bir adla saklayın.')
    else:
        backup.mkdir()
        for n in FILES:
            (backup/n).parent.mkdir(parents=True, exist_ok=True)
            (backup/n).write_bytes(old[n])
        (backup/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    commit(root,old,new)
    print('Kurulum tamam. Yedek:',backup)
    print('Kontrol: python Impuls_Messwerte.py --test')
    print('Başlat: python 00_pipeline.py')

if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, SyntaxError, KeyError, ImportError, AssertionError) as exc:
        raise SystemExit('Hata: ' + str(exc)) from None
