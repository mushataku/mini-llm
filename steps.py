"""解説ページの原稿(how/*.txt)を HTML に変える。原稿は行の頭の # で始まる札と、ふつうの文でできている。

#ch 名前 | 短い名 | 見出し | 段(0〜2) | この章で分かること
#step 名前 | 新しく出す物 | 見出し
#tatoe 文 / #wakaru 文 / #owari 文      たとえ・ワカルでは・ここまでで分かったこと
#fig 名前 | 題 | 札 | 説明   〜 #end    中が空なら、how.js が描く箱になる
#calc 題                     〜 #end    1行に「式 | 何をしたか」。2行目からは = ≒ → で始める
#pair 題                     〜 #end    数字の式・文字の式・「文字:これは何か」の3行。& で位置をそろえる（波かっこの中の & は行列の区切り）
#more 題                     〜 #endmore 折りたたみ
#card 題                                5分コースの1枚（how/0-gofun.txt だけ）
#memo 札 | 文                           「なぜ」の、どこまで確かめたか
#to 名前                                5分コースから、くわしい章・ステップへのリンク
見出しの / は、折り返してよい所。式の中の * は ×。
"""
import html
import re

import mathml

GROUPS = ['学び方', 'ワカルの計算', '分かったこと']
KINDS = {'人': '人が値を決めた例。学習で得た値ではありません', '測': 'ワカルを測った値',
         '考': '考え方の図。測った物ではありません', '計': '式から計算した図。ワカルを測った物ではありません'}


def math(src):
    out = mathml.inline(src.strip().replace('*', r'\times '))
    # かっこは伸ばさない（右肩の数がつくと開き側だけが伸びる）。行列のかっこは伸ばす
    return re.sub(r'(?<!</mtable>)<mo>([()])</mo>(?!<mtable)', r'<mo stretchy="false">\1</mo>', out)


def fold(title):
    return title.strip().replace('/', '<wbr>')


def plain(title):
    return title.strip().replace('/', '')


def calc(title, rows):
    out = [f'<div class="calc"><p class="lab">手計算{"：" + title if title else ""}</p>']
    for i, row in enumerate(rows):
        src, _, why = row.partition('|')
        rel, src = '', src.strip()
        if i == 0 and ' = ' in src:
            name, src = src.split(' = ', 1)
            out.append(f'<p class="lhs">{html.escape(name)}</p>')
        elif i:
            rel, src = src[0], src[1:]
            assert rel in '=≒→', f'手計算の2行目からは = ≒ → で始める: {row}'
        out.append(f'<div class="ln"><span class="rel">{rel}</span><span class="ex">{math(src)}</span><span class="why">{why.strip()}</span></div>')
    return ''.join(out) + '</div>'


def pair(title, rows):
    """数字の式の真下に文字の式を置き、文字から線を引いて名前を書く。右半分の名前は上、左半分は下に出す（線と名前が重ならない）。"""
    nums, lets = ([c.strip() for c in re.split(r'&(?![^{]*[}])', r)] for r in rows[:2])
    assert len(nums) == len(lets), rows
    names = [x.split(':', 1) for r in rows[2:] for x in r.split(' | ')]
    at = sorted((lets.index(k.strip()), v.strip()) for k, v in names)
    n = len(lets)
    down, up = [x for x in at if x[0] < (n - 1) / 2], [x for x in at if x[0] >= (n - 1) / 2]
    top = len(up)
    out = []

    def put(tag, row, col, body=''):
        out.append(f'<span class="{tag}" style="grid-row:{row};grid-column:{col}">{body}</span>')

    for r, (j, v) in enumerate(reversed(up), 1):
        put('up', r, f'1/{2 * j + 3}', f'{math(lets[j])}<span>{v}</span>')
        if r < top:
            put('ul', f'{r + 1}/{top + 1}', 2 * j + 2)
    for j, (a, b) in enumerate(zip(nums, lets)):
        put('nu', top + 1, f'{2 * j + 2}/span 2', math(a))
        put('le', top + 2, f'{2 * j + 2}/span 2', math(b))
    for r, (j, v) in enumerate(reversed(down)):
        if r:
            put('dl', f'{top + 3}/{top + 3 + r}', 2 * j + 3)
        put('dn', top + 3 + r, f'{2 * j + 3}/-1', f'{math(lets[j])}<span>{v}</span>')
    head = f'<p class="lhs">{title}</p>' if title else ''
    return (f'<div class="pair"><p class="lab">式：上が数字、下が文字</p>{head}'
            f'<div class="pg" style="grid-template-columns:minmax(0,1fr) repeat({2 * n},auto) minmax(0,1fr)">' + ''.join(out) + '</div></div>')


def figure(args, body):
    name, title, kind, cap = (args + ['', '', ''])[:4]
    inner = '\n'.join(body) if body else f'<div class="draw" id="{name}"></div>'
    tag = f'<p class="kind">{KINDS[kind]}</p>' if kind else ''
    return f'<figure><p class="ft">{title}</p>{inner}{tag}' + (f'<figcaption>{cap}</figcaption>' if cap else '') + '</figure>'


def link(name, chs, steps):
    """章かステップの名前 -> 「詳しく」のリンク。題は、飛び先の見出しから取る。"""
    ch = next((i for i, c in enumerate(chs) if c['name'] == name), None)
    if ch is None:
        n, s = next((n, s) for n, s in enumerate(steps, 1) if s['name'] == name)
        where = f'{s["ch"]}章のステップ{n}「{s["title"]}」'
    else:
        where = f'{ch + 1}章「{plain(chs[ch]["title"])}」'
    return f'<p class="to"><a href="#{name}">詳しく：{where}</a></p>'


TO = '#to '  # 飛び先の題は、章を全部読んでから入れる
LABELS = {'#tatoe': 'たとえ', '#wakaru': 'ワカルでは', '#owari': 'ここまでで分かったこと'}


def parse(text):
    """原稿 -> (章より前にある5分コース, 章の一覧, ステップの一覧)。"""
    front, chs, steps, lines, i = [], [], [], [x.strip() for x in text.splitlines()], 0
    while i < len(lines):
        s = lines[i]
        i += 1
        if not s:
            continue
        tag, _, rest = s.partition(' ') if s[0] == '#' else ('', '', s)
        args = [x.strip() for x in rest.split(' | ')]
        if tag == '#ch':
            chs.append(dict(name=args[0], short=args[1], title=args[2], group=int(args[3]), gain=args[4], body=[]))
            continue
        out = chs[-1]['body'] if chs else front
        if tag == '#step':
            steps.append(dict(name=args[0], new=args[1], title=plain(args[2]), ch=len(chs)))
            out.append(f'<h3 id="{args[0]}"><span class="no">ステップ{len(steps)}</span> {fold(args[2])}</h3>')
        elif tag in LABELS:
            out.append(f'<p class="{tag[1:]}"><b class="lab">{LABELS[tag]}</b>{rest}</p>')
        elif tag in ('#fig', '#calc', '#pair'):
            j = lines.index('#end', i)
            body, i = [x for x in lines[i:j] if x], j + 1
            out.append(figure(args, body) if tag == '#fig' else (calc if tag == '#calc' else pair)(rest, body))
        elif tag == '#card':
            out.append(f'<h3>{fold(rest)}</h3>')
        elif tag == '#memo':
            out.append(f'<p class="memo"><b class="lab">{args[0]}</b>{args[1]}</p>')
        elif tag == '#to':
            out.append(TO + rest)
        elif tag == '#more':
            out.append(f'<details class="more"><summary>もっと詳しく：{rest}</summary>')
        elif tag == '#endmore':
            out.append('</details>')
        else:
            assert not tag, f'知らない札: {s}'
            out.append(s if s[0] == '<' else f'<p>{s}</p>')
    return front, chs, steps


def chart(chs, now):
    """章の頭に出す地図。いまの段の章だけを並べる。"""
    g = chs[now]['group']
    top = ''.join(f'<b>{x}</b>' if i == g else f'<span>{x}</span>' for i, x in enumerate(GROUPS))
    row = ''.join(f'<li{" aria-current=true" if i == now else ""}><a href="#{c["name"]}">{c["short"]}</a></li>' for i, c in enumerate(chs) if c['group'] == g)
    return f'<div class="map" role="navigation" aria-label="全体の地図" data-chrome><p>{top}</p><ol>{row}</ol></div>'


def ends(chs, now):
    """章の終わり: 次の章へ進むか、一覧へ戻る。"""
    go = f'<a class="open" href="#{chs[now + 1]["name"]}">次は{now + 2}章：{plain(chs[now + 1]["title"])}</a>' if now + 1 < len(chs) else ''
    return f'<p class="ends" data-chrome>{go}<a class="shut" href="#list">この章を閉じて、一覧へ戻る</a></p>'


def render(text):
    """原稿 -> (5分コース, 折りたたんだ章, ステップの一覧)"""
    front, chs, steps = parse(text)
    body = []
    for i, c in enumerate(chs):
        mine = [n for n, s in enumerate(steps, 1) if s['ch'] == i + 1]
        span = f'<span class="n">ステップ{mine[0]}' + (f'〜{mine[-1]}' if mine[1:] else '') + '</span>' if mine else ''
        if not i or c['group'] != chs[i - 1]['group']:
            body.append(f'<p class="group">{GROUPS[c["group"]]}</p>')
        # 飛び先の印は中に置く。JavaScript が無くても、ブラウザが折りたたみを開いてから飛べる
        body += [f'<details class="ch"><summary><h2>{i + 1}. {fold(c["title"])}</h2>{span}</summary><div class="here" id="{c["name"]}"></div>', chart(chs, i),
                 f'<p class="gain"><b class="lab">この章で分かること</b>{c["gain"]}</p>',
                 # 本文の「6章」は、その章へのリンクにする
                 *(re.sub(r'(?<!\d)(\d+)章', lambda m: f'<a href="#{chs[int(m[1]) - 1]["name"]}">{m[0]}</a>', x) for x in c['body']), ends(chs, i), '</details>']
    front = [link(x[len(TO):], chs, steps) if x.startswith(TO) else x for x in front]
    return '\n'.join(front), '\n'.join(body), steps
