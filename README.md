# mini-llm: 小さいまま、中身を全部のぞくAI

問い: AIは「なぜ・いつ」賢くなるのか。大きくせず、小さいモデルを解剖して確かめる。

- 1体目: 時計の足し算 `(a + b) mod 113`。1周が113時間の時計で「a時のb時間後は何時?」を解く
- `kotoba.py` 言い換えに強いAIほど立ち止まれるかの実験（判定 `kotoba_hantei.py`・後からの確かめ `kotoba_naka.py` `kotoba_kibishii.py`・線と予想 `runs/kotoba_yosoku.json`）。ページは `note/kotoba.html` を直して `python note/kotoba_build.py` → `docs/kotoba.html`
- `clock.py` モデルと学習 / `sweep.sh` 教える量の実験 / `look.py` 頭の中の解析と輪の抜き取り / `test_clock.py` 検算
- `build.py` 3枚のページを作る。`docs/story.html`（はじめに読むお話。元は `story.html`）・`docs/clock-1.html`（実験ページ）・`docs/how-it-works.html`（数式で確かめる説明）と、公開用の写し `docs/*-public.html`（ページどうしのリンクだけ違う）は生成物なので、手で直さない
  - お話の試験は `test_story.py`（数字とリンク）と `press_story.py`（実ブラウザ）
  - お話のページは、作者が画面で直せて（左が Markdown、右が表示）、だれでも質問・独り言を書ける。見る側の画面は `board.js`・`board.css`、編集の画面は `editor.js`・`editor.css`（作者が「編集する」を押したときだけ読む `docs/editor.js` に、`build.py` がまとめる）、受け口は `board/src/Code.gs`（Google Apps Script・無料）。公開した文・下書き・書き込みは受け口の側にあり、この repo には入らない
    - **画面で一度「公開」すると、見る人に出る文は `story.html` ではなく公開した文になる。`story.html` の文を直す前に `python board/remote.py list <合言葉の控え>`** で公開中の文を見る。`story.html` の直しを出すには、取り込んでから画面の「前の版」→「ページの最初の文に戻す」
    - 図・クイズ・表・下の帯は、本文では `【図: 名前】` のような目印の1行。名前は `story.html` の `data-fig`。足す・変えるときは、公開中の文の目印も直す
    - 公開した版は Markdown から組むので、`story.html` に HTML で足した書式（style・class・タグ）は公開版に出ない。見た目は CSS に書く（見出しの `<wbr>` だけは、文が同じなら引き継ぐ）
    - 試験: `press_board.py`（実ブラウザ。受け口は `board/fake.js` で手元に立てる）／公開中の受け口は `board/remote.py check`
    - 受け口を直したら `cd board && clasp push -f && clasp create-version "<一言>" && clasp update-deployment <board.js の /s/ と /exec の間> -V <版>`。前の版の番号を渡せば戻る。止めるときは `clasp delete-deployment <同じ id>`（お話はそのまま読める）
    - 公開の写しは、ページ（`docs/story-public.html`）と一緒に `docs/editor.js` も出す（公開先の名前は `build.py` の `EDITOR`）
    - エディタは EasyMDE（MIT）。`vendor/easymde/` に版ごと置き、外の配信元は読まない。上げるときは npm の配布物から3ファイルを差し替える（版は `easymde.min.js` の頭）
    - 専用リンクが漏れたら `python board/new_key.py <合言葉の控え>` のあと、上の手順で公開し直す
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
