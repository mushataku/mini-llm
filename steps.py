"""解説ページの原稿(how/*.txt)を HTML に変える。原稿は行の頭の # で始まる札と、ふつうの文でできている。

#ch 名前 | 短い名 | 見出し | 段(0〜2) | この章で分かること
#ho 名前 | 新しく出す物 | 見出し
#tatoe 文 / #tokei 文 / #owari 文      たとえ・トケイでは・ここまでで分かったこと
#fig 名前 | 題 | 札 | 説明   〜 #end    中が空なら、how.js が描く箱になる
#calc 題                     〜 #end    1行に「式 | 何をしたか」。2行目からは = ≒ → で始める
#pair 題                     〜 #end    数字の式・文字の式・「文字:これは何か」の3行。& で位置をそろえる（波かっこの中の & は行列の区切り）
#more 題                     〜 #endmore 折りたたみ
見出しの / は、折り返してよい所。式の中の * は ×。
"""
import html
import re

import mathml

GROUPS = ['学び方', 'トケイの計算', '分かったこと']
KINDS = {'人': '人が値を決めた例。学習で得た値ではありません', '測': 'トケイを測った値',
         '考': '考え方の図。測った物ではありません', '計': '式から計算した図。トケイを測った物ではありません'}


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
    down, up = [x for x in at if x[0] < n / 2], [x for x in at if x[0] >= n / 2]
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
            f'<div class="pg" style="grid-template-columns:minmax(0,1fr) repeat({2 * n},minmax(9px,auto)) minmax(0,1fr)">' + ''.join(out) + '</div></div>')


def figure(args, body):
    name, title, kind, cap = (args + ['', '', ''])[:4]
    inner = '\n'.join(body) if body else f'<div class="draw" id="{name}"></div>'
    tag = f'<p class="kind">{KINDS[kind]}</p>' if kind else ''
    return f'<figure><p class="ft">{title}</p>{inner}{tag}' + (f'<figcaption>{cap}</figcaption>' if cap else '') + '</figure>'


LABELS = {'#tatoe': 'たとえ', '#tokei': 'トケイでは', '#owari': 'ここまでで分かったこと'}


def parse(text):
    """原稿 -> (章の一覧, 歩の一覧)。"""
    chs, hos, lines, i = [], [], [x.strip() for x in text.splitlines()], 0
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
        out = chs[-1]['body']
        if tag == '#ho':
            hos.append(dict(name=args[0], new=args[1], title=plain(args[2]), ch=len(chs)))
            out.append(f'<h3 id="{args[0]}"><span class="no">歩{len(hos)}</span> {fold(args[2])}</h3>')
        elif tag in LABELS:
            out.append(f'<p class="{tag[1:]}"><b class="lab">{LABELS[tag]}</b>{rest}</p>')
        elif tag in ('#fig', '#calc', '#pair'):
            j = lines.index('#end', i)
            body, i = [x for x in lines[i:j] if x], j + 1
            out.append(figure(args, body) if tag == '#fig' else (calc if tag == '#calc' else pair)(rest, body))
        elif tag == '#more':
            out.append(f'<details class="more"><summary>もっと詳しく：{rest}</summary>')
        elif tag == '#endmore':
            out.append('</details>')
        else:
            assert not tag, f'知らない札: {s}'
            out.append(s if s[0] == '<' else f'<p>{s}</p>')
    return chs, hos


def chart(chs, now):
    """章の頭に出す地図。いまの段の章だけを並べる。"""
    g = chs[now]['group']
    top = ''.join(f'<b>{x}</b>' if i == g else f'<span>{x}</span>' for i, x in enumerate(GROUPS))
    row = ''.join(f'<li{" aria-current=true" if i == now else ""}><a href="#{c["name"]}">{c["short"]}</a></li>' for i, c in enumerate(chs) if c['group'] == g)
    return f'<div class="map" role="navigation" aria-label="全体の地図" data-chrome><p>{top}</p><ol>{row}</ol></div>'


def render(text):
    """原稿 -> (目次, 本文, 歩の一覧)"""
    chs, hos = parse(text)
    nav, body = [], []
    for i, c in enumerate(chs):
        mine = [n for n, h in enumerate(hos, 1) if h['ch'] == i + 1]
        span = f' <span>歩{mine[0]}' + (f'〜{mine[-1]}' if mine[1:] else '') + '</span>' if mine else ''
        nav.append(f'<li><a href="#{c["name"]}">{plain(c["title"])}{span}</a></li>')
        body += [f'<h2 id="{c["name"]}">{i + 1}. {fold(c["title"])}</h2>', chart(chs, i),
                 f'<p class="gain"><b class="lab">この章で分かること</b>{c["gain"]}</p>', *c['body']]
    return ''.join(nav), '\n'.join(body), hos
