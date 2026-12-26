"""scale.py の問題の作りと、個体が混ざらないことを確かめる。"""
import torch

import scale


def check(kind, m=4):
    held = scale.held_all((0, 1))
    s, y, z = scale.make(held, 500, m, torch.Generator(scale.DEV).manual_seed(0), kind)
    key, val, ask = s[:, :, 0:-1:2], s[:, :, 1:-1:2] - 26, s[:, :, -1:]
    hit = key == ask
    dup = torch.stack([(key[:, :, i] == key[:, :, j]) for i in range(m) for j in range(i)]).sum(0)
    used = held[torch.arange(2, device=scale.DEV)[:, None, None], key, val]
    return y, z, val, hit, dup, used


def test_one():
    y, _, val, hit, dup, used = check('one')
    assert (dup == 0).all() and (hit.sum(-1) == 1).all() and (val[hit] == y.flatten()).all() and not used.any()


def test_two_and_same():
    y, z, val, hit, dup, used = check('two')
    assert (dup == 1).all() and (hit.sum(-1) == 2).all() and (y != z).all() and not used.any()
    a, b = val[hit].view(2, 500, 2).sort(-1).values, torch.stack([y, z], -1).sort(-1).values
    assert (a == b).all()
    y, z, val, hit, dup, used = check('same')
    assert (dup == 1).all() and (y == z).all() and (val[hit].view(2, 500, 2) == y[..., None]).all() and not used.any()


def test_new_asks_a_held_out_pair():
    held = scale.held_all((0, 1))
    s, y, _ = scale.make(held, 500, 8, torch.Generator(scale.DEV).manual_seed(0), 'new')
    assert held[torch.arange(2, device=scale.DEV)[:, None], s[:, :, -1], y].all()


def test_nets_do_not_mix():
    p = scale.init((0, 1), 8, 3)
    s = scale.make(scale.held_all((0, 1)), 5, 3, torch.Generator(scale.DEV).manual_seed(0))[0]
    one = scale.net({k: v[1:] for k, v in p.items()}, s[1:])
    assert torch.allclose(scale.net(p, s)[1:], one, atol=1e-5)
