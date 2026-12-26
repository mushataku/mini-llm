"""最後の文字は、同じ文字の2つを何対何で見ているか。50対50にそろえると、もっと止まれるか。

python scale_look.py scale_small_m4 [幅,幅,..]   runs/<名前>.pt を調べて runs/<名前>_look.json に書く
"""
import json
import sys

import torch

import scale
from pairs import ROOT


@torch.no_grad()
def look(p, held, m, n=4000):
    """1体ごとに: 線、止まれた割合（そのまま / 層ごとに2つの見方を50対50にそろえる）、2つを見る割合。"""
    g = [torch.Generator(scale.DEV).manual_seed(2000 + i) for i in range(2)]
    s = scale.ask(held, n, m, g[0], False)[0]
    line = scale.net(p, s).double().softmax(-1).amax(-1).quantile(.01, dim=1, keepdim=True)
    s = scale.make(held, n, m, g[1], 'two')[0]
    twin = s[:, :, :-1:2] == s[:, :, -1:]  # (S,n,m) 聞かれた文字のある組
    at = twin.byte().topk(2, dim=-1).indices.sort(-1).values * 2 + 1  # 2つの数字の場所。先, 後
    seen = {}

    def tap(fix):
        def f(i, a):
            where = at[:, :, None].expand(-1, -1, a.shape[2], -1)
            w = a[:, :, :, -1].gather(-1, where)  # (S,n,ヘッド,2)
            seen.setdefault(i, w.mean(2))
            if i in fix:
                a = a.clone()
                a[:, :, :, -1] = a[:, :, :, -1].scatter(-1, where, w.mean(-1, keepdim=True).expand_as(w))
            return a
        return f

    res = dict(line=line[:, 0].tolist())
    for name, fix in dict(plain=(), even0=(0,), even1=(1,), even01=(0, 1)).items():
        top = scale.net(p, s, tap(fix)).double().softmax(-1).amax(-1)
        res[f'stop_{name}'] = (top <= line).double().mean(1).tolist()
        if name == 'plain':
            stop = top <= line
    for i, w in seen.items():
        big = w.amax(-1) / w.sum(-1)  # 0.5 なら半々、1 なら片方だけ
        res[f'sum{i}'] = w.sum(-1).double().mean(1).tolist()
        res[f'big{i}'] = big.double().mean(1).tolist()
        for tag, k in dict(stop=stop, go=~stop).items():
            res[f'big{i}_{tag}'] = ((big * k).sum(1) / k.sum(1).clamp(min=1)).tolist()
    return res


if __name__ == '__main__':
    scale.use('small')
    path = ROOT / 'runs' / f'{sys.argv[1]}.pt'
    only = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else None
    out = {}
    for d, snaps in torch.load(path).items():
        if only and d not in only:
            continue
        out[d] = {}
        for t, p in snaps.items():
            r = out[d][t] = look({k: v.to(scale.DEV) for k, v in p.items()}, scale.held_all(scale.SEEDS), 4)
            print(d, t, {k: round(sum(v) / len(v), 3) for k, v in r.items()}, flush=True)
    path.with_name(f'{sys.argv[1]}_look.json').write_text(json.dumps(out), encoding='utf-8')
