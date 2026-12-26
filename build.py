"""runs/ の結果を雛形に流し込み、1枚で完結する HTML を3つ作る。数字は全部 runs/ から計算する。

python build.py [出力先のフォルダ。既定は docs]
  story.html -> story.html（はじめに読むお話） / page.html -> clock-1.html（実験ページ） / how.html（枠）・how/*.txt（原稿）・how.js・gofun.js（図）・fold.js（章の開け閉め） -> how-it-works.html（解説ページ）
  parts.css・parts.js は両方のページに入る。board.css・board.js（公開した版の表示と、質問・独り言）はお話のページだけ
  editor.js・editor.css・vendor/easymde -> editor.js（作者が「編集する」を押したときだけ読む編集の画面）
"""
import glob
import hashlib
import json
import pathlib
import re
import sys

import torch

import clock as c
import explain
import look
import mathml
import steps

HERO = 2  # 主役にする種(runs/main の3番目)
PUB = 'https://mushataku.github.io/pub/'
PUBLIC = {'clock-1.html': PUB + 'mini-llm-clock-d14531f345fe.html', 'story.html': PUB + 'mini-llm-how-c9fc75e5b000.html',
          'how-it-works.html': PUB + 'mini-llm-math-7b41e0d95c26.html'}  # 公開先ではページの名前が違う
EDITOR = 'mini-llm-editor-c9fc75e5b000.js'  # 公開先での editor.js の名前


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


def text(path):
    return pathlib.Path(path).read_text(encoding='utf-8')


def numbers():
    """runs/ から計算した値。入力とコードが前と同じなら、前に計算した物を使う（ページの文だけを直すときに待たないため）。"""
    src = sorted(glob.glob('runs/*.json')) + ['clock.py', 'look.py', 'explain.py', 'build.py', 'runs/main.pt']
    key = hashlib.sha256(b''.join(hashlib.sha256(pathlib.Path(p).read_bytes()).digest() for p in src)).hexdigest()
    kept = pathlib.Path('runs/numbers.cache')
    if kept.exists():
        old = json.loads(kept.read_text(encoding='utf-8'))
        if old['key'] == key:
            return old
    d = torch.load('runs/main.pt', weights_only=True)
    data, planes = experiment(d)
    new = dict(key=key, data=data, figures=explain.figures(d, data, planes, HERO), facts=explain.facts(d, data, HERO))
    kept.write_text(json.dumps(new), encoding='utf-8')
    return new


def manuscript(facts):
    """解説ページ: 原稿に数字を入れ、式とステップを組み立てて、雛形にはめる。"""
    src = '\n'.join(text(p) for p in sorted(glob.glob('how/*.txt')))
    used = set(re.findall(r'\{\{(\w+)\}\}', src + text('how.html')))
    assert used <= set(facts) | {'minutes', 'n_step', 'n_ch'}, f'計算していない数字: {used - set(facts)}'
    if set(facts) - used:
        print('使っていない数字:', sorted(set(facts) - used))

    def put(s, table):
        return re.sub(r'\{\{(\w+)\}\}', lambda m: str(table[m[1]]), s)

    course, body, all_steps = steps.render(put(src, facts))
    letters = len(re.sub(r'<[^>]+>|\s|\\[A-Za-z]+', '', body))
    facts = facts | dict(minutes=round(letters / 400 / 10) * 10, n_step=len(all_steps), n_ch=body.count('<details class="ch">'))  # 式を追いながら1分に400字読むとして、10分きざみ
    print('5分コース', len(re.sub(r'<[^>]+>|\s', '', course)), '字、本文', letters, '字', len(all_steps), 'ステップ')
    page = put(text('how.html'), facts).replace('<!--COURSE-->', course).replace('<!--STEPS-->', body)
    # 式のすぐあとの句読点が、次の行の頭へ落ちないようにする
    page = re.sub(r'(<math>(?:(?!</math>).)*</math>)([、。）」]+)', r'<span class="nb">\1\2</span>', mathml.convert(page), flags=re.S)
    return page.replace('/*FIGURES*/', '\n'.join(text(p).rstrip() for p in ('how.js', 'gofun.js', 'fold.js')))


def story(n):
    """お話のページ: 文に数字を入れ、図に使うデータだけを添える。"""
    d, f = n['data'], n['facts']
    c = d['curves']
    others = sorted(q['step'] for q in d['sweep'] if q['frac'] == .3 and q['seed'] != HERO)
    assert len(others) == 2
    table = f | dict(P=d['P'], last=d['P'] - 1, k=d['ks'][0], nowd=f"{c['nowd'][-1] * 100:.1f}%", others='回と'.join(f'{s:,}' for s in others),
                     times=int(f['full'].replace(',', '')) // int(f['memo']))
    html = re.sub(r'\{\{(\w+)\}\}', lambda m: str(table[m[1]]), text('story.html'))
    return html, dict(P=d['P'], k=d['ks'][0], step=c['step'], train=c['train'], test=c['test'], nowd=c['nowd'], steps=d['steps'], ring=[x[0] for x in d['frames']])


def public_copy(src, out):
    """公開用の写し。ページどうしのリンクだけ、公開先の名前に替える。"""
    html = text(src)
    for name, url in PUBLIC.items():
        html = html.replace(f'href="{name}', f'href="{url}')
    html = html.replace("s.src='editor.js?", f"s.src='{EDITOR}?")
    out.write_text(html, encoding='utf-8', newline='\n')


def editor(out):
    """編集の画面を1つの JS にまとめる。返すのは中身の印（直したときに、ブラウザが古い控えを使わないように URL に付ける）。"""
    css = json.dumps(text('vendor/easymde/easymde.min.css') + text('editor.css'))
    js = '\n'.join(['/* EasyMDE (MIT License, vendor/easymde/LICENSE) https://github.com/Ionaru/easy-markdown-editor */',
                    f"document.head.append(Object.assign(document.createElement('style'),{{textContent:{css}}}));",
                    text('vendor/easymde/easymde.min.js').rstrip(), text('editor.js')])
    out.write_text(js, encoding='utf-8', newline='\n')
    return hashlib.sha256(js.encode()).hexdigest()[:8]


def fill(html, out, data):
    """部品とデータを入れて書く。"""
    for mark, part in (('/*CSS*/', 'parts.css'), ('/*PARTS*/', 'parts.js'), ('/*BOARDCSS*/', 'board.css'), ('/*BOARD*/', 'board.js')):
        html = html.replace(mark, text(part).rstrip())
    out.write_text(html.replace('/*DATA*/null', json.dumps(data, separators=(',', ':'))), encoding='utf-8', newline='\n')


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    n = numbers()
    fill(text('page.html'), out / 'clock-1.html', n['data'])
    how = out / 'how-it-works.html'
    fill(manuscript(n['facts']), how, n['data'] | n['figures'])
    page, data = story(n)
    fill(page, out / 'story.html', data)
    html, version = text(out / 'story.html'), editor(out / 'editor.js')
    assert "s.src='/*EDITOR*/'" in html
    (out / 'story.html').write_text(html.replace("s.src='/*EDITOR*/'", f"s.src='editor.js?v={version}'"), encoding='utf-8', newline='\n')
    public_copy(how, out / 'how-public.html')
    public_copy(out / 'story.html', out / 'story-public.html')


if __name__ == '__main__':
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'docs'))
