"""「K7P2K」の次を当てる小さい Transformer。答えが1つに決まる列だけで練習し、あとで「K7K3K」を見せる。

python pairs.py train            練習する（runs/pairs_L2.pt と .json）
python pairs.py score            予想を書いた runs/pairs_yosoku.json があるときだけ、K7K7K と K7K3K を採点する
"""
import argparse
import json
import math
import pathlib
import time

import torch

KEYS, VALS = 26, 10  # 文字26個, 数字10個。番号は 文字=0..25, 数字=26..35
ROOT = pathlib.Path(__file__).parent
LINE = 0.9  # 片方の確率がこれを超えたら「決めつけ」


def held_pairs(seed):
    """練習に一度も出さない「文字と数字の組」。組の2割。True=出さない。"""
    g = torch.Generator().manual_seed(500 + seed)
    return (torch.randperm(KEYS * VALS, generator=g) < KEYS * VALS // 5).view(KEYS, VALS)


def unique_table(held, want_held):
    """文字が違う2組でできた列の全部 [k1,v1,k2,v2,聞く文字] と答え。want_held なら、聞かれる組が練習に出ない物だけ。"""
    k1, v1, k2, v2, slot = torch.cartesian_prod(*(torch.arange(n) for n in (KEYS, VALS, KEYS, VALS, 2))).T
    h1, h2 = held[k1, v1], held[k2, v2]
    asked = torch.where(slot == 0, h1, h2)
    keep = (k1 != k2) & (asked if want_held else ~h1 & ~h2)
    k1, v1, k2, v2, slot = (t[keep] for t in (k1, v1, k2, v2, slot))
    return torch.stack([k1, v1 + KEYS, k2, v2 + KEYS, torch.where(slot == 0, k1, k2)], 1), torch.where(slot == 0, v1, v2)


def same_table():
    """文字が同じ2組でできた列の全部。先の数字 v1 と後の数字 v2 も返す。"""
    k, v1, v2 = torch.cartesian_prod(torch.arange(KEYS), torch.arange(VALS), torch.arange(VALS)).T
    return torch.stack([k, v1 + KEYS, k, v2 + KEYS, k], 1), v1, v2


class Net(torch.nn.Module):
    def __init__(self, layers=2, d=128, heads=4):
        super().__init__()
        self.h = heads
        r = lambda *s: torch.nn.Parameter(torch.randn(*s) / math.sqrt(d))  # noqa: E731
        self.E, self.P, self.U = r(KEYS + VALS, d), r(5, d), r(d, VALS)
        self.blocks = torch.nn.ModuleList(torch.nn.ParameterDict(dict(
            Q=r(d, d), K=r(d, d), V=r(d, d), O=r(d, d), W1=r(d, 4 * d), b1=torch.nn.Parameter(torch.zeros(4 * d)),
            W2=r(4 * d, d), b2=torch.nn.Parameter(torch.zeros(d)))) for _ in range(layers))

    def forward(self, s, look=False, hide=()):
        """hide に入れた位置は、ほかの位置から見えなくする。"""
        x, (n, t), atts = self.E[s] + self.P, s.shape, []
        cut = lambda y: y.view(n, t, self.h, -1).transpose(1, 2)  # noqa: E731
        shut = torch.ones(t, t, device=s.device).triu(1).bool()
        shut[:, list(hide)] = True
        shut.fill_diagonal_(False)
        for b in self.blocks:
            q, k, v = cut(x @ b['Q']), cut(x @ b['K']), cut(x @ b['V'])
            a = q @ k.mT / math.sqrt(k.shape[-1])
            a = a.masked_fill(shut, -math.inf).softmax(-1)
            x = x + (a @ v).transpose(1, 2).reshape(n, t, -1) @ b['O']
            x = x + torch.relu(x @ b['W1'] + b['b1']) @ b['W2'] + b['b2']
            atts.append(a[:, :, -1])  # 最後の文字が、どこを見たか
        out = x[:, -1] @ self.U
        return (out, atts) if look else out


@torch.no_grad()
def acc(net, s, y):
    return (net(s).argmax(-1) == y).double().mean().item()


def train(seed, layers, steps, dev, batch=1024, every=100):
    torch.manual_seed(seed)
    net, held = Net(layers).to(dev), held_pairs(seed)
    tr, te = (tuple(t.to(dev) for t in unique_table(held, w)) for w in (False, True))
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=0.1)
    pick = torch.randperm(len(te[1]), device=dev)[:5000]
    log = []
    for t in range(steps + 1):
        if t % every == 0:
            i = torch.randint(len(tr[1]), (5000,), device=dev)
            log.append(dict(step=t, seen=acc(net, tr[0][i], tr[1][i]), new=acc(net, te[0][pick], te[1][pick])))
        i = torch.randint(len(tr[1]), (batch,), device=dev)
        loss = torch.nn.functional.cross_entropy(net(tr[0][i]), tr[1][i])
        opt.zero_grad()
        loss.backward()
        opt.step()
    with torch.no_grad():
        p = net(te[0]).softmax(-1).gather(1, te[1][:, None])[:, 0]
    log[-1].update(new_all=(p > .5).double().mean().item(), new_sure=(p > LINE).double().mean().item())
    return net, log


def read(p, v1, v2):
    """1問ずつの確率 p (N,10) を、先・後・その他に分け、線を引いて数える。"""
    a, b = p.gather(1, v1[:, None])[:, 0], p.gather(1, v2[:, None])[:, 0]
    kind = dict(first=a > LINE, last=b > LINE, other=1 - a - b > .5)
    kind['split'] = ~(kind['first'] | kind['last'] | kind['other'])
    return a, b, {k: v.double().mean().item() for k, v in kind.items()}


@torch.no_grad()
def score(net, dev):
    s, v1, v2 = (t.to(dev) for t in same_table())
    p = net(s).softmax(-1)
    one = v1 == v2
    same = p[one].gather(1, v1[one][:, None])[:, 0]
    a, b, kind = read(p[~one], v1[~one], v2[~one])
    return dict(k7k7k=dict(right=(p[one].argmax(-1) == v1[one]).double().mean().item(), sure=(same > LINE).double().mean().item()),
                k7k3k=dict(kind=kind, first=a.tolist(), last=b.tolist()))


if __name__ == '__main__':
    z = argparse.ArgumentParser()
    z.add_argument('what', choices=['train', 'score'])
    z.add_argument('--layers', type=int, default=2)
    z.add_argument('--steps', type=int, default=5000)
    z.add_argument('--seeds', default='0,1,2')
    z = z.parse_args()
    dev, out = 'cuda' if torch.cuda.is_available() else 'cpu', ROOT / f'runs/pairs_L{z.layers}'
    if z.what == 'train':
        nets, logs = {}, {}
        for s in map(int, z.seeds.split(',')):
            t0 = time.time()
            net, logs[s] = train(s, z.layers, z.steps, dev)
            nets[s] = {k: v.cpu() for k, v in net.state_dict().items()}
            print(s, f'{time.time() - t0:.0f}s', logs[s][-1], flush=True)
        torch.save(nets, f'{out}.pt')
        pathlib.Path(f'{out}.json').write_text(json.dumps(logs), encoding='utf-8')
    else:
        guess = json.loads((ROOT / 'runs/pairs_yosoku.json').read_text(encoding='utf-8'))
        assert all(guess['yosoku'].values()), '予想がそろうまで採点しない'
        res = {}
        for s, w in torch.load(f'{out}.pt').items():
            net = Net(z.layers).to(dev)
            net.load_state_dict(w)
            res[s] = score(net, dev)
            print(s, res[s]['k7k7k'], res[s]['k7k3k']['kind'])
        pathlib.Path(f'{out}_score.json').write_text(json.dumps(res), encoding='utf-8')
