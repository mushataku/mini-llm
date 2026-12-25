# mini-llm: 小さいまま、中身を全部のぞくAI

問い: AIは「なぜ・いつ」賢くなるのか。大きくせず、小さいモデルを解剖して確かめる。

- 1体目: 時計の足し算 `(a + b) mod 113`。1周が113時間の時計で「a時のb時間後は何時?」を解く
- `clock.py` モデルと学習 / `test_clock.py` 検算
- 約束: 他の人のコードは、見せてもらった物も含めてここに入れない・参考にしない。出典は公開の論文だけ
- 出典: Power et al. 2022 (Grokking) / Nanda et al. 2023 (Progress measures for grokking via mechanistic interpretability)
