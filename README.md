# mini-llm: 小さいまま、中身を全部のぞくAI

問い: AIは「なぜ・いつ」賢くなるのか。大きくせず、小さいモデルを解剖して確かめる。

- 1体目: 時計の足し算 `(a + b) mod 113`。1周が113時間の時計で「a時のb時間後は何時?」を解く
- `clock.py` モデルと学習 / `sweep.sh` 教える量の実験 / `look.py` 頭の中の解析と輪の抜き取り / `test_clock.py` 検算
- `build.py` 2枚のページを作る。`docs/clock-1.html`（実験ページ）と `docs/how-it-works.html`（最初からの説明）は生成物なので、手で直さない
  - 実験ページの元は `page.html`。`press.py` が操作試験
  - 説明ページの元は、枠の `how.html`・原稿の `how/*.txt`・図の `how.js`。原稿の書き方は `steps.py` の頭、本文に入れる数字は `explain.py`、式の表示は `mathml.py`
  - `parts.css`・`parts.js` は2枚で共有。`runs/numbers.cache` は計算ずみの数字の控え（消してよい）
  - `test_how.py` は説明ページの手計算を1行ずつ計算し直し、言葉が説明より先に出ていないかも見る。`press_how.py` が操作試験と写真
- `docs/index.html` 実験ノートの表紙（手で書き直す。実験を足すときは、目印のコメントの間を複製する）
- 主役は `runs/main` の種2。対照は `runs/pair`（`clock.py --seeds 2 --wds 0 --out runs/pair`）。重み（.pt）は git に入れない＝同じコマンドで作り直す
- 約束: 他の人のコードは、見せてもらった物も含めてここに入れない・参考にしない。出典は公開の論文だけ
- 出典: Power et al. 2022 (Grokking) / Nanda et al. 2023 (Progress measures for grokking via mechanistic interpretability)
