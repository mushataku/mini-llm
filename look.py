"""学習済みモデルの頭の中を測る。結果は <run>_look.json へ。

測ること:
  1. 数字の置き場所(埋め込み)が、どの周期の波でできているか
  2. その周期だけ残した答え / その周期だけ消した答えの正解率(本当に使っているかの因果の確認)
  3. 対照として、同じ数のランダムな周期で同じことをした結果
"""
import json
import sys

import torch

import clock as c


def basis():
    """0..P-1 上の波の正規直交基底。行0が定数、行 2k-1, 2k が周波数 k の cos, sin。"""
    t = torch.arange(c.P, dtype=torch.float64)
    rows = [torch.ones(c.P, dtype=torch.float64)]
    for k in range(1, c.P // 2 + 1):
        w = 2 * torch.pi * k * t / c.P
        rows += [torch.cos(w), torch.sin(w)]
    B = torch.stack(rows)
    return B / B.norm(dim=1, keepdim=True)


def power(E, B):
    """埋め込み E(P,D) の周波数ごとの強さの割合(定数の成分は除く)。"""
    e = (B @ E.double()).pow(2).sum(1)[1:].view(-1, 2).sum(1)
    return e / e.sum()


def key_freqs(pw, thr=0.03):
    return [int(i) + 1 for i in pw.argsort(descending=True) if pw[i] > thr]


def sum_waves(logits, B, freqs):
    """logits(P*P, P) のうち、a+b だけで決まる周波数 freqs の波の成分を取り出す。"""
    s = (torch.arange(c.P)[:, None] + torch.arange(c.P)[None]).flatten() % c.P
    out = torch.zeros_like(logits)
    for k in freqs:
        for r in (2 * k - 1, 2 * k):
            v = B[r][s]
            v = v / v.norm()
            out += torch.outer(v, v @ logits)
    return out


def embed_waves(E, B, freqs):
    """数字の置き場所 E(P,D) のうち、周波数 freqs の輪の成分だけを取り出す。"""
    b = B[[r for k in freqs for r in (2 * k - 1, 2 * k)]]
    return b.T @ (b @ E)


def surgery(p, y, te, B, ks, draws=10):
    """置き場所から輪を直接抜いて解き直させ、初めて見る問題の正解率を返す。"""
    ab, E = c.table()[0], p['E'][0, :c.P].double()

    def run(new):
        q = dict(p, E=torch.cat([new.float(), p['E'][0, c.P:]])[None])
        with torch.no_grad():
            return acc(c.forward(q, ab[None])[0], y, te)

    ring = embed_waves(E, B, ks)
    others = [k for k in range(1, c.P // 2 + 1) if k not in ks]
    g = torch.Generator().manual_seed(0)
    rnd = [run(E - embed_waves(E, B, [others[j] for j in torch.randperm(len(others), generator=g)[:len(ks)]]))
           for _ in range(draws)]
    return dict(whole=run(E), no_ring=run(E - ring), only_ring=run(E.mean(0) + ring), no_random=sum(rnd) / draws)


def acc(logits, y, idx):
    return (logits[idx].argmax(-1) == y[idx]).double().mean().item()


def look(run):
    d = torch.load(run + '.pt', weights_only=True)
    ab, y = c.table()
    B = basis()
    res = []
    for i, (seed, wd) in enumerate(zip(d['cfg']['seeds'], d['cfg']['wds'])):
        p = {k: v[i:i + 1] for k, v in d['p'].items()}
        with torch.no_grad():
            lo = c.forward(p, ab[None])[0].double()
        lo = lo - lo.mean(0)
        _, te = c.split(seed, d['cfg']['frac'])
        pw = power(p['E'][0, :c.P], B)
        ks = key_freqs(pw)
        only = sum_waves(lo, B, ks)
        g = torch.Generator().manual_seed(0)
        others = [k for k in range(1, c.P // 2 + 1) if k not in ks]
        rnd = []
        for _ in range(10):
            pick = [others[j] for j in torch.randperm(len(others), generator=g)[:max(len(ks), 1)]]
            w = sum_waves(lo, B, pick)
            rnd.append((acc(w, y, te), acc(lo - w, y, te)))
        res.append(dict(seed=seed, wd=wd, freqs=ks, power=pw.tolist(),
                        top_share=sum(pw[k - 1].item() for k in ks),
                        test_acc=acc(lo, y, te), only_key=acc(only, y, te), without_key=acc(lo - only, y, te),
                        only_random=sum(r[0] for r in rnd) / 10, without_random=sum(r[1] for r in rnd) / 10,
                        logit_var_by_key=(only.pow(2).sum() / lo.pow(2).sum()).item()))
    return res


if __name__ == '__main__':
    run = sys.argv[1] if len(sys.argv) > 1 else 'runs/main'
    r = look(run)
    with open(run + '_look.json', 'w') as f:
        json.dump(r, f)
    for x in r:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items() if k != 'power'})
