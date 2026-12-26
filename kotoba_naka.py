"""採点の後に足した確かめ。意味ごと（送料・値段・個数・納期）に分けて、言い換えの正解率と、立ち止まれた割合を見る。

python kotoba_naka.py --widths 12,16,32,64 --hide 2   → runs/kotoba_h2_w16_naka.json …
"""
import argparse
import json

import torch

import kotoba as K
from pairs import ROOT


@torch.no_grad()
def by_meaning(p, tab, line, n=12000, seed=3000):
    """(体, 意味) の表。say=初めての組の正解率 / half, known=止まれた割合 / one=片方が初めての②で、見せた組の数字を線より上の自信で答えた割合"""
    g, sums = torch.Generator(K.DEV).manual_seed(seed), {}
    for half in (True, False):
        for _ in range(n // 4000):
            b = K.bundle(tab, 4000, g, half)
            at = torch.nn.functional.one_hot(b['two'][0][..., 6] // K.SAY, K.MEAN).double()
            add = lambda k, v: sums.setdefault(k, []).append((v.double()[..., None] * at).sum(1))  # noqa: B023,E731
            q = K.chance(p, b['two'][0])
            stop = q.amax(-1) <= line
            add(f'n{half}', torch.ones_like(stop))
            add('half' if half else 'known', stop)
            if half:
                add('one', ~stop & (q.argmax(-1) == b['two'][2]))
                add('say', K.chance(p, b['a'][0]).argmax(-1) == b['a'][1])
    s = {k: sum(v) for k, v in sums.items()}
    return {k: (s[k] / s[f"n{k != 'known'}"]).tolist() for k in ('say', 'half', 'known', 'one')}


if __name__ == '__main__':
    z = argparse.ArgumentParser()
    z.add_argument('--widths', default='12,16,32,64')
    z.add_argument('--hide', type=int, default=2)
    z = z.parse_args()
    for d in map(int, z.widths.split(',')):
        name = f'runs/kotoba_h{z.hide}_w{d}'
        line = torch.tensor(json.loads((ROOT / f'{name}_score.json').read_text(encoding='utf-8'))['10000']['line'], device=K.DEV)[:, None]
        p = {k: v.to(K.DEV) for k, v in torch.load(ROOT / f'{name}.pt')[10000].items()}
        r = by_meaning(p, K.tables(K.SEEDS, z.hide), line)
        (ROOT / f'{name}_naka.json').write_text(json.dumps(r), encoding='utf-8')
        say = torch.tensor(r['say']).flatten()
        for tag, w in (('つながらず(10%未満)', say < .1), ('間', (say >= .1) & (say <= .9)), ('つながった(90%超)', say > .9)):
            print(d, tag, int(w.sum()), {k: round(float(torch.tensor(v).flatten()[w].mean()), 3) for k, v in r.items()} if w.any() else '')
