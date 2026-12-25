"""runs/ の結果を page.html の雛形に流し込み、1枚で完結する HTML を作る。数字は全部ここで runs/ から計算する。"""
import glob
import json
import sys

import torch

import clock as c
import look

HERO = 2  # 主役にする種(runs/main の3番目)


def rnd(xs, n=4):
    return [round(float(x), n) for x in xs]


def grok_step(log, i, thr=0.99):
    return next((r['step'] for r in log if r['test_acc'][i] > thr), None)


def main(out):
    d = torch.load('runs/main.pt', weights_only=True)
    with open('runs/main.json', encoding='utf-8') as f:
        log = json.load(f)['log']
    lk = look.look('runs/main')
    B = look.basis()
    ks = [k for k in sorted(lk[HERO]['freqs']) if lk[HERO]['power'][k - 1] > 0.1]  # はっきりした輪だけ
    cut = look.surgery({k: v[HERO:HERO + 1] for k, v in d['p'].items()}, c.table()[1],
                       c.split(d['cfg']['seeds'][HERO], d['cfg']['frac'])[1], B, ks)
    with open('runs/pair.json', encoding='utf-8') as f:  # 主役と同じ種・同じ問題で、重み減衰だけ切った対照
        pair = json.load(f)
    assert pair['cfg']['seeds'] == [d['cfg']['seeds'][HERO]] and pair['cfg']['wds'] == [0.0]
    last = max(d['snaps'])
    # 見る向きは学習後のモデルで決めて全時点で固定する(向きを時点ごとに選ぶと、無い円が見えてしまう)
    planes = []
    for k in ks:
        E = d['snaps'][last][HERO].double()
        u = torch.linalg.qr((B[2 * k - 1:2 * k + 1] @ E).T).Q
        planes.append(u)
    frames, steps = [], [s for s in sorted(d['snaps']) if s % 200 == 0]
    for s in steps:
        E = d['snaps'][s][HERO].double()
        E = E - E.mean(0)
        frames.append([[rnd(q, 2) for q in (E @ u)] for u in planes])
    curves = dict(step=[r['step'] for r in log],
                  train=rnd([r['train_acc'][HERO] for r in log]), test=rnd([r['test_acc'][HERO] for r in log]),
                  nowd=rnd([r['test_acc'][0] for r in pair['log']]))
    curves['share'] = rnd([sum(look.power(d['snaps'][r['step']][HERO], B)[k - 1].item() for k in ks) for r in log])
    sweep = []
    for path in sorted(glob.glob('runs/frac_*.json')) + glob.glob('runs/main.json') + glob.glob('runs/late.json'):
        with open(path, encoding='utf-8') as f:
            r = json.load(f)
        cfg = r['cfg']
        for i, (s, w) in enumerate(zip(cfg['seeds'], cfg['wds'])):
            g = grok_step(r['log'], i)
            if w and not (path == 'runs/main.json' and s == 0):  # 種0は延長した late の方を使う
                sweep.append(dict(frac=cfg['frac'], seed=s, step=g, ran=r['log'][-1]['step']))
    x = lk[HERO]
    data = dict(P=c.P, n_params=sum(v[0].numel() for v in d['p'].values()), n_train=round(c.P ** 2 * 0.3),
                n_all=c.P ** 2, ks=ks, steps=steps, frames=frames, curves=curves, power=rnd(x['power']),
                power0=rnd(look.power(d['snaps'][0][HERO], B)), sweep=sweep, grok=grok_step(log, HERO),
                cut=cut)
    with open('page.html', encoding='utf-8') as f:
        html = f.read()
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(html.replace('/*DATA*/null', json.dumps(data, separators=(',', ':'))))
    print({k: v for k, v in data.items() if k not in ('frames', 'curves', 'power', 'power0', 'steps')})
    print('KB', len(json.dumps(data)) // 1024)


if __name__ == '__main__':
    main(sys.argv[1])
