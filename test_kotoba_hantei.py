import numpy as np

import kotoba_hantei as H


def fake(rng, slope, known=.6, say=None, n=40):
    x = rng.choice([.25, .5, .75, 1.], n) if say is None else np.full(n, say)
    y = np.clip(known + slope * (x - .6) + rng.normal(0, .05, n), 0, 1)
    return dict(use=np.ones(n, bool), say=x, known=y, half=y - .3, zenbu=y - .2, gap=1 - y, power=y, left=np.full(n, 9999))


def test_rising_falling_and_flat_are_told_apart():
    rng = np.random.default_rng(1)
    for slope, want in ((.5, '上手になる'), (-.5, '下手になる'), (0, 'はっきりしない')):
        out = H.judge({16: fake(rng, slope), 32: fake(rng, slope)})
        assert out['power']['say'] == want and out['zenbu']['say'] == want


def test_width_difference_alone_is_not_counted_as_rising():
    rng = np.random.default_rng(2)
    a, b = fake(rng, 0, known=.3), fake(rng, 0, known=.9)
    b['say'] = np.clip(b['say'] + .2, 0, 1)
    assert H.judge({16: a, 32: b})['power']['say'] == 'はっきりしない'


def test_width_without_spread_or_without_solvers_is_not_used():
    rng = np.random.default_rng(3)
    stuck = fake(rng, .5)
    stuck['use'][:30] = False
    out = H.judge({8: stuck, 16: fake(rng, .5), 32: fake(rng, .5, say=1.)})
    assert out['haba'] == [16]


def test_size_change_and_ceiling():
    rng = np.random.default_rng(4)
    out = H.judge({16: fake(rng, 0, known=.5), 32: fake(rng, 0, known=.8)})
    assert out['ookisa']['say'] == '変わる' and not out['tenjou']
    out = H.judge({16: fake(rng, 0, known=1.5), 32: fake(rng, 0, known=1.5)})
    assert out['ookisa']['say'] == '天井なので言えない' and out['tenjou'] and 'gap' in out
    out = H.judge({16: fake(rng, 0, known=.5), 32: fake(rng, 0, known=.5)})
    assert out['ookisa']['say'] == 'ほとんど変わらない'


def test_row_mixes_known_one_to_half_two_and_drops_small_left():
    g = dict(stop=[.9], stop09=[.5], gap=[.1], power=[.8], left=[50], right_a=[.7])
    h = dict(g, stop=[.3], left=[500], power=[.4])
    r = H.row(dict(known=g, half=h), [1.])
    assert abs(r['zenbu'][0] - .5) < 1e-9 and np.isnan(r['power'][0]) and r['power_half'][0] == .4
