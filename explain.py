"""解説ページ(how.html)だけが使う数字と図のデータを、runs/ から計算する。"""
import base64
import json
import math

import torch

import clock as c
import look

A, B_ = 100, 30  # 本文で通して使う例: 100時の30時間後


def read(name):
    with open(f'runs/{name}.json', encoding='utf-8') as f:
        return json.load(f)


def pct(x, n=None):
    """parts.js の pct と同じ丸め。n を渡すと小数の桁を決める。"""
    return f'{x * 100:.{(1 if 0 < x < .1 else 0) if n is None else n}f}%'


def comma(x):
    return f'{x:,}'


def grok_step(log, i, thr=0.99):
    return next((r['step'] for r in log if r['test_acc'][i] > thr), None)


def model(d, i):
    return {k: v[i:i + 1] for k, v in d['p'].items()}


def figures(d, data, planes, hero):
    """図のデータ。"""
    basis, p = look.basis(), model(d, hero)
    E = p['E'][0, :c.P].double()
    E = E - E.mean(0)
    only = look.embed_waves(E, basis, data['ks'])
    tr, te = c.split(d['cfg']['seeds'][hero], d['cfg']['frac'])
    assert A * c.P + B_ in set(te.tolist()), '例の問題には、学習で見せていない物を使う'
    with torch.no_grad():
        score = c.forward(p, torch.tensor([[[A, B_]]]))[0, 0]
    assert score.argmax() == (A + B_) % c.P
    seen = torch.zeros(c.P ** 2 + 7, dtype=torch.long)
    seen[tr] = 1
    seen = seen[:len(seen) // 8 * 8].view(-1, 8) @ (2 ** torch.arange(7, -1, -1))  # 8問ずつ1バイトに詰める

    def rnd(xs, n=2):
        return [round(float(x), n) for x in xs]

    return dict(seen=base64.b64encode(bytes(seen.tolist())).decode(), e100=rnd(p['E'][0, A]), score=rnd(score),
                norm=rnd([r['norm'][hero] for r in read('main')['log']], 1),
                norm0=rnd([r['norm'][0] for r in read('pair')['log']], 1),
                cutE=[[[rnd(q) for q in x @ u] for u in planes] for x in (E, only, E - only)])


def rows(table):
    return ''.join('<tr>' + ''.join(f'<td>{x}</td>' for x in r) + '</tr>' for r in table)


def minus(x, n):
    return f'{x:.{n}f}'.replace('-', '−')


def one_knob():
    """2章: 答え 2w・正解 6・誤差 (2w-6)^2 を、傾きの 0.05 倍ずつ動かす。"""
    w, out = 1.0, []
    for i in range(4):
        L, g = (2 * w - 6) ** 2, 4 * (2 * w - 6)
        nxt = w - 0.05 * g
        out.append((i + 1, f'{w:.3f}', f'{2 * w:.3f}', f'{L:.3f}', minus(g, 3), f'{nxt:.3f}'))
        w = nxt
    return rows(out)


def one_knob_end():
    """4回動かしたあとの誤差。ずれは1回ごとに0.6倍になる。"""
    return f'{(-4 * 0.6 ** 4) ** 2:.3f}'


def slope_by_step():
    """2章: つまみ1から h だけ増やしたときの、誤差の変化の割合。"""
    out = []
    for h, n in ((0.1, 2), (0.01, 4), (0.001, 6), (0.0001, 8)):
        L = (2 * (1 + h) - 6) ** 2
        out.append((f'{h:.{n // 2}f}', f'{L:.{n}f}', minus(L - 16, n), minus((L - 16) / h, n // 2)))
    return rows(out)


def twelve():
    """12時間の時計の、手計算の例。点は小数第2位に丸め、丸めた数で計算を続ける。"""
    def r2(x):
        return round(x, 2) + 0.0

    def show(x):
        return minus(x, 2).rstrip('0').rstrip('.') if x else '0'

    pts = [(r2(math.cos(math.radians(30 * n))), r2(math.sin(math.radians(30 * n)))) for n in range(12)]
    ys = [y for _, y in pts]  # 作った点 (0, 1) との内積は、候補の縦の位置
    es = [r2(math.exp(y)) for y in ys]
    # 本文の手計算に書いた小計・確率と合うこと
    assert [r2(sum(es[i:i + 3])) for i in (0, 3, 6, 9)] == [5.04, 6.76, 2.03, 1.40] and r2(es[3] / sum(es)) == 0.18
    f = dict(table12=rows([(n, f'{30 * n}度', show(x), show(y)) for n, (x, y) in enumerate(pts)]),
             prob12=''.join(f'<tr{" class=now" if n == 3 else ""}><td>{n}時</td><td>{show(y)}</td><td>{e:.2f}</td><td>{e / sum(es):.2f}</td></tr>' for n, (y, e) in enumerate(zip(ys, es))))
    for m in (5, 10):
        q = [math.exp(m * math.sin(math.radians(30 * n))) for n in range(12)]
        f[f'p{m}'] = pct(max(q) / sum(q))
    return f


def facts(d, data, hero):
    """本文に入れる数字。名前 -> 表示する文字。"""
    main, pair, late, few = (read(n) for n in ('main', 'pair', 'late', 'frac_0.2'))
    basis, ks, P, p, g, cfg = look.basis(), data['ks'], c.P, model(d, hero), data['grok'], main['cfg']
    y = c.table()[1]
    tr, te = c.split(cfg['seeds'][hero], cfg['frac'])

    def at(run, i, key, step):
        return next(r for r in run['log'] if r['step'] == step)[key][i]

    def full(key):
        return comma(next(r['step'] for r in main['log'] if r[key][hero] >= 1))

    f = dict(P=P, last=P - 1, n_params=comma(data['n_params']), n_all=comma(data['n_all']), n_train=comma(data['n_train']),
             n_test=comma(len(te)), D=c.D, H=c.H, M=c.M, chance=pct(1 / P), run=comma(cfg['steps']),
             grok=comma(g), memo=full('train_acc'), full=full('test_acc'), tr0=pct(at(main, hero, 'train_acc', 0)))
    f |= dict(gdrows=one_knob(), hrows=slope_by_step(), gd_last=one_knob_end()) | twelve()

    # つまみの内訳: 行列の名前(本文の記号)・段・大きさ
    table = [('E', '埋め込みの表（113個の数字と「＝」）'), ('pos', '何番目かの印'), ('Q', '探し物を作る（4組）'), ('K', '名札を作る（4組）'), ('Vv', '中身を作る（4組）'),
             ('O', '集めた物を128個に戻す（4組）'), ('W1', '512個に広げる'), ('b1', '曲げる場所をずらす'), ('W2', '128個に戻す'), ('b2', '戻したあとに足す'), ('U', '候補に点をつける')]
    size = {k: v[0].numel() for k, v in d['p'].items()}
    assert set(size) == {k for k, _ in table} and sum(size.values()) == data['n_params']
    f['paramrows'] = rows([(w, ' × '.join(map(str, d['p'][k].shape[1:])), comma(size[k])) for k, w in table] + [('<b>合計</b>', '', f"<b>{f['n_params']}</b>")])

    # 例の1問(100時の30時間後)の、割合・点・確率
    with torch.no_grad():
        out, _, att = c.forward(p, torch.tensor([[[A, B_]]]), cache=True)
    f['headrows'] = rows([(h + 1, *(f'{x:.3f}' for x in att[0, h, 0])) for h in range(c.H)])
    top = out[0, 0].double().topk(2)
    gap = (top.values[0] - top.values[1]).item()
    f |= dict(y1=f'{top.values[0]:.2f}', y2=f'{top.values[1]:.2f}', c2=top.indices[1].item(), ygap=f'{gap:.2f}', yratio=f'{math.exp(gap) / 1e4:,.0f}万')
    f |= dict(ln=f'{math.log(P):.2f}', l0=f"{at(main, hero, 'train_loss', 0):.2f}", lt1000=f"{at(main, hero, 'test_loss', 1000):.1f}")

    def small(x):
        return f'{x:.2f}' if x >= 0.01 else f'{x:.7f}'

    f['lossrows'] = rows([(comma(s), small(at(main, hero, 'train_loss', s)), small(at(main, hero, 'test_loss', s))) for s in (0, 200, 1000, 5000, g, 10000)])
    f['relurows'] = rows([(minus(u, 0), minus(v, 0), minus(max(0, u + v) + max(0, -u - v) - 1, 0), minus(u * v, 0)) for u in (1, -1) for v in (1, -1)])

    # 学習の途中
    share = dict(zip(data['curves']['step'], data['curves']['share']))
    for s, name in ((0, '0'), (200, '200'), (1000, '1000'), (4000, '4000'), (5000, '5000'), (6000, '6000'), (g, 'g'), (10000, 'e')):
        f['te' + name] = pct(at(main, hero, 'test_acc', s))
        f['sh' + name] = pct(share[s])
        f['nm' + name] = f"{at(main, hero, 'norm', s):.1f}"
        f['np' + name] = f"{at(pair, 0, 'norm', s):.1f}"

    # 忘れる力の有無(2組)。組の中は、最初のつまみも見せた問題も同じ（学習前の間違いの大きさが一致する）
    same = math.isclose
    assert cfg['lr'] * cfg['wds'][hero] == 0.001  # 本文の「0.1%」
    assert pair['cfg']['wds'] == [0.0] and same(at(pair, 0, 'test_loss', 0), at(main, hero, 'test_loss', 0))
    assert late['cfg']['wds'] == [1.0, 0.0] and same(at(late, 0, 'test_loss', 0), at(late, 1, 'test_loss', 0))
    lg = grok_step(late['log'], 0)
    f |= dict(pair_te=pct(at(pair, 0, 'test_acc', 10000)), late=comma(lg), late_te=pct(at(late, 1, 'test_acc', lg)),
              second=comma(grok_step(main['log'], 1)), keep1000=f'{0.999 ** 1000:.3f}')

    # 教える量
    for q in {x['frac'] for x in data['sweep']}:
        st = sorted(x['step'] for x in data['sweep'] if x['frac'] == q and x['step'])
        f[f'q{round(q * 100)}'] = f'{comma(st[0])}〜{comma(st[-1])}回' if st else 'なし'
    end = few['log'][-1]
    f |= dict(models=len(data['sweep']), few_run=comma(end['step']), few_lo=pct(min(end['test_acc'])), few_hi=pct(max(end['test_acc'])))

    # どこを見るかの割合と、左右を入れ替えただけの問題の割合
    with torch.no_grad():
        att = c.forward(p, c.table()[0][None], cache=True)[2][0].mean((0, 1))
    seen = set(tr.tolist())
    f |= dict(att_a=pct(att[0]), att_b=pct(att[1]), att_eq=pct(att[2]),
              swap=pct(sum((i % P) * P + i // P in seen for i in te.tolist()) / len(te)))

    # 輪を抜く・残す
    def cut(i, freqs):
        return look.surgery(model(d, i), y, c.split(cfg['seeds'][i], cfg['frac'])[1], basis, freqs)

    one = [cut(hero, [k])['only_ring'] for k in ks]
    two = [cut(hero, [k for k in ks if k != q])['only_ring'] for q in ks]
    pw = look.power(d['p']['E'][1, :P], basis)
    ks1 = [k for k in range(1, P // 2 + 1) if pw[k - 1] > 0.1]
    x = cut(1, ks1)
    assert len(ks) == len(ks1) == 3
    f |= dict(one=f'{pct(min(one))}〜{pct(max(one))}', two=f'{pct(min(two))}〜{pct(max(two))}', ks1='・'.join(map(str, ks1)),
              cut=pct(data['cut']['no_ring']), keep=pct(data['cut']['only_ring']), cut_rnd=pct(data['cut']['no_random']),
              cut1=pct(x['no_ring']), keep1=pct(x['only_ring'], 1), cut1_rnd=pct(x['no_random']))

    # 輪の上の点が、等間隔の角度からどれだけずれているか。回る向きは写す面しだいなので、合うほうを使う
    off = []
    for i, k in enumerate(ks):
        q = torch.tensor(data['frames'][-1][i], dtype=torch.float64)
        ph, t = torch.atan2(q[:, 1], q[:, 0]), 2 * torch.pi * k * torch.arange(P) / P
        z = [torch.exp(1j * (ph - s * t)) for s in (1, -1)]
        off.append(min((v / v.mean()).angle().abs().mean().item() for v in z))
        if i == 0:  # 1つ目の輪で、0→30 と 100→17 の回転を実際の点から測る
            turn = [abs(math.degrees(torch.exp(1j * (ph[v] - ph[u])).angle().item())) for u, v in ((0, B_), (A, (A + B_) % P))]
            f |= dict(turn_a=f'{turn[0]:.0f}', turn_b=f'{turn[1]:.0f}')
    f['off'] = f'{math.degrees(sum(off) / len(off)):.1f}'

    # ここから下は測定でなく計算: 例の角度と、波を重ねたときに2番目に高い所
    u = 360 / P
    f |= dict(one_deg=f'{u:.1f}', a_deg=f'{A * u:.1f}', b_deg=f'{B_ * u:.1f}', ab_deg=f'{(A + B_) * u:.1f}',
              r_deg=f'{(A + B_) * u - 360:.1f}', k_deg=f'{ks[0] * u:.1f}')
    f |= dict(w130=f'{130 * ks[0] * u:.1f}', w17=f'{17 * ks[0] * u:.1f}', turn_t=f'{ks[0] * B_ * u - 360:.0f}',
              c13=f'{math.cos(2 * math.pi * ks[1] * 28 / P):.2f}', rand3=pct(3 / 56))
    for m in (1, 2, 3):
        f[f'w{m}'] = f'{max(sum(math.cos(2 * math.pi * k * x / P) for k in ks[:m]) / m for x in range(1, P)):.3f}'
    # 出口の点数を波に分けた結果(look.py が測った物)
    out = read('main_look')[hero]
    assert out['freqs'] == [4, 13, 28, 56]  # 本文に書いた回転数
    f |= dict(out_share=pct(out['logit_var_by_key'], 1), out_only=pct(out['only_key']), out_cut=pct(out['without_key']), p56=pct(out['power'][55]))
    return f
