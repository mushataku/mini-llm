"""採点の後に足した確かめ。止まる線を厳しくしても、結論が残るか。

python kotoba_kibishii.py   → runs/kotoba_h2_kibishii.json
same=本番の線（同じ意味の2行で数字が同じ） / b=1行だけの決まる問題 / rest=2行ある一覧で、残りの1行を聞く問題。どれも余計に止まるのが1%になる所。
"""
import json

import torch

import kotoba as K
import kotoba_hantei as H

out = {}
for d in (12, 16, 32, 64):
    p = {k: v.to(K.DEV) for k, v in torch.load(f'runs/kotoba_h2_w{d}.pt')[10000].items()}
    tab, G = K.tables(K.SEEDS, 2), lambda i: torch.Generator(K.DEV).manual_seed(5000 + i)
    use = torch.tensor(H.load([d], 2)[d]['use'])
    say = torch.tensor(H.load([d], 2)[d]['say'])
    ref = K.look(p, tab, 8000, G(0), False)
    line = {k: ref[k]['top'].quantile(.01, dim=1, keepdim=True) for k in ('same', 'b', 'rest')}
    k, h = K.look(p, tab, 8000, G(1), False), K.look(p, tab, 8000, G(2), True)
    for name, L in line.items():
        r = {q: (x['two']['top'] <= L).double().mean(1).cpu() for q, x in dict(known=k, half=h).items()}
        for q in ('same', 'a', 'b', 'rest'):
            r['余計_' + q] = (k[q]['top'] <= L).double().mean(1).cpu()
        z = (r['known'] + 2 * r['half']) / 3
        out[f'{d}_{name}'] = dict(line=float(L[:, 0].cpu()[use].median()), corr_zenbu=H.corr(say[use], z[use]), corr_known=H.corr(say[use], r['known'][use]), **{q: float(v[use].mean()) for q, v in r.items()}, known_say100=float(r['known'][use & (say >= .98)].mean()), known_say_low=float(r['known'][use & (say < .6)].mean()))
        print(d, name, {a: round(b, 3) for a, b in out[f'{d}_{name}'].items()}, flush=True)
json.dump(out, open('runs/kotoba_h2_kibishii.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
