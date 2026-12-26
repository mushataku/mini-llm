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


def test_rules_hide_the_asked_number_of_pairs_both_ways():
    for hide in (1, 2, 3):
        far, unmet = K.rules(3, hide)
        assert far.sum() == 4 * hide * 2 and torch.equal(far, far.T)
        mean = torch.arange(16) // 4
        same = mean[:, None] == mean
        assert not (far & ~same).any() and not (unmet & same).any()
        assert (unmet.sum(1) == 3).all()


def test_training_never_shows_a_hidden_pair_or_an_unmet_word():
    s, _ = K.ask(TAB, 3000, gen(), True)
    word, _, q = split(s)
    assert not flags(TAB[0], word, q).any() and not flags(TAB[1], word, q).any()
    assert not K.hidden(s).any()


def test_every_kind_has_one_answer_row_and_three_meanings():
    for kind in ('seen', 'new', 'easy'):
        s, y = K.make(TAB, 3000, gen(), kind)
        word, val, q = split(s)
        mean = word // 4
        assert (mean.sort(-1).values.diff(dim=-1) > 0).all()
        hit = mean == (q // 4)[..., None]
        assert (hit.sum(-1) == 1).all() and torch.equal((val * hit).sum(-1), y)


def test_new_uses_only_first_meetings_and_easy_only_the_hidden_pair():
    for kind in ('new', 'easy'):
        s, _ = K.make(TAB, 3000, gen(), kind)
        word, val, q = split(s)
        hit = word // 4 == (q // 4)[..., None]
        assert torch.equal(flags(TAB[0], word, q), hit)
        assert torch.equal(flags(TAB[1], word, q), ~hit if kind == 'new' else torch.zeros_like(hit))
        assert (val.sort(-1).values.diff(dim=-1) > 0).all()


def test_answer_row_is_spread_over_the_three_places():
    s, _ = K.make(TAB, 6000, gen(), 'new')
    word, _, q = split(s)
    place = (word // 4 == (q // 4)[..., None]).double().mean((0, 1))
    assert ((place - 1 / 3).abs() < .02).all()
