"""runs/ の結果を雛形に流し込み、1枚で完結する HTML を2つ作る。数字は全部 runs/ から計算する。

python build.py [出力先のフォルダ。既定は docs]
  page.html -> clock-1.html（実験ページ） / how.html -> how-it-works.html（解説ページ）
  parts.css・parts.js は両方のページに入る
"""
import glob
import json
import math
import pathlib
import re
import sys

import torch

import clock as c
import explain
import look
import mathml

HERO = 2  # 主役にする種(runs/main の3番目)


def rnd(xs, n=4):
    return [round(float(x), n) for x in xs]


def experiment(d):
    """両方のページが使うデータと、輪を写す面。"""
    log = explain.read('main')['log']
    lk = look.look('runs/main')
    B = look.basis()
    ks = [k for k in sorted(lk[HERO]['freqs']) if lk[HERO]['power'][k - 1] > 0.1]  # はっきりした輪だけ
    cut = look.surgery(explain.model(d, HERO), c.table()[1], c.split(d['cfg']['seeds'][HERO], d['cfg']['frac'])[1], B, ks)
    pair = explain.read('pair')  # 主役と同じ種・同じ問題で、重み減衰だけ切った対照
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
        name = pathlib.Path(path).stem
        r = explain.read(name)
        cfg = r['cfg']
        for i, (s, w) in enumerate(zip(cfg['seeds'], cfg['wds'])):
            g = explain.grok_step(r['log'], i)
            if w and not (name == 'main' and s == 0):  # 種0は延長した late の方を使う
                sweep.append(dict(frac=cfg['frac'], seed=s, step=g, ran=r['log'][-1]['step']))
    x = lk[HERO]
    return dict(P=c.P, n_params=sum(v[0].numel() for v in d['p'].values()), n_train=round(c.P ** 2 * 0.3),
                n_all=c.P ** 2, ks=ks, steps=steps, frames=frames, curves=curves, power=rnd(x['power']),
                power0=rnd(look.power(d['snaps'][0][HERO], B)), sweep=sweep, grok=explain.grok_step(log, HERO),
                cut=cut), planes


def fill(src, out, data, facts=None):
    """雛形 src に部品・データ・本文の数字 {{名前}} を入れて out へ書く。"""
    def text(path):
        return pathlib.Path(path).read_text(encoding='utf-8')

    html = text(src)
    if facts:
        body = re.sub(r'<(script|style)>.*?</\1>|<[^>]+>|\s|\\[A-Za-z]+', '', html, flags=re.S)
        facts = facts | dict(minutes=math.ceil(len(body) / 400 / 5) * 5)  # 式を追いながら1分に400字読むとして、5分きざみ
        used = set(re.findall(r'\{\{(\w+)\}\}', html))
        assert used <= set(facts), f'計算していない数字: {used - set(facts)}'
        html = mathml.convert(re.sub(r'\{\{(\w+)\}\}', lambda m: str(facts[m[1]]), html))
        print(out, len(body), '字', {k: facts[k] for k in sorted(used)})
    html = html.replace('/*CSS*/', text('parts.css').rstrip()).replace('/*PARTS*/', text('parts.js').rstrip())
    out.write_text(html.replace('/*DATA*/null', json.dumps(data, separators=(',', ':'))), encoding='utf-8', newline='\n')


def main(out):
    d = torch.load('runs/main.pt', weights_only=True)
    data, planes = experiment(d)
    print({k: v for k, v in data.items() if k not in ('frames', 'curves', 'power', 'power0', 'steps')})
    fill('page.html', out / 'clock-1.html', data)
    fill('how.html', out / 'how-it-works.html', data | explain.figures(d, data, planes, HERO), explain.facts(d, data, HERO))


if __name__ == '__main__':
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'docs'))
