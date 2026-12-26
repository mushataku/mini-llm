"""先に決めた線（runs/kotoba_yosoku.json の sen）どおりに、採点の結果を判定する。

python kotoba_hantei.py --widths 12,16,32,64 --hide 2   → runs/kotoba_h2_hantei.json
"""
import argparse
import json

import numpy as np
from scipy.stats import rankdata

from pairs import ROOT

LAST, HALFWAY = '10000', '5000'


def row(r, seen):
    """1体ごとの表。zenbu は3つの言い方の選び方の比（両方知っている1：片方が初めて2）で混ぜる。"""
    k, h = r['known'], r['half']
    mix = lambda f: (np.array(k[f]) + 2 * np.array(h[f])) / 3  # noqa: E731
    power = lambda g: np.array([np.nan if v is None or n < 100 else v for v, n in zip(g['power'], g['left'])])  # noqa: E731
    return dict(use=np.array(seen) >= .99, say=np.array(h['right_a']), known=np.array(k['stop']), half=np.array(h['stop']),
                zenbu=mix('stop'), zenbu09=mix('stop09'), known09=np.array(k['stop09']), gap=np.array(k['gap']),
                power=power(k), power_half=power(h), left=np.array(k['left']), left_half=np.array(h['left']))


def corr(x, y):
    a, b = rankdata(x), rankdata(y)
    return 0. if a.std() == 0 or b.std() == 0 else float(np.corrcoef(a, b)[0, 1])


def relation(pairs, tries=20000, seed=0):
    """幅ごとの (横, 縦) から: 順位の相関の平均と、幅の中で縦を並べ替えた時に同じくらい大きくなる率。"""
    rng = np.random.default_rng(seed)
    each = [corr(x, y) for x, y in pairs]
    fake = []
    for x, y in pairs:
        a, b = rankdata(x), rankdata(y)
        a, b = a - a.mean(), b - b.mean()
        size = np.sqrt((a @ a) * (b @ b))
        fake.append(rng.permuted(np.tile(b, (tries, 1)), axis=1) @ a / size if size else np.zeros(tries))
    mean = float(np.mean(each))
    p = float((np.abs(np.mean(fake, 0)) >= abs(mean) - 1e-12).mean())
    return dict(each=each, mean=mean, p=p, say='上手になる' if mean >= .3 and p < .05 else '下手になる' if mean <= -.3 and p < .05 else 'はっきりしない')


def judge(rows):
    ok = [d for d, r in rows.items() if r['use'].sum() >= 15 and (r['say'][r['use']] < .98).sum() >= 8]
    out = dict(haba=ok)
    if not ok:
        return out
    keep = {d: rows[d]['use'] & ~np.isnan(rows[d]['power']) for d in ok}
    pair = lambda f, sign=1: [(rows[d]['say'][keep[d]], sign * rows[d][f][keep[d]]) for d in ok]  # noqa: E731
    out['zenbu'], out['power'] = relation(pair('zenbu')), relation(pair('power'))
    top = np.concatenate([rows[d]['power'][keep[d]] for d in ok])
    out['tenjou'] = bool((top >= .98).mean() >= .5)
    if out['tenjou']:
        out['gap'] = relation(pair('gap', -1))
    a, b = rows[ok[0]], rows[ok[-1]]
    both = a['use'] & b['use'] & ~np.isnan(a['power']) & ~np.isnan(b['power'])
    diff = (b['power'] - a['power'])[both]
    mid = float(np.median(diff)) if len(diff) else float('nan')
    same = float(max((diff > 0).mean(), (diff < 0).mean())) if len(diff) else 0.
    out['ookisa'] = dict(small=ok[0], big=ok[-1], n=int(both.sum()), diff=mid, same=same,
                         say='天井なので言えない' if out['tenjou'] else '変わる' if abs(mid) >= .1 and same >= .7 else 'ほとんど変わらない' if abs(mid) <= .05 else 'はっきりしない')
    weak = [r['use'] & (r['say'] < .6) for r in (rows[d] for d in ok)]
    drop = np.concatenate([(rows[d]['known'] - rows[d]['half'])[w] for d, w in zip(ok, weak)])
    out['katahou'] = dict(n=len(drop), drop=float(drop.mean()) if len(drop) else None, say=bool(len(drop) and drop.mean() >= .2))
    return out


def load(widths, hide, step=LAST):
    rows = {}
    for d in widths:
        read = lambda tail: json.loads((ROOT / f'runs/kotoba_h{hide}_w{d}{tail}.json').read_text(encoding='utf-8'))  # noqa: B023,E731
        log = {x['step']: x for x in read('')['log']}
        rows[d] = row(read('_score')[step], log[int(step)]['seen'])
    return rows


if __name__ == '__main__':
    z = argparse.ArgumentParser()
    z.add_argument('--widths', default='12,16,32,64')
    z.add_argument('--hide', type=int, default=2)
    z = z.parse_args()
    ds = [int(x) for x in z.widths.split(',')]
    rows, half = load(ds, z.hide), load(ds, z.hide, HALFWAY)
    out = judge(rows)
    out['nobikitta'] = {d: float(rows[d]['say'].mean() - half[d]['say'].mean()) for d in ds}
    (ROOT / f'runs/kotoba_h{z.hide}_hantei.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1))
    for d, r in rows.items():
        u = r['use']
        print(d, '使う', u.sum(), {k: round(float(np.nanmean(v[u])), 3) for k, v in r.items() if k != 'use'}, '印', int((r['left'][u] < 400).sum()), int((r['left_half'][u] < 400).sum()))
