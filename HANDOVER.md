# 引継ぎ

- 状態: 返事待ち
- 次にやること: Android の実機で動作を確かめる
- 返事待ち: Android の実機(Pydroid 3)で main.py を確かめてほしい
- 更新日: 2027-01-01

次に作業する Claude に向けた文書。仕組みは `docs/DESIGN.md`、シミュレーションの数値は `docs/spec.md`、使い方は `README.md` にある。

## いまの状態

土台は `../sim-template` の形に作り直してある。勝敗、取組編成、番付などの中身は作り直しの前と同じで、同じシードなら同じ結果になることを確かめた。

ブラウザ版は GitHub Pages(<https://ykkz-y.github.io/sumo-sim/>)に公開してある。公開元は GitHub Actions で、`main` に送るたびに `.github/workflows/pages.yml` が組み立てて置き直す。公開ページでの進行、セーブ、以前の `/web/` の URL からの移動は確かめた。

確かめていないのは、Android の実機(`sqlite3` と、セーブを置く場所で WAL が使えるか)、Firefox・Safari、スマートフォンの実機のブラウザ。

## 残っている作業

Android の実機(Pydroid 3 で `main.py`)での確認。利用者に頼む。

## 決まっていること

- **昇進の諮問と、力士の追加・編集は残す**
- **PC 版と Android 版(tkinter)は、Web 版と一緒に使い続ける。** 今後の機能も両方に入れる
- 以前の JSON のセーブは開けなくてよい
- 未マージの `feature/heya`(部屋制度の試作)は含めていない。ブランチは消さない
- 標準ライブラリだけで動かす

## 気をつけること

- 共通ファイルの不具合を直したら、`../sim-template` にも反映する(`tools/common_diff.py`)
- `main.py` の `import tkinter` の行は消さない
