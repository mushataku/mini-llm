"""時計の足し算を学ぶ1層Transformer。V個のモデル(種・重み減衰ちがい)を1回の計算に束ねて学習する。"""
import argparse
import json
import math
import time

import torch

P, D, H, M = 113, 128, 4, 512  # 時計の1周, 幅, ヘッド数, MLP幅


def init(seeds, dev):
    ps = []
    for s in seeds:
        g = torch.Generator().manual_seed(s)

        def r(*sh, k):
            return torch.randn(*sh, generator=g) / math.sqrt(k)

        ps.append(dict(E=r(P + 1, D, k=D), pos=r(3, D, k=D),
                       Q=r(H, D, D // H, k=D), K=r(H, D, D // H, k=D), Vv=r(H, D, D // H, k=D),
                       O=r(H, D // H, D, k=D), W1=r(D, M, k=D), b1=torch.zeros(M),
                       W2=r(M, D, k=D), b2=torch.zeros(D), U=r(D, P, k=D)))
    return {k: torch.stack([p[k] for p in ps]).to(dev).requires_grad_() for k in ps[0]}


def forward(p, ab, cache=False):
    """ab: (V,N,2) -> logits (V,N,P)。入力は [a, b, =] の3文字、答えは '=' の位置で読む。"""
    V, N, _ = ab.shape
    tok = torch.cat([ab, torch.full((V, N, 1), P, device=ab.device)], -1)
    x = p['E'][torch.arange(V, device=ab.device)[:, None, None], tok] + p['pos'][:, None]
    q = torch.einsum('vnd,vhde->vhne', x[:, :, 2], p['Q'])  # 使うのは '=' からの視線だけ
    k = torch.einsum('vntd,vhde->vhnte', x, p['K'])
    v = torch.einsum('vntd,vhde->vhnte', x, p['Vv'])
    att = (torch.einsum('vhne,vhnte->vhnt', q, k) / math.sqrt(D // H)).softmax(-1)
    r = x[:, :, 2] + torch.einsum('vhnt,vhnte,vhed->vnd', att, v, p['O'])
    act = torch.relu(torch.einsum('vnd,vdm->vnm', r, p['W1']) + p['b1'][:, None])
    r = r + torch.einsum('vnm,vmd->vnd', act, p['W2']) + p['b2'][:, None]
    out = torch.einsum('vnd,vdp->vnp', r, p['U'])
    return (out, act, att) if cache else out


def nll(logits, y):
    """誤差が極小になっても数値が潰れないよう倍精度で計算する。"""
    return -logits.double().log_softmax(-1).gather(-1, y[..., None])[..., 0]


def table(dev='cpu'):
    a = torch.arange(P, device=dev)
    ab = torch.cartesian_prod(a, a)
    return ab, ab.sum(-1) % P


def split(seed, frac):
    n = round(P * P * frac)
    perm = torch.randperm(P * P, generator=torch.Generator().manual_seed(1000 + seed))
    return perm[:n], perm[n:]


def train(seeds, wds, frac, steps, out, lr=1e-3, every=100, dev='cuda', stop=False):
    p = init(seeds, dev)
    ab, y = table(dev)
    sp = [split(s, frac) for s in seeds]
    tr, te = (torch.stack([s[i] for s in sp]).to(dev) for i in (0, 1))
    wd = torch.tensor(wds, device=dev)
    m = {k: torch.zeros_like(v) for k, v in p.items()}
    s2 = {k: torch.zeros_like(v) for k, v in p.items()}
    V = len(seeds)
    allab, ally = ab.expand(V, -1, -1), y.expand(V, -1)
    log, snaps, t0 = [], {}, time.time()
    for t in range(steps + 1):
        if t % every == 0:
            with torch.no_grad():
                lo = forward(p, allab)
                L, A = nll(lo, ally), (lo.argmax(-1) == ally).double()
                row = dict(step=t, norm=sum(v.pow(2).flatten(1).sum(1) for v in p.values()).sqrt().tolist())
                for n, x, i in (('train_loss', L, tr), ('test_loss', L, te),
                                ('train_acc', A, tr), ('test_acc', A, te)):
                    row[n] = x.gather(1, i).mean(1).tolist()
                log.append(row)
                snaps[t] = p['E'][:, :P].detach().half().cpu()
                if stop and all(a > 0.99 for a, w in zip(row['test_acc'], wds) if w):
                    break  # 重み減衰のある全員が初見の問題を解けたら終える
        loss = nll(forward(p, ab[tr]), y[tr]).mean(1).sum()
        gs = torch.autograd.grad(loss, list(p.values()))
        with torch.no_grad():  # AdamW を手書き
            c1, c2 = 1 - 0.9 ** (t + 1), 1 - 0.98 ** (t + 1)
            for (k, w), g in zip(p.items(), gs):
                m[k].mul_(0.9).add_(g, alpha=0.1)
                s2[k].mul_(0.98).addcmul_(g, g, value=0.02)
                w.mul_(1 - lr * wd.view(-1, *[1] * (w.dim() - 1)))
                w.sub_(lr * (m[k] / c1) / ((s2[k] / c2).sqrt() + 1e-8))
        if t % 1000 == 0:
            print(t, f'{time.time() - t0:.0f}s', 'train', [round(a, 2) for a in log[-1]['train_acc']],
                  'test', [round(a, 2) for a in log[-1]['test_acc']], flush=True)
    cfg = dict(P=P, seeds=seeds, wds=wds, frac=frac, lr=lr, steps=steps)
    torch.save(dict(p={k: v.detach().cpu() for k, v in p.items()}, snaps=snaps, cfg=cfg), out + '.pt')
    with open(out + '.json', 'w') as f:
        json.dump(dict(cfg=cfg, log=log), f)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--seeds', default='0,1,2,0')
    a.add_argument('--wds', default='1,1,1,0')
    a.add_argument('--frac', type=float, default=0.3)
    a.add_argument('--steps', type=int, default=10000)
    a.add_argument('--stop', action='store_true')
    a.add_argument('--out', default='runs/main')
    z = a.parse_args()
    train([int(s) for s in z.seeds.split(',')], [float(w) for w in z.wds.split(',')], z.frac, z.steps, z.out, stop=z.stop)
