"""ブラウザ版の窓口。Pyodide の中で動き、web/worker.js から呼ばれる(共通ファイル)"""
import json
import os
import sqlite3
import traceback

from . import db, info
from .app import App, UserError

SAVE_DIR = f'/save-{info.SLUG}'     # web/worker.js がブラウザの保存領域を割り当てる場所と同じ
work = None                         # 途中の手順


def start(steps):
    global work
    work = steps


app = App(SAVE_DIR, start)


def resume():
    """前に開いていた(いちばん新しい)世界を開く"""
    for f in app.saves()['files']:
        if not f.get('broken'):
            try:
                return app.open(app.path(f['file']))
            except (sqlite3.Error, ValueError, KeyError):
                continue


def step():
    """1区切り分進める。まだ続きがあれば True(終わったときと、答えを待つときは False)"""
    global work
    if work is not None:
        try:
            next(work)
        except StopIteration:
            work = None
    return work is not None


def call(ep, params, body):
    """画面からの要求。引数も戻り値も JSON の文字列"""
    try:
        if body is None:
            out = app.get(ep, json.loads(params or '{}'))
        else:
            out = extra[ep](json.loads(body)) if ep in extra else app.post(ep, json.loads(body))
    except UserError as e:
        out = dict(error=str(e))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        out = dict(error=f'{type(e).__name__}: {e}')
    return json.dumps(out, ensure_ascii=False)


# ---- ブラウザ版だけの操作。手元で動かすときは、ファイルを直接扱えばよい ----

def delete(b):
    app.idle()
    path = app.path(b.get('file'))
    if app.w is not None and app.w.path == path:
        app.close()
    os.remove(path)
    return dict(ok=True)


def accept(b):
    """読み込んだファイル(SAVE_DIR に .tmp で置いてある)を確かめて、セーブに加える"""
    tmp = os.path.join(SAVE_DIR, b['tmp'])
    try:
        app.idle()
        path = app.path(b.get('name'), new=True)
        with open(tmp, 'r+b') as f:
            if f.read(16) != b'SQLite format 3\0':
                raise UserError('セーブデータではありません')
            f.seek(18)
            f.write(b'\x01\x01')    # ブラウザでは WAL を使えないので、ふつうの記録方式の印に直す
        try:
            db.connect(tmp).close()
        except (sqlite3.Error, ValueError):
            raise UserError('このセーブは開けません(壊れているか、対応していない版です)') from None
        os.rename(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return dict(ok=True)


extra = {'delete': delete, 'accept': accept}
