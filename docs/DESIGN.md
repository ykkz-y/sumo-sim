# 設計

シミュレーションの決まりは[仕様書](spec.md)、使い方は [README](../README.md) を参照。

## 画面と土台

画面は3つあり、どれも `sumo/app.py` を通して世界を読み、進め、書き換える。機能は `sumo/subject.py` に足し、画面を2種類(tkinter と Web)直す。

| 画面 | 入り口 | 画面のコード | 進行の動かし方 |
|---|---|---|---|
| PC 版・Android 版 | `main.py` | `sumo/gui.py`・`mobile.py`(tkinter) | `after` で1区切りずつ |
| ブラウザ版 | GitHub Pages | `sumo/web/` | Pyodide の Web Worker(`sumo/browser.py`) |
| 手元の Web 版 | `web.py` | `sumo/web/` | 裏のスレッド(`sumo/server.py`) |

```
gui.py ─┐
        ├─ app.py ─ subject.py ─ engine.py(シミュレーション)
web/  ──┘    │          │    └──── view.py(表の列と行)
             db.py ─── model.py(力士と世界、SQLite の読み書き)
```

## ファイル

| 場所 | 共通 / 題材 | 役割 |
|---|---|---|
| `sumo/app.py`・`core.py`・`db.py` | 共通 | 画面からの要求、進行、セーブ、版の読み替え、乱数の状態 |
| `sumo/server.py`・`browser.py` | 共通 | 手元のサーバー、ブラウザ版の窓口 |
| `sumo/web/app.js`・`browser.js`・`worker.js`・`chart.js`・`style.css` | 共通 | 画面の土台 |
| `sumo/subject.py` | 題材 | 世界の作成、進行、画面の読み出し(`GET`)と操作(`POST`) |
| `sumo/engine.py`・`data.py` | 題材 | シミュレーション本体、四股名などの表 |
| `sumo/model.py`・`schema.py`・`info.py` | 題材 | 力士と世界、表の定義、名前と版 |
| `sumo/view.py` | 題材 | 表の列と行の組み立て、入力の確認 |
| `sumo/web/index.html`・`pages.js`・`theme.css`・`404.html` | 題材 | 大相撲の画面と色。`404.html` は以前の公開先 `/web/` からの移動用 |

「共通」はひな形(`../sim-template`)と同じにしておくファイルで、`tools/common_diff.py` で違いを調べる。違うのは `main.py` だけで、tkinter の画面を起動する。`import tkinter` の行は、Pydroid 3 が画面つきで起動するかを決めるのに使うので消さない。

## 進める単位と保存

| `until` | 内容 | 保存する区切り | 昇進の諮問 |
|---|---|---|---|
| `day` | 1日。千秋楽の後なら番付発表 | 1回 | 尋ねる |
| `basho` | 場所の終わりまで | 番付発表の後と、毎日 | 尋ねる |
| `year`・`years` | 6場所 × 年数 | 1場所ごと | 目安どおりに決める |

番付編成は、諮問のたびに中断するジェネレーター(`engine.next_basho_steps`)。中断している間の世界は編成の途中なので、保存も操作もしない。

## セーブ

`World.flush()` は、変わった分だけを書く。力士の経歴と優勝の記録は増えるだけなので行を足し、引退した力士は書き直さない(編集したときは `World.touch` で知らせる)。

力士の並び順は、同点のときの扱いなど結果の表示に関わるので、作った順(`rikishi.ord`)で読み戻す。

## 追加する力士の入力欄

入力欄を出すとき(`add_form`)は、力士を作ってから乱数と番号を戻し、世界を変えない。追加するとき(`add`)に同じ力士をもう一度作り、入力した値を反映する。

## 結果が変わっていないことの確認

`tools/replay_check.py` は、区切りごとに開き直した世界と、開き直さない世界の全表を比べる。シミュレーションを変えないつもりの変更では、同じシードの `tools/balance.py` の出力を前後で比べる。
