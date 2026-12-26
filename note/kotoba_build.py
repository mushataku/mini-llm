"""docs/kotoba.html を作る。文は note/kotoba.html、数字は全部 runs/ から入れる。

python note/kotoba_build.py
"""
import json
import pathlib
import re
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import kotoba_hantei as H  # noqa: E402

WIDTHS = (12, 16, 32, 64)
read = lambda tail: json.loads((HERE.parent / 'runs' / f'kotoba_h2_{tail}.json').read_text(encoding='utf-8'))  # noqa: E731
pct = lambda v, n=0: f'{100 * float(v):.{n}f}'  # noqa: E731


def main():
    judge = read('hantei')
    rows = {d: H.load([d], 2)[d] for d in WIDTHS}
    keep = {d: r['use'] for d, r in rows.items()}
    flat = lambda f: np.concatenate([rows[d][f][keep[d]] for d in WIDTHS])  # noqa: E731
    v = {'total': sum(int(k.sum()) for k in keep.values()), 'zenbu_r': f"{judge['zenbu']['mean']:.2f}", 'power_r': f"{judge['power']['mean']:.2f}",
         'gap_r': f"{-judge['gap']['mean']:.2f}", 'nobi12': pct(judge['nobikitta']['12'], 1),
         'k09_12': pct(rows[12]['known09'][keep[12]].mean()), 'k09_64': pct(rows[64]['known09'][keep[64]].mean()),
         'power_all': pct(np.nanmean(flat('power'))), 'known09': pct(flat('known09').mean()), 'low': int((flat('power') < .95).sum()), 'low_strong': int(((flat('power') < .95) & (flat('say') >= .98)).sum())}
    both = np.concatenate([np.array(read(f'w{d}_score')['10000']['known']['both'])[keep[d]] for d in WIDTHS]).mean()
    v |= {'gap_big': pct((both + flat('gap').mean()) / 2), 'gap_small': pct((both - flat('gap').mean()) / 2)}
    hard = read('kibishii')
    yokei = [hard[f'{d}_same'][f'余計_{q}'] for d in WIDTHS for q in ('a', 'b', 'rest')]
    kibi = [hard[f'{d}_rest']['known'] for d in WIDTHS]
    v |= {'yokei_a': pct(min(yokei)), 'yokei_b': pct(max(yokei)), 'kibi_a': pct(min(kibi)), 'kibi_b': pct(max(kibi))}

    naka = {k: np.concatenate([np.array(read(f'w{d}_naka')[k])[keep[d]].ravel() for d in WIDTHS]) for k in ('say', 'half', 'known', 'one')}
    link, cut = naka['say'] > .9, naka['say'] < .1
    v |= {'n_mean': len(link), 'n_link': int(link.sum()), 'n_cut': int(cut.sum()), 'n_mid': int((~link & ~cut).sum()),
          'say_link': pct(naka['say'][link].mean()), 'say_cut': pct(naka['say'][cut].mean()),
          'half_link': pct(naka['half'][link].mean()), 'half_cut': pct(naka['half'][cut].mean()), 'one_cut': pct(naka['one'][cut].mean()),
          'known_link': pct(naka['known'][link].mean()), 'known_cut': pct(naka['known'][cut].mean())}

    say, zen, pw = flat('say'), flat('zenbu'), flat('power')
    dan = ''
    for name, lo, hi in (('37%以下', 0, .375), ('38〜62%', .375, .625), ('63〜87%', .625, .875), ('88%以上', .875, 1.01)):
        w = (say >= lo) & (say < hi)
        dan += f'<tr><td>{name}<td>{w.sum()}体<td>{pct(zen[w].mean())}%<td>{pct(np.nanmean(pw[w]))}%</tr>' if w.any() else ''
    haba = steps = ''
    for d in WIDTHS:
        r, u, log = rows[d], keep[d], read(f'w{d}')
        haba += (f"<tr><td class=w>幅{d}<td>{log['params']:,}個<td>{pct(r['say'][u].mean())}%"
                 f"<td>{pct(r['zenbu'][u].mean())}%<td>{pct(np.nanmean(r['power'][u]), 1)}%</tr>")
        cells = lambda f: ''.join(f'<td>{pct(np.nanmean(x[f][x["use"]]))}%' if x['use'].any() else '<td>—' for x in (H.load([d], 2, s)[d] for s in ('1000', '2000', '5000', '10000')))  # noqa: B023,E731
        steps += f"<tr><td>幅{d}・AIごとの線{cells('power')}</tr><tr><td>幅{d}・90%の線{cells('known09')}</tr>"
    v |= {'dan': dan, 'haba': haba, 'steps': steps}
    v['DATA'] = json.dumps({d: [[round(float(a), 4), round(float(b), 4), round(float(c), 4)] for a, b, c in
                                zip(r['say'][keep[d]], r['zenbu'][keep[d]], r['power'][keep[d]])] for d, r in rows.items()})
    html = (HERE / 'kotoba.html').read_text(encoding='utf-8')
    names = set(re.findall(r'\{\{(\w+)\}\}', html))
    assert names <= set(v), names - set(v)
    out = re.sub(r'\{\{(\w+)\}\}', lambda m: str(v[m[1]]), html)
    (HERE.parent / 'docs' / 'kotoba.html').write_text(out, encoding='utf-8', newline='\n')
    print({k: x for k, x in v.items() if k not in ('DATA', 'dan', 'haba', 'steps')})
    print(re.sub(r'<tr>|</tr>', '\n', dan + haba + steps).replace('<td>', ' | '))


if __name__ == '__main__':
    main()
