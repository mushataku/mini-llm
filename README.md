# mini-llm: 小さいまま、中身を全部のぞくAI

問い: AIは「なぜ・いつ」賢くなるのか。大きくせず、小さいモデルを解剖して確かめる。

- 1体目: 時計の足し算 `(a + b) mod 113`。1周が113時間の時計で「a時のb時間後は何時?」を解く
- `clock.py` モデルと学習 / `sweep.sh` 教える量の実験 / `look.py` 頭の中の解析と輪の抜き取り / `test_clock.py` 検算
- `build.py` 3枚のページを作る。`docs/story.html`（はじめに読むお話。元は `story.html`）・`docs/clock-1.html`（実験ページ）・`docs/how-it-works.html`（数式で確かめる説明）と、公開用の写し `docs/*-public.html`（ページどうしのリンクだけ違う）は生成物なので、手で直さない
  - お話の試験は `test_story.py`（数字とリンク）と `press_story.py`（実ブラウザ）
  - 実験ページの元は `page.html`。`press.py` が操作試験
  - `parts.css`・`parts.js` は2枚で共有する見た目と部品。`runs/numbers.cache` は計算ずみの数字の控え（消してよい）
- 説明ページの元と、それぞれの役目
  - `how.html` ページの枠・見た目・言葉の一覧
  - `how/` 原稿。`0-gofun.txt` が先頭の5分コース、`1-manabi.txt`・`2-keisan.txt`・`3-kekka.txt` が20章の本文。書き方は `steps.py` の頭
  - `how.js` 本文の図 / `gofun.js` 5分コースの図 / `fold.js` 章の開け閉め
  - `explain.py` 本文に入れる数字を `runs/` から計算する
  - `steps.py` 原稿を HTML に変える（章・ステップ・手計算・式） / `mathml.py` 式の表示
  - `test_how.py` できあがったページの手計算を1行ずつ計算し直す。言葉が説明より先に出ていないかも見る
  - `press_how.py` 実ブラウザでの操作試験と写真（`python press_how.py docs/how-it-works.html runs/shots`）
- `docs/index.html` 実験ノートの表紙（手で書き直す。実験を足すときは、目印のコメントの間を複製する）
- 主役は `runs/main` の種2。対照は `runs/pair`（`clock.py --seeds 2 --wds 0 --out runs/pair`）。重み（.pt）は git に入れない＝同じコマンドで作り直す
- 約束: 他の人のコードは、見せてもらった物も含めてここに入れない・参考にしない。出典は公開の論文だけ
- 出典: Power et al. 2022 (Grokking) / Nanda et al. 2023 (Progress measures for grokking via mechanistic interpretability)
