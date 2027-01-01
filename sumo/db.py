"""SQLite の接続と meta、版の読み替え、乱数の状態(共通ファイル)

表の定義は schema.py の SCHEMA、版の読み替えは MIGRATE に書く。
"""
import json
import random
import sqlite3
import sys

from . import info, schema


def _open(path):
    con = sqlite3.connect(path, check_same_thread=False)
    con.row_factory = sqlite3.Row
    if sys.platform == 'emscripten':    # ブラウザ版。WAL は使えず、ディスクへの同期も要らない
        con.execute('PRAGMA journal_mode=MEMORY')
        con.execute('PRAGMA synchronous=OFF')
        con.execute('PRAGMA cache_spill=OFF')   # 確定前の変更をファイルに出さない(そのまま保存されるのを防ぐ)
    else:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute('PRAGMA synchronous=NORMAL')
    # 本体への書き戻しはディスクの同期を待つので、回数を減らす(既定は1000ページごと)
    con.execute('PRAGMA wal_autocheckpoint=16000')
    con.execute('PRAGMA cache_size=-65536')
    return con


def create(path):
    con = _open(path)
    con.executescript('CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);' + schema.SCHEMA)
    set_meta(con, app=info.SLUG, version=info.VERSION)
    con.commit()
    return con


def connect(path):
    """セーブを開く。古い版なら読み替える。この題材のセーブでなければ ValueError"""
    con = _open(path)
    try:
        meta = get_meta(con, 'app', 'version')
        version = meta.get('version')
        if meta.get('app') != info.SLUG or type(version) is not int or version > info.VERSION:
            raise ValueError('対応していないセーブデータです')
        if version < info.VERSION:
            _migrate(con, version)
    except BaseException:
        con.close()
        raise
    return con


def _migrate(con, version):
    """MIGRATE[n] は版 n を n+1 にする。SQL の並びか、接続を受け取る関数。全部できたときだけ確定する"""
    con.execute('BEGIN')
    for v in range(version, info.VERSION):
        step = schema.MIGRATE.get(v)
        if step is None:
            raise ValueError('対応していないセーブデータです')
        if callable(step):
            step(con)
        else:
            for sql in step:
                con.execute(sql)
    set_meta(con, version=info.VERSION)
    con.commit()


def get_meta(con, *keys):
    """meta を dict で返す。keys を指定すると、その分だけ読む"""
    sql = 'SELECT key, value FROM meta'
    if keys:
        sql += f' WHERE key IN ({",".join("?" * len(keys))})'
    return {k: json.loads(v) for k, v in con.execute(sql, keys)}


def set_meta(con, **kw):
    con.executemany('INSERT OR REPLACE INTO meta VALUES(?,?)', [(k, json.dumps(v)) for k, v in kw.items()])


# 乱数の状態もセーブに入れると、開き直しても続きが同じになる
def save_rng(con, rng):
    set_meta(con, rng=rng.getstate())


def load_rng(con):
    version, state, gauss = get_meta(con, 'rng')['rng']
    rng = random.Random()
    rng.setstate((version, tuple(state), gauss))
    return rng
