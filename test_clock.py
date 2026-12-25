import torch

import clock as c


def test_split_is_disjoint_and_complete():
    tr, te = c.split(0, 0.3)
    assert not set(tr.tolist()) & set(te.tolist())
    assert len(tr) + len(te) == c.P ** 2


def test_table_is_clock_addition():
    ab, y = c.table()
    assert all((int(a) + int(b)) % 113 == int(t) for (a, b), t in zip(ab[::97], y[::97]))


def test_bundled_models_do_not_mix():
    """束ねて計算しても、1体ずつ計算したのと同じ答えになる。"""
    p = c.init([0, 1], 'cpu')
    ab = c.table()[0][:50]
    both = c.forward(p, ab.expand(2, -1, -1))
    for i in range(2):
        one = c.forward({k: v[i:i + 1] for k, v in p.items()}, ab[None])
        assert torch.allclose(both[i], one[0], atol=1e-5)


def test_wave_surgery_on_a_known_clock():
    """波だけで作った答えは、その波を残せば満点・消せば当てずっぽうになる。"""
    import look
    ab, y = c.table()
    B = look.basis()
    assert torch.allclose(B @ B.T, torch.eye(c.P, dtype=torch.float64), atol=1e-9)
    d = (y[:, None] - torch.arange(c.P)[None]).double()
    ks = [4, 13, 28, 56]
    lo = sum(torch.cos(2 * torch.pi * k * d / c.P) for k in ks)
    idx = torch.arange(len(y))
    kept = look.sum_waves(lo, B, ks)
    assert torch.allclose(kept, lo, atol=1e-6)
    assert look.acc(kept, y, idx) == 1.0
    assert look.sum_waves(lo, B, [7, 20]).abs().max() < 1e-6


def test_ring_surgery_splits_the_embedding_exactly():
    """輪の成分と残りを足すと元に戻り、全部の周波数なら定数以外がすべて取れる。"""
    import look
    B = look.basis()
    E = torch.randn(c.P, 8, dtype=torch.float64, generator=torch.Generator().manual_seed(0))
    ring = look.embed_waves(E, B, [4, 13])
    assert look.embed_waves(E - ring, B, [4, 13]).abs().max() < 1e-9
    assert torch.allclose(look.embed_waves(E, B, range(1, 57)), E - E.mean(0), atol=1e-9)


def test_formula_converter():
    """式の変換: 上下の添字・行列・そろえ・知らない命令。"""
    import pytest

    import mathml
    assert mathml.inline('x_1^2') == '<math><mrow><msubsup><mi>x</mi><mn>1</mn><mn>2</mn></msubsup></mrow></math>'
    assert '<mn>12,769</mn>' in mathml.inline('12,769') and mathml.inline('(1, 2)').count('<mn>') == 2
    assert mathml.inline('\\mat{1 & 2 \\\\ 3 & 4}').count('<mtr>') == 2
    assert mathml.block('a &= b \\\\ &= c').count('<mtd>') == 4
    with pytest.raises(ValueError):
        mathml.inline('\\nazo')
