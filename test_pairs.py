"""pairs.py の列の作りと数え方を確かめる。"""
import torch

import pairs
import pairs_look


def test_tables():
    held = pairs.held_pairs(0)
    assert held.sum() == 52
    (s, y), (t, z) = pairs.unique_table(held, False), pairs.unique_table(held, True)
    for q, a in ((s, y), (t, z)):
        assert (q[:, 0] != q[:, 2]).all()  # 同じ文字が2回出る列は無い
        want = torch.where(q[:, 4] == q[:, 0], q[:, 1], q[:, 3])
        assert (want - pairs.KEYS == a).all()
    assert not held[s[:, 0], s[:, 1] - 26].any() and not held[s[:, 2], s[:, 3] - 26].any()
    assert held[t[:, 4], z].all()
    q, v1, v2 = pairs.same_table()
    assert len(q) == 2600 and (q[:, 0] == q[:, 2]).all() and (q[:, 4] == q[:, 0]).all()


def test_read_counts_each_question():
    """平均が半々でも、1問ずつ決めつけていれば split に数えない。"""
    v1, v2 = torch.tensor([7, 7, 7, 7]), torch.tensor([3, 3, 3, 3])
    p = torch.zeros(4, 10)
    p[0, 7], p[0, 3] = .99, .01
    p[1, 7], p[1, 3] = .01, .99
    p[2, 7], p[2, 3] = .5, .5
    p[3, 1] = 1
    kind = pairs.read(p, v1, v2)[2]
    assert kind == dict(first=.25, last=.25, other=.25, split=.25)


def test_net_cannot_see_ahead():
    torch.manual_seed(0)
    net = pairs.Net()
    s = torch.tensor([[1, 30, 2, 31, 1]])
    out, att = net(s, look=True)
    assert out.shape == (1, 10) and len(att) == 2 and torch.allclose(att[0].sum(-1), torch.ones(1, 4))


def test_hide_removes_a_pair():
    """隠した組の中身を変えても答えが変わらず、隠さなければ変わる。"""
    torch.manual_seed(0)
    net = pairs.Net()
    s, t = torch.tensor([[1, 30, 2, 31, 1]]), torch.tensor([[5, 28, 2, 31, 1]])
    assert torch.allclose(net(s, hide=(0, 1)), net(t, hide=(0, 1)), atol=1e-6)
    assert not torch.allclose(net(s), net(t), atol=1e-3)


def test_formula_is_found_only_when_true():
    """式どおりの答えなら隠した組も当たり、組ごとに勝手な答えなら当たらない。"""
    _, v1, v2 = pairs.same_table()
    k = pairs.same_table()[0][:, 0]
    m = v1 != v2
    k, v1, v2 = k[m], v1[m], v2[m]
    g = torch.Generator().manual_seed(0)
    s = torch.randn(10, dtype=torch.float64, generator=g)
    y = .3 + s[v1] - s[v2]
    assert pairs_look.r2(y, pairs_look.predict(k, v1, v2, y, False)) > .999
    z = torch.randn(10, 10, dtype=torch.float64, generator=g)[v1, v2]
    assert pairs_look.r2(z, pairs_look.predict(k, v1, v2, z, False)) < .3
