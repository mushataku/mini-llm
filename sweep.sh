#!/bin/sh
# 教える問題の量を変えて、急に分かる時期を測る。GPUは1枚なので順番に回す。
PY=${PY:-python}
for f in 0.6 0.5 0.4 0.35; do
  $PY -u clock.py --seeds 0,1,2 --wds 1,1,1 --frac $f --steps 12000 --stop --out runs/frac_$f
done
# 0.3 で1万回以内に跳ねなかった種0を、重み減衰なしの対照と並べて延長する
$PY -u clock.py --seeds 0,0 --wds 1,0 --frac 0.3 --steps 40000 --stop --out runs/late
# 少ない側
$PY -u clock.py --seeds 0,1,2 --wds 1,1,1 --frac 0.2 --steps 20000 --stop --out runs/frac_0.2
