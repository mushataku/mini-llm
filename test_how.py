"""解説ページの検算。できあがった HTML に出ている式を読み取り、1行ずつ計算し直す（原稿は見ない）。"""
import difflib
import math
import pathlib
import re
import xml.etree.ElementTree as ET

import numpy as np
import pytest

PAGE = pathlib.Path('docs/how-it-works.html').read_text(encoding='utf-8')
COURSE, REST = PAGE[PAGE.index('<div class="course">'):].split('<h2 id="list">')
BODY = REST[REST.index('<details class="ch">'):REST.index('id="words"')]
OPS = {'×': '*', '·': '@', '÷': '/', '−': '-', '⁡': '', '°': '*DEG', '=': '==', '|': ''}
MANY = ('かっこをほどく', '並べ替えた', '同じ位置どうしを足す形にする', '1つ1つに0.5をかける形にする', '同じ位置どうしをかける形にする')  # 1つの操作で、式の何か所もが変わる行


ENV = dict(cos=math.cos, sin=math.sin, ln=math.log, sqrt=math.sqrt, max=max, ReLU=lambda u: max(0, u), DEG=math.pi / 180, V=lambda *a: np.array(a, float), __builtins__={})


def code(e):
    """MathML -> Python の式"""
    kids = [code(k) for k in e]
    t = (e.text or '').strip()
    if len(e) == 3 and e[1].tag == 'mtable':
        return kids[1]
    if e.tag in ('math', 'mrow', 'mtd'):
        s = ''
        for k in kids:
            s += ('@' if s.endswith(')') and k.startswith('V(') else '') + k
        # かっこの中に、かっこの外の読点があれば、数の並び
        return re.sub(r'(?<![a-zA-Z])\((?=[^()]*(?:\([^()]*\)[^()]*)*,)', 'V(', s)
    if e.tag == 'mn':
        return t.replace(',', '')
    if e.tag == 'msup':
        return f'{kids[0]}**({kids[1]})'
    if e.tag == 'msub':
        return f'{kids[0]}_{kids[1]}'
    if e.tag == 'msqrt':
        return f'sqrt({"".join(kids)})'
    if e.tag == 'mtable':
        return 'V(' + ','.join('[' + ','.join(code(c) for c in r) + ']' for r in e) + ')'
    if e.tag == 'mspace':
        return ''
    if t == 'mod':
        return '%'
    return OPS.get(t, t)


def fix(s):
    return re.sub(r'\b(cos|sin|ln)(-?[\d.]+(?:\*DEG)?)', r'\1(\2)', s)


def value(s, h=None):
    return np.asarray(eval(fix(s), ENV | dict(h=h)), float)


def maths(html):
    return [ET.fromstring(m) for m in re.findall(r'<math>.*?</math>', html, re.S)]


def decimals(s):
    return len(s.partition('.')[2])


CALCS = re.findall(r'<div class="calc">(.*?)</div></div>', BODY, re.S)
PAIRS = re.findall(r'<div class="pair">(.*?)</div></div>', BODY, re.S)


def test_every_line_of_every_hand_calculation():
    lines, bad = 0, []
    for c in CALCS:
        rows = re.findall(r'<span class="rel">(.*?)</span><span class="ex">(.*?)</span><span class="why">(.*?)(?:</span>|$)', c + '</span>', re.S)
        assert len(rows) == c.count('class="ln"') and len(rows) > 1, c
        got = [(rel, code(maths(ex)[0]), why, re.findall(r'<m[ino][^>]*>(.*?)</', ex)) for rel, ex, why in rows]
        for (_, a, _, ta), (rel, b, why, tb) in zip(got, got[1:]):
            lines += 1
            if rel == '→':  # h を0に近づけた先
                assert np.allclose(value(a, 1e-9), value(b), atol=1e-6), (a, b)
            elif rel == '≒':
                assert re.fullmatch(r'-?[\d.]+', b), ('丸めた行は数1つだけ', b)
                assert abs(value(a) - value(b)) <= .5 * 10 ** -decimals(b) + 1e-12, (a, b)
            else:
                for h in ((.3, -1.7) if 'h' in re.sub(r'[a-zA-Z]{2,}', '', a + b) else (None,)):
                    assert np.allclose(value(a, h), value(b, h), atol=1e-9), (a, b, value(a, h), value(b, h))
            if why not in MANY:
                moved = [o for o in difflib.SequenceMatcher(None, ta, tb, False).get_opcodes() if o[0] != 'equal']
                old = ''.join(''.join(ta[o[1]:o[2]]) for o in moved)
                if len(moved) > 2 or sum(old.count(x) for x in '×÷') > 3:
                    bad.append((a, b))
    assert not bad, f'1行で2か所以上変えている: {bad}'
    assert len(CALCS) > 90 and lines > 200
    print(f'手計算 {len(CALCS)}個・{lines}行を計算し直した')


def test_numbers_and_letters_line_up():
    """上下に並べた式: 数字の式が正しく、同じ文字の上には、いつも同じ数がある。"""
    checked = 0
    for p in PAIRS:
        nums, lets = ([code(m) for x in re.findall(rf'<span class="{k}"[^>]*>(.*?)</span>', p, re.S) for m in maths(x)] for k in ('nu', 'le'))
        assert len(nums) == len(lets) > 0, p
        seen = {}
        for a, b in zip(nums, lets):
            if re.search('[a-zA-Zα-ω]', b) and not re.search(r'\d', re.sub(r'_\d', '', b)):
                assert seen.setdefault(b, a) == a, (b, seen[b], a)
        s = ''.join(('@' if i and x.startswith('V(') and nums[i - 1].endswith(')') else '') + x for i, x in enumerate(nums))
        if 'E[' in s:
            continue
        if '≒' in s:
            a, b = s.split('≒')
            assert abs(value(a) - value(b)) <= .5 * 10 ** -decimals(b.rstrip(')')) + 1e-9, s
        elif '==' in s:
            a, b = s.split('==')
            assert np.allclose(value(a), value(b), atol=1e-9), s
        checked += 1
    assert checked > 30
    print(f'上下の式 {len(PAIRS)}組のうち、数字の式 {checked}組を計算し直した')


# 言葉・記号 -> それを説明するステップ。これより前のステップに出ていたら落ちる
FIRST = {'mod': 'amari', 'つまみ': 'tumami', '誤差': 'gosa', '2乗': 'gosa', '微分': 'bibun', '傾き': 'bibun', 'η': 'haba', 'ベクトル': 'narabi', '内積': 'naiseki', '行列': 'gyoretu',
         'ReLU': 'relu', 'max': 'relu', '≒': 'marume', '隠した問題': 'kakusu', '正解率': 'seikai', '当てずっぽう': 'atezuppo', 'cos': 'cos', 'sin': 'sin', '埋め込み': 'umekomi',
         '128個': 'hyakunijuhachi', '名札': 'nafuda', '探し物': 'sagasi', 'softmax': 'softmax', 'α': 'softmax', 'Attention': 'mazeru', '加法定理': 'tate', 'MLP': 'oreme', '確率': 'kakuritu', 'ln': 'log',
         '忘れる力': 'tidimu', 'グロッキング': 'kyuni', 'ω': 'hayasa', '回転の輪': 'hayasa', '干渉': 'kasane', '学習率': 'haba', 'フーリエ': 'nami'}


def test_no_word_before_its_step():
    body = re.sub(r'<p class="gain">.*?</p>|<div class="map".*?</ol></div>|<h2.*?</h2>|<p class="ends".*?</p>', '', BODY, flags=re.S)
    parts = re.split(r'<h3 id="(\w+)">', body)
    order = parts[1::2]
    assert set(FIRST.values()) <= set(order), set(FIRST.values()) - set(order)
    plain = [re.sub(r'\s+', ' ', re.sub(r'<annotation.*?</annotation>|<[^>]+>', '', x)) for x in parts[2::2]]
    for word, step in FIRST.items():
        k = next(i for i, x in enumerate(plain) if (re.search(rf'(?<![a-zA-Z]){word}(?![a-zA-Z])', x) if word.isascii() else word in x))
        assert k >= order.index(step), f'「{word}」が、説明するステップ{order.index(step) + 1}より前のステップ{k + 1}に出ている: {plain[k][max(0, plain[k].find(word) - 30):][:80]}'


def test_course_stands_alone():
    """5分コースは、図10枚・1枚につき3文まで。正式な用語と文字の式は、最後のまとめまで出さない。"""
    cards = re.split(r'<h3>', COURSE)[1:]
    assert len(cards) == 11 and '<math' not in COURSE and '\\(' not in COURSE
    for x in cards[:-1]:
        lead = re.sub('<[^>]+>', '', re.search(r'<p>(.*?)</p>', x, re.S)[1])
        assert x.count('<figure>') == 1 and x.count('class="to"') == 1 and lead.count('。') <= 3, lead
    names = re.findall(r'<li>.*?<b>(.*?)</b>', cards[-1])
    assert len(names) == 5
    plain = re.sub('<[^>]+>', '', re.sub(r'<p class="to">.*?</p>', '', COURSE))  # リンクの文字は、飛び先の題
    assert all(plain.count(n) == 1 for n in names), names
    early = re.sub('<[^>]+>', '', re.sub(r'<p class="to">.*?</p>', '', ''.join(cards[:-1])))
    assert not [w for w in FIRST if w not in ('つまみ', '隠した問題', '正解率', '干渉', '128個') and re.search(rf'(?<![a-zA-Z]){w}(?![a-zA-Z])', early)]
    for word, k in (('つまみ', 1), ('隠した問題', 2), ('輪', 5), ('回転', 7), ('割合', 9)):  # はじめて出てよいカード
        first = next(i for i, x in enumerate(cards) if word in re.sub('<[^>]+>', '', re.sub(r'<p class="to">.*?</p>', '', x)))
        assert first == k, (word, first)


def test_no_old_unit():
    assert not re.search('歩(?!幅|く)', PAGE), '「歩」が残っている'


def test_every_step_has_its_parts():
    """どのステップにも、たとえと「ここまでで分かったこと」が1つずつあり、式は手計算より後に来る。"""
    parts = re.split(r'<h3 id="(\w+)">', BODY)
    for name, x in zip(parts[1::2], parts[2::2]):
        assert x.count('class="tatoe"') == 1 and x.count('class="owari"') == 1, name
        if 'class="pair"' in x:
            assert -1 < x.find('class="calc"') < x.find('class="pair"') or name in ('umekomi', 'gosa', 'cos'), name


def test_a_wrong_number_is_caught():
    """検算が、間違った行をほんとうに見つけること。"""
    a, b = (code(ET.fromstring(f'<math><mrow>{x}</mrow></math>')) for x in ('<mn>2</mn><mo>×</mo><mn>1.1</mn>', '<mn>2.3</mn>'))
    with pytest.raises(AssertionError):
        assert np.allclose(value(a), value(b), atol=1e-9)
