"""練習の済んだ pairs.py の AI の中を調べる。追加の練習はしない。python pairs_look.py"""
import json

import torch

import pairs
from pairs import KEYS, LINE, ROOT, VALS

DEV = 'cuda' if torch.cuda.is_available() else 'cpu'


def r2(y, guess):
    return (1 - ((y - guess) ** 2).sum() / ((y - y.mean()) ** 2).sum()).item()


def fit(X, y):
    """最小二乗。s は足し引きの基準が決まらないので、いちばん小さい解を取る。"""
    return torch.linalg.pinv(X, rcond=1e-8) @ y


def design(k, v1, v2, by_key):
    """順番の癖 + s(先) - s(後)。by_key なら s を文字ごとに別にする。"""
    n, row = len(k), torch.arange(len(k))
    off = k * VALS if by_key else 0
    X = torch.zeros(n, 1 + (KEYS * VALS if by_key else VALS), dtype=torch.float64)
    X[:, 0] = 1
    X[row, 1 + off + v1] += 1
    X[row, 1 + off + v2] -= 1
    return X


def folds(v1, v2, n=5):
    lo, hi = torch.minimum(v1, v2), torch.maximum(v1, v2)
    ids = lo * VALS + hi
    uniq = ids.unique()
    part = torch.randperm(len(uniq), generator=torch.Generator().manual_seed(0)) % n
    return part[torch.searchsorted(uniq, ids)]


def predict(k, v1, v2, y, by_key):
    X, f, out = design(k, v1, v2, by_key), folds(v1, v2), torch.zeros_like(y)
    for i in f.unique():
        out[f == i] = X[f == i] @ fit(X[f != i], y[f != i])
    return out


def corr(a, b):
    return torch.corrcoef(torch.stack([a.double(), b.double()]))[0, 1].item()


@torch.no_grad()
def look(net, seed):
    res, held = {}, pairs.held_pairs(seed)
    s, v1, v2 = pairs.same_table()
    m = v1 != v2
    s, v1, v2, k = s[m], v1[m], v2[m], s[m][:, 0]
    logit, att = net(s.to(DEV), look=True)
    p = logit.double().softmax(-1).cpu()
    a, b, _ = pairs.read(p, v1, v2)
    y = (a / b).log()

    # 1. 練習に出たか
    h1, h2 = held[k, v1], held[k, v2]
    group = {}
    for name, g in dict(both=~h1 & ~h2, one=h1 ^ h2, none=h1 & h2).items():
        group[name] = dict(n=int(g.sum()), **pairs.read(p[g], v1[g], v2[g])[2], half=((a > .4) & (a < .6))[g].double().mean().item())
    one = h1 ^ h2
    group['one']['toward_seen'] = torch.where(h2, a, b)[one].mean().item()  # 練習した方の数字の確率
    res['group'] = group

    # 2・3. 数字の好み
    w = fit(design(k, v1, v2, False), y)
    res['order'], res['s'] = w[0].item(), (w[1:] - w[1:].mean()).tolist()
    ans = pairs.unique_table(held, False)[1]
    res['count'] = (torch.bincount(ans, minlength=VALS).double() / len(ans)).tolist()
    res['count_corr'] = corr(w[1:], torch.tensor(res['count']))
    res['r2'] = r2(y, predict(k, v1, v2, y, False))
    res['r2_by_key'] = r2(y, predict(k, v1, v2, y, True))

    # 4. どこを見ているか。片方の組を見えなくする
    res['att'] = [x.mean(0).cpu().tolist() for x in att]
    res['att_corr'] = [[corr((x[:, h, 1] - x[:, h, 3]).cpu(), y) for h in range(net.h)] for x in att]
    hide = {}
    for name, gone, left in (('hide_first', (0, 1), v2), ('hide_last', (2, 3), v1)):
        q = net(s.to(DEV), hide=gone).double().softmax(-1).cpu().gather(1, left[:, None])[:, 0]
        hide[name] = dict(sure=(q > LINE).double().mean().item(), mean=q.mean().item())
    t, z = pairs.unique_table(held, True)
    for name, gone, slot in (('control_first', (0, 1), 2), ('control_last', (2, 3), 0)):  # 決まる列で、聞かれていない組を隠す
        i = t[:, 4] == t[:, slot]
        q = net(t[i].to(DEV), hide=gone).double().softmax(-1).cpu().gather(1, z[i][:, None])[:, 0]
        hide[name] = dict(sure=(q > LINE).double().mean().item(), mean=q.mean().item())
    res['hide'] = hide

    # 5. 最大の確率が 0.9 以下なら聞き返す
    top = lambda q: net(q.to(DEV)).double().softmax(-1).cpu().amax(-1)  # noqa: E731
    k7 = pairs.same_table()
    same = k7[0][k7[1] == k7[2]]
    res['stop'] = dict(k7k3k=(p.amax(-1) <= LINE).double().mean().item(), k7p2k=(top(t) <= LINE).double().mean().item(),
                       k7k7k=(top(same) <= LINE).double().mean().item())
    res['stop_line'] = {str(c): dict(k7k3k=(p.amax(-1) <= c).double().mean().item(), k7p2k=(top(t) <= c).double().mean().item())
                        for c in (.9, .95, .99, .995)}
    return res


if __name__ == '__main__':
    assert (ROOT / 'runs/pairs_look_sen.json').exists(), '線を先に保存する'
    out = {}
    for seed, w in torch.load(ROOT / 'runs/pairs_L2.pt').items():
        net = pairs.Net(2).to(DEV)
        net.load_state_dict(w)
        out[seed] = look(net, seed)
    out['s_corr'] = {f'{i}-{j}': corr(torch.tensor(out[i]['s']), torch.tensor(out[j]['s'])) for i, j in ((0, 1), (0, 2), (1, 2))}
    (ROOT / 'runs/pairs_look.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
    f = lambda v: round(v, 3) if isinstance(v, float) else {k: f(x) for k, x in v.items()} if isinstance(v, dict) else [f(x) for x in v] if isinstance(v, list) else v  # noqa: E731
    for seed, r in out.items():
        print('==', seed)
        for k, v in r.items():
            print('  ', k, f(v))
