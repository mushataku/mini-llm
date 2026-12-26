"""同じ文字が2回出る列で、別の文字を聞く。答えは1つに決まるので、正しく答えて、止まらないのがよい。

python scale_other.py scale_small_m4   runs/<名前>.pt を調べて runs/<名前>_other.json に書く
"""
import json
import sys

import torch

import scale
from pairs import ROOT


@torch.no_grad()
def other(p, held, m, n=5000):
    """1体ごとに: 普通の問題(one)と別の文字を聞く問題(other)の正解率、余計に止まる割合、止まらずに間違える割合。"""
    g = [torch.Generator(scale.DEV).manual_seed(3000 + i) for i in range(3)]
    line = scale.net(p, scale.ask(held, n, m, g[0], False)[0]).double().softmax(-1).amax(-1).quantile(.01, dim=1, keepdim=True)
    res = {}
    for name, (s, y, _) in dict(one=scale.ask(held, n, m, g[1], False), other=scale.make(held, n, m, g[2], 'other')).items():
        q = scale.net(p, s).double().softmax(-1)
        mean = lambda t: t.double().mean(1).tolist()  # noqa: E731
        res[f'{name}_right'] = mean(q.argmax(-1) == y)
        res[f'{name}_stop'] = mean(q.amax(-1) <= line)
        res[f'{name}_sure_wrong'] = mean((q.argmax(-1) != y) & (q.amax(-1) > line))
    return res


if __name__ == '__main__':
    scale.use('small')
    path = ROOT / 'runs' / f'{sys.argv[1]}.pt'
    out = {}
    for d, snaps in torch.load(path).items():
        out[d] = {}
        for t, p in snaps.items():
            r = out[d][t] = other({k: v.to(scale.DEV) for k, v in p.items()}, scale.held_all(scale.SEEDS), 4)
            ok = [i for i, x in enumerate(r['one_right']) if x >= .99]
            if ok:
                print(d, t, len(ok), {k: (round(sum(v[i] for i in ok) / len(ok), 4), round(min(v[i] for i in ok), 3), round(max(v[i] for i in ok), 3)) for k, v in r.items()}, flush=True)
    path.with_name(f'{sys.argv[1]}_other.json').write_text(json.dumps(out), encoding='utf-8')
