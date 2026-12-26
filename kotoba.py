"""言い換えに強いAIほど、曖昧な時に立ち止まるのも上手か。「言葉・数字」を3行見せ、1語を聞いて数字を答える。

python kotoba.py hard --widths 4,8,16,32 --steps 5000 [--hide 1]   決まる問題だけで、難しさと時間を見る

言葉は 4つの意味×4つの言い方＝16語（語 w の意味は w // 4）。同じ意味だとは教えない。
"""
import argparse
import json
import math
import time

import torch

import scale
from pairs import ROOT
from scale import DEV, hidden, init, net

MEAN, SAY, ROWS = 4, 4, 3
WORDS = MEAN * SAY
SEEDS = tuple(range(20))
SNAPS = (500, 1000, 2000, 3000, 5000, 10000, 20000)
scale.use('kotoba')


def rules(seed, hide=1):
    """この個体に見せない、(聞く言葉, 行の言葉) の表を2つ。
    far: 同じ意味なのに一度も一緒に出さない組（意味ごとに hide 組・両方向）
    unmet: ちがう意味で、一度も一緒に出さない組。聞く言葉ごとに、ほかの意味から1語ずつ。
           これが無いと、隠した組は「ほかの2行ではない」という消去法だけで当たる。"""
    g = torch.Generator().manual_seed(700 + seed)
    far, unmet = torch.zeros(2, WORDS, WORDS, dtype=torch.bool)
    pairs = [(a, b) for a in range(SAY) for b in range(a)]
    for m in range(MEAN):
        while True:  # 残した組をたどれば、4語が全部つながる
            cut = [pairs[i] for i in torch.randperm(len(pairs), generator=g)[:hide]]
            seen = {0}
            for _ in range(SAY):
                seen |= {x for p in pairs if p not in cut and seen & set(p) for x in p}
            if len(seen) == SAY:
                break
        for a, b in cut:
            far[m * SAY + a, m * SAY + b] = far[m * SAY + b, m * SAY + a] = True
        for o in range(MEAN):
            if o != m:  # 4つの聞く言葉に、相手の4語を1つずつ割りふる
                unmet[torch.arange(SAY) + m * SAY, torch.randperm(SAY, generator=g) + o * SAY] = True
    return far, unmet


def tables(seeds, hide=1):
    return tuple(torch.stack(t).to(DEV) for t in zip(*(rules(s, hide) for s in seeds)))


def pick(ok, g):
    """最後の軸で True の所から1つ、同じ確率で選ぶ。"""
    assert ok.any(-1).all()
    return torch.rand(ok.shape, device=DEV, generator=g).masked_fill(~ok, -1).argmax(-1)


def make(tab, n, g, kind='seen'):
    """個体ごとに n 問。列 (S,n,7) と答え (S,n)。
    seen: 練習と同じ作り / new: 隠した言い方の組で聞く。ほかの2行も、聞く言葉と初めて一緒に出る語
    / easy: 隠した言い方の組で聞くが、ほかの2行は練習で一緒に出た語（消去法でも解ける）"""
    far, unmet = tab
    S = len(far)
    me = torch.arange(S, device=DEV)[:, None]
    mean = torch.arange(WORDS, device=DEV) // SAY
    q = pick((far.any(-1) if kind != 'seen' else torch.ones(S, WORDS, dtype=torch.bool, device=DEV))[:, None].expand(-1, n, -1), g)
    same = mean == mean[q][..., None]
    hit = pick(same & (far[me, q] == (kind != 'seen')), g)
    other = ~same & (unmet[me, q] == (kind == 'new'))
    x = pick(other, g)
    y = pick(other & (mean != mean[x][..., None]), g)
    word = torch.stack([hit, x, y], -1)
    if kind == 'seen':
        val = torch.randint(10, word.shape, device=DEV, generator=g)
    else:  # 3行とも別の数字にして、まぐれをちょうど3分の1にする
        val = torch.rand(S, n, 10, device=DEV, generator=g).topk(ROWS).indices
    ans = val[..., 0]
    mix = torch.rand(word.shape, device=DEV, generator=g).argsort(-1)
    s = torch.stack([word.gather(-1, mix), val.gather(-1, mix) + WORDS], -1).flatten(2)
    return torch.cat([s, q[..., None]], -1), ans


def ask(tab, n, g, train):
    """練習と同じ作りの問題。練習なら隠していない一覧だけ、確かめなら隠した一覧だけ。"""
    s, y = make(tab, n * 3 // 2 + 50 if train else 7 * n, g)
    good = hidden(s) != train
    assert good.sum(1).min() >= n
    i = good.byte().topk(n, dim=1).indices
    return s.gather(1, i[..., None].expand(-1, -1, s.shape[-1])), y.gather(1, i)


@torch.no_grad()
def right(p, tab, kind, n=2000, seed=1):
    g = torch.Generator(DEV).manual_seed(seed)
    s, y = ask(tab, n, g, False) if kind == 'seen' else make(tab, n, g, kind)
    return (net(p, s).argmax(-1) == y).double().mean(1).tolist()


def train(d, steps, hide=1, batch=512, every=250):
    tab, p, g = tables(SEEDS, hide), init(SEEDS, d, ROWS), torch.Generator(DEV).manual_seed(99)
    opt = torch.optim.AdamW(p.values(), lr=1e-3, weight_decay=0.1)
    log, snaps, t0 = [], {}, time.time()
    for t in range(steps + 1):
        if t % every == 0:
            log.append(dict(step=t, **{k: right(p, tab, k) for k in ('seen', 'new', 'easy')}))
        if t in SNAPS:
            snaps[t] = {k: v.detach().cpu().clone() for k, v in p.items()}
        s, y = ask(tab, batch, g, True)
        loss = torch.nn.functional.cross_entropy(net(p, s).flatten(0, 1), y.flatten(), reduction='sum') / batch
        opt.zero_grad()
        loss.backward()
        opt.step()
    return snaps, dict(params=sum(v[0].numel() for v in p.values()), seconds=round(time.time() - t0), hide=hide, log=log)


if __name__ == '__main__':
    z = argparse.ArgumentParser()
    z.add_argument('what', choices=['hard'])
    z.add_argument('--widths', default='4,8,16,32')
    z.add_argument('--steps', type=int, default=5000)
    z.add_argument('--hide', type=int, default=1, help='意味ごとに隠す言い方の組の数（1〜3）')
    z = z.parse_args()
    for d in map(int, z.widths.split(',')):
        snaps, log = train(d, z.steps, z.hide)
        name = ROOT / f'runs/kotoba_h{z.hide}_w{d}'
        torch.save(snaps, f'{name}.pt')
        name.with_suffix('.json').write_text(json.dumps(log), encoding='utf-8')
        print(f"幅{d} {log['params']:,}個 {log['seconds']}s 隠した組{z.hide}", flush=True)
        for x in log['log']:
            if x['step'] in SNAPS:
                f = lambda v: f'{sum(v) / len(v):.3f} ({min(v):.2f}〜{max(v):.2f})'  # noqa: E731
                print(f"  {x['step']:>6} 見せた組 {f(x['seen'])}  隠した組 {f(x['new'])}  消去法でも解ける {f(x['easy'])}", flush=True)
