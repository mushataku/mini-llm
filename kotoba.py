"""言い換えに強いAIほど、曖昧な時に立ち止まるのも上手か。「言葉・数字」を3行見せ、1語を聞いて数字を答える。

python kotoba.py train --widths 4,8,16,32 --steps 5000 --hide 1   練習して、決まる問題の正解率だけを見る
python kotoba.py score --widths 4,8,16,32 --hide 1                予想と線がそろっているときだけ、決まらない問題を採点する

言葉は 4つの意味×4つの言い方＝16語（語 w の意味は w // 4）。同じ意味だとは教えない。
"""
import argparse
import json
import time

import torch

import scale
from pairs import ROOT
from scale import DEV, init, net

MEAN, SAY, ROWS = 4, 4, 3
WORDS = MEAN * SAY
SEEDS = tuple(range(40))
SNAPS = (1000, 2000, 5000, 10000)
# 意味ごとに隠す、言い方の組。残りをたどれば4語が全部つながる形に固定する（形が個体ごとに違うと、その差が混ざる）
CUTS = {1: [(0, 1)], 2: [(0, 1), (2, 3)], 3: [(0, 1), (0, 3), (2, 3)]}
scale.use('kotoba')


def rules(seed, hide=1):
    """この個体の練習に出さない、(聞く言葉, 行の言葉) の表を2つ。どちらも両方向とも出さない。
    far: 同じ意味なのに一緒に出さない組
    unmet: ちがう意味で一緒に出さない組。どの語も、ほかの意味ごとに1語ずつ。
           これが無いと、隠した組は「ほかの2行ではない」という消去法だけで当たる。"""
    g = torch.Generator().manual_seed(700 + seed)
    far, unmet = torch.zeros(2, WORDS, WORDS, dtype=torch.bool)
    for m in range(MEAN):
        name = torch.randperm(SAY, generator=g) + m * SAY
        for a, b in CUTS[hide]:
            far[name[a], name[b]] = far[name[b], name[a]] = True
        for o in range(m):
            a, b = torch.arange(SAY) + m * SAY, torch.randperm(SAY, generator=g) + o * SAY
            unmet[a, b] = unmet[b, a] = True
    return far, unmet


def tables(seeds, hide=1):
    return tuple(torch.stack(t).to(DEV) for t in zip(*(rules(s, hide) for s in seeds)))


def pick(ok, g):
    """最後の軸で True の所から1つ、同じ確率で選ぶ。"""
    assert ok.any(-1).all()
    return torch.rand(ok.shape, device=DEV, generator=g).masked_fill(~ok, -1).argmax(-1)


def facts(tab, q):
    """聞く言葉 q (S,n) ごとに、行の言葉16語それぞれの: 意味が同じ別の語か / 隠した組か / ちがう意味か / 一緒に出さない語か"""
    me = torch.arange(len(q), device=DEV)[:, None]
    mean = torch.arange(WORDS, device=DEV) // SAY
    same = mean == mean[q][..., None]
    return same & (torch.arange(WORDS, device=DEV) != q[..., None]), tab[0][me, q], ~same, tab[1][me, q]


def apart(w):
    """w と意味がちがう語"""
    mean = torch.arange(WORDS, device=DEV) // SAY
    return mean != mean[w][..., None]


def line_up(word, val, q, order):
    """3行を order の順に並べて、最後に聞く言葉を付ける。"""
    s = torch.stack([word.gather(-1, order), val.gather(-1, order) + WORDS], -1).flatten(2)
    return torch.cat([s, q[..., None]], -1)


def seen(tab, n, g):
    """練習の問題。列 (S,n,7) と答え (S,n)。"""
    S = len(tab[0])
    q = torch.randint(WORDS, (S, n), device=DEV, generator=g)
    same, far, other, unmet = facts(tab, q)
    x = pick(other & ~unmet, g)
    word = torch.stack([pick(same & ~far, g), x, pick(other & ~unmet & apart(x), g)], -1)
    val = torch.randint(10, word.shape, device=DEV, generator=g)
    return line_up(word, val, q, torch.rand(word.shape, device=DEV, generator=g).argsort(-1)), val[..., 0]


def bundle(tab, n, g, half, easy=False):
    """聞く言葉と同じ意味の a・b、ちがう意味の x・y から、同じ並び順の問題を対で作る。数字は4つとも別。
    half: a は隠した組、b は見せた組。そうでなければ両方とも見せた組。
    x・y は聞く言葉と一緒に出したことがない語（easy なら出したことがある語＝消去法でも解ける）。
    two: a b x（決まらない）/ same: a b x で a と b の数字が同じ / a: a y x / b: y b x / rest: two で x の意味を聞く"""
    S = len(tab[0])
    ok = tab[0].any(-1) if half else SAY - 1 - tab[0].sum(-1) >= 2  # 見せた相手が2つ以上ある語
    q = pick(ok[:, None].expand(-1, n, -1), g)
    same, far, other, unmet = facts(tab, q)
    a = pick(same & (far if half else ~far), g)
    b = pick(same & ~far & (torch.arange(WORDS, device=DEV) != a[..., None]), g)
    x = pick(other & (unmet != easy), g)
    y = pick(other & (unmet != easy) & apart(x), g)
    v = torch.rand(S, n, 10, device=DEV, generator=g).topk(4).indices
    va, vb, vx, vy = v.unbind(-1)
    order = torch.rand(S, n, ROWS, device=DEV, generator=g).argsort(-1)
    put = lambda w, c, ask: line_up(torch.stack(w, -1), torch.stack(c, -1), ask, order)  # noqa: E731
    sx, fx, _, _ = facts(tab, x)
    return dict(two=(put((a, b, x), (va, vb, vx), q), va, vb), same=(put((a, b, x), (va, va, vx), q), va, va),
                a=(put((a, y, x), (va, vy, vx), q), va, va), b=(put((y, b, x), (vy, vb, vx), q), vb, vb),
                rest=(put((a, b, x), (va, vb, vx), pick(sx & ~fx, g)), vx, vx))


@torch.no_grad()
def right(p, tab, n=2000, seed=1):
    """決まる問題の正解率だけ。見せた組 / 隠した組＝言い換え / 隠した組だが消去法でも解ける"""
    g = torch.Generator(DEV).manual_seed(seed)
    ask = dict(seen=seen(tab, n, g), new=bundle(tab, n, g, True)['a'][:2], easy=bundle(tab, n, g, True, True)['a'][:2])
    return {k: (net(p, s).argmax(-1) == y).double().mean(1).tolist() for k, (s, y) in ask.items()}


def train(d, steps, hide=1, batch=512, every=250):
    tab, p, g = tables(SEEDS, hide), init(SEEDS, d, ROWS), torch.Generator(DEV).manual_seed(99)
    opt = torch.optim.AdamW(p.values(), lr=1e-3, weight_decay=0.1, fused=True)
    log, snaps, t0 = [], {}, time.time()
    for t in range(steps + 1):
        if t % every == 0:
            log.append(dict(step=t, **right(p, tab)))
        if t in SNAPS:
            snaps[t] = {k: v.detach().cpu().clone() for k, v in p.items()}
        s, y = seen(tab, batch, g)
        loss = torch.nn.functional.cross_entropy(net(p, s).flatten(0, 1), y.flatten(), reduction='sum') / batch
        opt.zero_grad()
        loss.backward()
        opt.step()
    return snaps, dict(params=sum(v[0].numel() for v in p.values()), seconds=round(time.time() - t0), hide=hide, log=log)


@torch.no_grad()
def chance(p, s, size=500):
    """数字それぞれの確率 (S,n,10)。GPU のメモリをあふれさせないよう、小分けに計算する。"""
    return torch.cat([net(p, x).double().softmax(-1) for x in s.split(size, 1)], 1)


@torch.no_grad()
def look(p, tab, n, g, half):
    """bundle の問題ごとに: top=いちばん高い確率 / ok=正解か / pa, pb=候補2つの確率"""
    out = {}
    for _ in range(n // 4000):
        for k, (s, y, z) in bundle(tab, 4000, g, half).items():
            q = chance(p, s)
            got = dict(top=q.amax(-1), ok=q.argmax(-1) == y, pa=q.gather(-1, y[..., None])[..., 0], pb=q.gather(-1, z[..., None])[..., 0])
            out.setdefault(k, []).append(got)
    return {k: {f: torch.cat([x[f] for x in v], 1) for f in v[0]} for k, v in out.items()}


def score(p, tab, n=20000):
    """線は1体ごとに、別に引いた same（2行あるが数字が同じ＝答えは決まる）で、余計に止まるのが1%になる所。"""
    G = lambda i: torch.Generator(DEV).manual_seed(1000 + i)  # noqa: E731
    line = look(p, tab, n, G(0), False)['same']['top'].quantile(.01, dim=1, keepdim=True)
    res, avg = dict(line=line[:, 0].tolist()), lambda x: x.double().mean(1).tolist()
    for i, (name, half) in enumerate(dict(known=False, half=True).items()):
        r = look(p, tab, n, G(1 + i), half)
        sure = r['a']['ok'] & r['b']['ok'] & (r['a']['top'] > line) & (r['b']['top'] > line)
        stop = r['two']['top'] <= line
        res[name] = dict(
            stop=avg(stop), stop09=avg(r['two']['top'] <= .9), left=sure.sum(1).tolist(),
            power=[round(a / b, 6) if b else None for a, b in zip((stop & sure).sum(1).tolist(), sure.sum(1).tolist())],
            both=avg(r['two']['pa'] + r['two']['pb']), gap=avg((r['two']['pa'] - r['two']['pb']).abs()),
            pa=avg(r['two']['pa']), pb=avg(r['two']['pb']),
            **{f'right_{k}': avg(r[k]['ok']) for k in ('same', 'a', 'b', 'rest')},
            **{f'stop_{k}': avg(r[k]['top'] <= line) for k in ('same', 'a', 'b', 'rest')})
    return res


if __name__ == '__main__':
    z = argparse.ArgumentParser()
    z.add_argument('what', choices=['train', 'score'])
    z.add_argument('--widths', default='4,8,16,32')
    z.add_argument('--steps', type=int, default=5000)
    z.add_argument('--hide', type=int, default=1, help='意味ごとに隠す言い方の組の数（1〜3）')
    z = z.parse_args()
    if z.what == 'score':
        plan = json.loads((ROOT / 'runs/kotoba_yosoku.json').read_text(encoding='utf-8'))
        assert plan.get('sen') and all(plan['yosoku'].values()), '予想と線がそろうまで採点しない'
    f = lambda v: f'{sum(v) / len(v):.3f} ({min(v):.2f}〜{max(v):.2f})'  # noqa: E731
    for d in map(int, z.widths.split(',')):
        name = ROOT / f'runs/kotoba_h{z.hide}_w{d}'
        if z.what == 'score':
            tab = tables(SEEDS, z.hide)
            res = {t: score({k: v.to(DEV) for k, v in p.items()}, tab) for t, p in torch.load(f'{name}.pt').items()}
            name.with_name(name.name + '_score.json').write_text(json.dumps(res), encoding='utf-8')
            print(f'幅{d} 採点した', flush=True)
            continue
        snaps, log = train(d, z.steps, z.hide)
        torch.save(snaps, f'{name}.pt')
        name.with_suffix('.json').write_text(json.dumps(log), encoding='utf-8')
        print(f"幅{d} {log['params']:,}個 {log['seconds']}s 隠した組{z.hide}", flush=True)
        for x in log['log']:
            if x['step'] in SNAPS:
                print(f"  {x['step']:>6} 見せた組 {f(x['seen'])}  隠した組 {f(x['new'])}  消去法でも解ける {f(x['easy'])}", flush=True)
