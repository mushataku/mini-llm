"""note/hand.html の手計算が、行列を本当にかけた結果と合うか。原稿に書いた行列を読み取って計算し直す。"""
import pathlib
import re

import numpy as np

SRC = (pathlib.Path(__file__).parent / 'note/hand.html').read_text(encoding='utf-8')
MAT = re.compile(r'\\mat\{([^{}]*)\}')


def mats(title):
    """その節に出てくる行列を、出た順に。"""
    part = SRC[SRC.index(title):]
    part = part[:part.index('<h2>', 5)]
    return [np.array([[float(c) for c in r.split('&')] for r in m.split(r'\\')]) for m in MAT.findall(part)]


def soft(q):
    return np.exp(q) / np.exp(q).sum()


def test_hand():
    m = mats('<h2>1.')
    x = [m[i + 2] for i in (0, 3, 6)]
    for i in range(3):
        assert (m[3 * i] + m[3 * i + 1] == x[i]).all()

    m = mats('<h2>2.')
    assert (m[1] == x[2]).all() and (m[0] @ m[1] == m[2]).all()
    for i in range(3):
        K, xi, out = m[3 + 3 * i:6 + 3 * i]
        assert (K == m[3]).all() and (xi == x[i]).all() and (K @ xi == out).all()
    q = np.array([(m[2] * m[5 + 3 * i]).sum() for i in range(3)])
    assert q.tolist() == [2, 2, -2]
    al = soft(q)
    assert np.allclose(al, [.495, .495, .01], atol=1e-3)

    m = mats('<h2>3.')
    v = [m[3 * i + 2] for i in range(3)]
    for i in range(3):
        assert (m[3 * i] == m[0]).all() and (m[3 * i + 1] == x[i]).all() and (m[0] @ x[i] == v[i]).all()
        assert (m[9 + i] == v[i]).all()
    mix = sum(a * w for a, w in zip(al, v))
    assert np.allclose(mix, m[12], atol=.05)
    O, mix, out, x3, out2, r = m[13:]
    assert (O @ mix == out).all() and (out2 == out).all() and (x3 == x[2]).all() and (x3 + out == r).all()

    m = mats('<h2>4.')
    W1, r1, b1, w, b, s, s2, cut, W2, cut2, b2, o, b3, d, r2, d2, h = m
    assert (r1 == r).all() and (W1 @ r == w).all() and (b == b1).all() and (w + b == s).all() and (s2 == s).all()
    assert (np.maximum(s, 0) == cut).all() and (cut2 == cut).all() and (W2 @ cut == o).all() and (b3 == b2).all()
    assert (o + b2 == d).all() and (d2 == d).all() and (r2 == r).all() and (r + d == h).all()

    U, h2, s = mats('<h2>5.')
    assert (h2 == h).all() and (U @ h == s).all()
    shown = re.findall(r'<td>(\d)</td><td>(−?\d)</td><td>([\d.]+)</td><td>([\d.]+)%', SRC)
    for (c, a, e, p), sc, pr in zip(shown, s[:, 0], soft(s)[:, 0]):
        assert float(a.replace('−', '-')) == sc and abs(np.exp(sc) - float(e)) < .006 and abs(100 * pr - float(p)) < .06, c
    assert len(shown) == 6 and soft(s).argmax() + 1 == (4 + 5) % 6
