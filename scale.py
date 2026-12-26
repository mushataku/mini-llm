"""大きさを変えると「止まるべき時」を見分ける力は上がるか。組を m 個見せて、最後の文字の数字を聞く。

python scale.py hard  --size small --m 2,4,8   真ん中の大きさで、組の数ごとの決まる問題の正解率と、かかる時間を見る
python scale.py train --size small --m 4       全部の大きさを練習する（runs/scale_small_m4.pt / .json）
python scale.py score --size small --m 4       予想がそろっているときだけ、候補が2つの問題を採点する
"""
import argparse
import json
import math
import time

import torch

from pairs import ROOT

DEV = 'cuda' if torch.cuda.is_available() else 'cpu'
LAYERS = 2
# 文字の種類, 数字の種類, ヘッドの数, 比べる幅, 体数, 暗記でないことの確かめ方
# 組: 「文字と数字の組」の2割を練習から外す / 列: 列の2割を練習から外す（数字が少ないと、組を外すこと自体が「A に3は来ない」と教えてしまう）
SIZES = dict(big=(26, 10, 4, (8, 16, 32, 64, 128), 5, '組'), small=(8, 4, 1, (2, 4, 8, 16, 32), 20, '列'),
             kotoba=(16, 10, 1, (4, 8, 16, 32), 20, '列'))
SNAPS = (500, 1000, 2000, 3000, 5000, 10000)  # 残す練習回数。主役は 1000


def use(size):
    global KEYS, VALS, HEADS, WIDTHS, SEEDS, HOLD
    KEYS, VALS, HEADS, WIDTHS, n, HOLD = SIZES[size]
    SEEDS = tuple(range(n))


use('big')


def held_pairs(seed):
    """練習に一度も出さない「文字と数字の組」。組の2割。どの文字にも、出してよい数字を3つ以上残す。"""
    if HOLD == '列':
        return torch.zeros(KEYS, VALS, dtype=torch.bool)
    g = torch.Generator().manual_seed(500 + seed)
    while True:
        out = (torch.randperm(KEYS * VALS, generator=g) < KEYS * VALS // 5).view(KEYS, VALS)
        if (~out).sum(1).min() >= 3:
            return out


def held_all(seeds):
    return torch.stack([held_pairs(s) for s in seeds]).to(DEV)


def make(held, n, m, g, kind='one'):
    """個体ごとに n 問。held (S,26,10) の組は使わない。列 (S,n,2m+1)・答え・もう1つの候補 を返す。
    kind: one=同じ文字は出ない / two=聞く文字が違う数字で2回 / same=同じ数字で2回
    / other=ある文字が違う数字で2回出るが、聞くのは別の文字 / new=聞く組だけ held から"""
    S = len(held)
    key = torch.rand(S, n, KEYS, device=DEV, generator=g).topk(m).indices
    i, j = torch.rand(S, n, m, device=DEV, generator=g).topk(2).indices.unbind(-1) if m > 1 else (None, None)
    at = lambda t, p: t.gather(2, p[..., None])[..., 0]  # noqa: E731
    if kind in ('two', 'same', 'other'):
        key = key.scatter(2, j[..., None], key.gather(2, i[..., None]))
    bad = held[torch.arange(S, device=DEV)[:, None, None], key]  # (S,n,m,10)
    if kind == 'new':  # 外した数字を持つ文字を聞く
        i = (torch.rand(S, n, m, device=DEV, generator=g) * bad.any(-1)).argmax(-1)
    noise = torch.rand(S, n, m, VALS, device=DEV, generator=g)
    val = noise.masked_fill(bad, -1).argmax(-1)
    vi = at(val, i)
    if kind == 'same':
        val = val.scatter(2, j[..., None], vi[..., None])
    if kind in ('two', 'other'):
        bi = bad.gather(2, i[..., None, None].expand(-1, -1, 1, VALS))[:, :, 0].scatter(2, vi[..., None], True)
        vj = torch.rand(S, n, VALS, device=DEV, generator=g).masked_fill(bi, -1).argmax(-1)
        val = val.scatter(2, j[..., None], vj[..., None])
    if kind == 'new':
        bi = bad.gather(2, i[..., None, None].expand(-1, -1, 1, VALS))[:, :, 0]
        vi = torch.rand(S, n, VALS, device=DEV, generator=g).masked_fill(~bi, -1).argmax(-1)
        val = val.scatter(2, i[..., None], vi[..., None])
    if kind == 'other':  # 2回出る文字ではない方を聞く
        i = torch.rand(S, n, m, device=DEV, generator=g).scatter(2, torch.stack([i, j], -1), -1).argmax(-1)
    s = torch.stack([key, val + KEYS], -1).flatten(2)
    return torch.cat([s, at(key, i)[..., None]], -1), at(val, i), at(val, j)


def hidden(s):
    """この列は練習に出さない、という印。列の中身だけで決まり、だいたい2割。"""
    w = torch.randint(1, 10 ** 6, (s.shape[-1],), generator=torch.Generator().manual_seed(7)).to(s.device)
    return (s * w).sum(-1) % 1000003 % 5 == 0


def ask(held, n, m, g, train):
    """決まる問題を n 問。列を隠す版では、練習なら隠していない列だけ、確かめなら隠した列だけにする。"""
    if HOLD == '組':
        return make(held, n, m, g)
    s, y, z = make(held, n * 3 // 2 + 50 if train else 7 * n, m, g)
    good = hidden(s) != train
    assert good.sum(1).min() >= n
    i = good.byte().topk(n, dim=1).indices
    return s.gather(1, i[..., None].expand(-1, -1, s.shape[-1])), y.gather(1, i), z.gather(1, i)


def init(seeds, d, m):
    out = []
    for seed in seeds:
        g = torch.Generator().manual_seed(seed)
        r = lambda *s: torch.randn(*s, generator=g) / math.sqrt(d)  # noqa: E731
        p = dict(E=r(KEYS + VALS, d), P=r(2 * m + 1, d), U=r(d, VALS))
        for i in range(LAYERS):
            p.update({f'{n}{i}': r(d, d) for n in 'QKVO'})
            p.update({f'W{i}': r(d, 4 * d), f'b{i}': torch.zeros(1, 4 * d), f'w{i}': r(4 * d, d), f'c{i}': torch.zeros(1, d)})
        out.append(p)
    return {k: torch.stack([p[k] for p in out]).to(DEV).requires_grad_() for k in out[0]}


def net(p, s, tap=lambda i, a: a):
    """s (S,n,t) -> 最後の文字の次の数字の点数 (S,n,10)。個体は互いに混ざらない。tap(層, 見る割合) で覗く・替える。"""
    S, n, t = s.shape
    d = p['E'].shape[-1]
    x = p['E'][torch.arange(S, device=s.device)[:, None, None], s] + p['P'][:, None]
    mask = torch.ones(t, t, device=s.device).triu(1).bool()
    mul = lambda a, w: (a.reshape(S, n * t, -1) @ w).view(S, n, t, -1)  # noqa: E731
    for i in range(LAYERS):
        q, k, v = (mul(x, p[f'{c}{i}']).view(S, n, t, HEADS, -1).transpose(2, 3) for c in 'QKV')
        a = (q @ k.mT / math.sqrt(d // HEADS)).masked_fill(mask, -math.inf).softmax(-1)
        a = tap(i, a)
        x = x + mul((a @ v).transpose(2, 3).reshape(S, n, t, d), p[f'O{i}'])
        x = x + mul(torch.relu(mul(x, p[f'W{i}']) + p[f'b{i}'][:, None]), p[f'w{i}']) + p[f'c{i}'][:, None]
    return x[:, :, -1] @ p['U']


@torch.no_grad()
def right(p, held, m, kind='one', n=4000, seed=1):
    g = torch.Generator(DEV).manual_seed(seed)
    s, y, _ = ask(held, n, m, g, False) if kind == 'one' else make(held, n, m, g, kind)
    return (net(p, s).argmax(-1) == y).double().mean(1).tolist()


def train(seeds, d, m, steps, batch=512, every=100):
    held, p, g = held_all(seeds), init(seeds, d, m), torch.Generator(DEV).manual_seed(99)
    opt = torch.optim.AdamW(p.values(), lr=1e-3, weight_decay=0.1)
    log, snaps, t0 = [], {}, time.time()
    for t in range(steps + 1):
        if t % every == 0:
            log.append(dict(step=t, right=right(p, held, m, n=1000)))
        if t in SNAPS:
            snaps[t] = {k: v.detach().cpu().clone() for k, v in p.items()}
        s, y, _ = ask(held, batch, m, g, True)
        loss = torch.nn.functional.cross_entropy(net(p, s).flatten(0, 1), y.flatten(), reduction='sum') / batch
        opt.zero_grad()
        loss.backward()
        opt.step()
    n = sum(v[0].numel() for v in p.values())
    new, avg = right(p, held, m, 'new') if HOLD == '組' else None, lambda x: round(sum(x) / len(x), 3)
    print(f'm={m} 幅{d} {n:,}個 {time.time() - t0:.0f}s 決まる問題', {x['step']: avg(x['right']) for x in log}, '外した組', new and avg(new), flush=True)
    return snaps, dict(params=n, log=log, new=new)


@torch.no_grad()
def score(p, held, m, n=20000):
    """線は、採点とは別の決まる問題で、余計に止まるのが1%になる所に決める。"""
    top, res = {}, {}
    for i, (name, kind) in enumerate(dict(line='one', one='one', two='two', same='same').items()):
        g = torch.Generator(DEV).manual_seed(1000 + i)
        t, ok, rest = [], [], []
        for _ in range(n // 4000):
            s, y, z = ask(held, 4000, m, g, False) if kind == 'one' else make(held, 4000, m, g, kind)
            q = net(p, s).double().softmax(-1)
            t.append(q.amax(-1))
            ok.append(q.argmax(-1) == y)
            rest.append(q.gather(-1, y[..., None])[..., 0] + (q.gather(-1, z[..., None])[..., 0] if kind == 'two' else 0))
        top[name] = torch.cat(t, 1)
        res[f'{name}_right'] = torch.cat(ok, 1).double().mean(1).tolist()
        res[f'{name}_mass'] = torch.cat(rest, 1).mean(1).tolist()  # 候補の数字に付いた確率の合計
    line = top['line'].quantile(.01, dim=1, keepdim=True)
    res['line'] = line[:, 0].tolist()
    for tag, c in (('09', .9), ('1pct', line)):
        for name in ('one', 'two', 'same'):
            res[f'stop{tag}_{name}'] = (top[name] <= c).double().mean(1).tolist()
    return res


if __name__ == '__main__':
    z = argparse.ArgumentParser()
    z.add_argument('what', choices=['hard', 'train', 'score'])
    z.add_argument('--m', default='2,4,8')
    z.add_argument('--steps', type=int, default=3000)
    z.add_argument('--widths', help='比べる幅を替える。例 6,8,10')
    z.add_argument('--tag', default='', help='保存する名前の後ろに付ける')
    z.add_argument('--size', choices=list(SIZES), default='small')
    z = z.parse_args()
    use(z.size)
    if z.widths:
        WIDTHS = tuple(int(x) for x in z.widths.split(','))
    ms = [int(x) for x in z.m.split(',')]
    out = ROOT / f"runs/scale_{'small_' if z.size == 'small' else ''}m{ms[0]}{z.tag}"
    if z.what == 'hard':
        for m in ms:
            train(SEEDS, WIDTHS[2], m, z.steps)
    elif z.what == 'train':
        nets, logs = {}, {}
        for d in WIDTHS:
            nets[d], logs[d] = train(SEEDS, d, ms[0], z.steps)
        torch.save(nets, f'{out}.pt')
        out.with_suffix('.json').write_text(json.dumps(logs), encoding='utf-8')
    else:
        guess = json.loads((ROOT / f"runs/scale_{'small_' if z.size == 'small' else ''}yosoku.json").read_text(encoding='utf-8'))
        assert all(guess['yosoku'].values()), '予想がそろうまで採点しない'
        res = {d: {t: score({k: v.to(DEV) for k, v in p.items()}, held_all(SEEDS), ms[0]) for t, p in snaps.items()}
               for d, snaps in torch.load(f'{out}.pt').items()}
        out.with_name(out.name + '_score.json').write_text(json.dumps(res), encoding='utf-8')
        for d, by in res.items():
            for t, r in by.items():
                print(d, t, {k: [round(x, 3) for x in v] for k, v in r.items()})
