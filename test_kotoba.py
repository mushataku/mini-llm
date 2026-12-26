import pytest
import torch

import kotoba as K

TAB = K.tables(range(6))


def gen(seed=0):
    return torch.Generator(K.DEV).manual_seed(seed)


def split(s):
    return s[..., 0:6:2], s[..., 1:6:2] - K.WORDS, s[..., 6]


def flags(table, words, q):
    me = torch.arange(len(q), device=K.DEV)[:, None, None]
    return table[me, q[..., None], words]


@pytest.mark.parametrize('hide', [1, 2, 3])
def test_rules_hide_both_ways_and_keep_the_four_words_connected(hide):
    far, unmet = K.rules(3, hide)
    mean = torch.arange(16) // 4
    same = mean[:, None] == mean
    assert far.sum() == 4 * hide * 2 and torch.equal(far, far.T) and torch.equal(unmet, unmet.T)
    assert not (far & ~same).any() and not (unmet & same).any() and (unmet.sum(1) == 3).all()
    shown = (same & ~far).double()
    assert ((shown @ shown @ shown > 0) == same).all()


@pytest.mark.parametrize('hide', [1, 2, 3])
def test_training_never_shows_a_hidden_pair_an_unmet_word_or_the_asked_word_itself(hide):
    tab = K.tables(range(6), hide)
    s, y = K.seen(tab, 4000, gen())
    word, val, q = split(s)
    assert not flags(tab[0], word, q).any() and not flags(tab[1], word, q).any() and not (word == q[..., None]).any()
    mean = word // 4
    assert (mean.sort(-1).values.diff(dim=-1) > 0).all()
    hit = mean == (q // 4)[..., None]
    assert (hit.sum(-1) == 1).all() and torch.equal((val * hit).sum(-1), y)


@pytest.mark.parametrize('half', [True, False])
def test_bundle_two_has_two_different_answers_and_the_others_have_one(half):
    b = K.bundle(TAB, 3000, gen(), half)
    for name, (s, y, z) in b.items():
        word, val, q = split(s)
        hit = word // 4 == (q // 4)[..., None]
        assert (hit.sum(-1) == (2 if name in ('two', 'same') else 1)).all(), name
        assert not (word == q[..., None]).any()
        assert ((val == y[..., None]) & hit).any(-1).all() and ((val == z[..., None]) & hit).any(-1).all()
        assert (y != z).all() if name == 'two' else (y == z).all()
        if name != 'rest':  # ちがう意味の行は、聞く言葉と一緒に出したことがない語
            assert torch.equal(flags(TAB[1], word, q), ~hit)
            want = {'two': 1, 'same': 1, 'a': 1, 'b': 0}[name] if half else 0
            assert (flags(TAB[0], word, q).sum(-1) == want).all()


def test_bundle_pairs_share_everything_but_the_changed_row():
    b = K.bundle(TAB, 2000, gen(), True)
    two = b['two'][0]
    assert ((two != b['same'][0]).sum(-1) == 1).all()
    assert ((two != b['a'][0]).sum(-1) == 2).all() and ((two != b['b'][0]).sum(-1) == 2).all()
    assert torch.equal(two[..., :6], b['rest'][0][..., :6])


def test_easy_uses_words_met_in_training():
    s = K.bundle(TAB, 2000, gen(), True, easy=True)['a'][0]
    word, _, q = split(s)
    assert not flags(TAB[1], word, q).any() and (flags(TAB[0], word, q).sum(-1) == 1).all()


def test_answer_row_is_spread_over_the_three_places():
    word, _, q = split(K.bundle(TAB, 6000, gen(), True)['a'][0])
    place = (word // 4 == (q // 4)[..., None]).double().mean((0, 1))
    assert ((place - 1 / 3).abs() < .02).all()


def test_score_line_stops_one_percent_and_untrained_net_is_at_chance():
    p = K.init(range(6), 8, K.ROWS)
    r = K.score(p, TAB, 8000)
    assert all(abs(x - .01) < .01 for x in r['known']['stop_same'])
    assert all(x < .5 for x in r['half']['right_a'])
