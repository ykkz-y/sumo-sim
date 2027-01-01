"""表の定義(題材ファイル)。meta 表は db.py が作る。

力士は場所ごとに変わる値が多いので、JSON で1人1行にする。経歴と優勝の記録は増えるだけなので、行を足していく。
"""

SCHEMA = """
CREATE TABLE rikishi(id INTEGER PRIMARY KEY, ord INTEGER, data TEXT);
CREATE TABLE career(rikishi_id INTEGER, n INTEGER, data TEXT, PRIMARY KEY(rikishi_id, n));
CREATE TABLE history(n INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE state(key TEXT PRIMARY KEY, data TEXT);
"""

# 版 n のセーブを n+1 にする手順。{n: ['ALTER TABLE ...']} か {n: 接続を受け取る関数}
MIGRATE = {}
