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
