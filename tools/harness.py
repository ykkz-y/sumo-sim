"""画面なしで App を動かす(共通ファイル)。tools の各スクリプトが使う"""
import importlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding='utf-8')

import project  # noqa: E402

App = importlib.import_module(f'{project.PACKAGE}.app').App


def drain(work):
    """手順をその場で最後まで動かす"""
    for _ in work:
        pass


def settle(app, answer):
    """質問に答えながら終わりまで進める。answer は質問から答えの値を選ぶ関数"""
    while app.job['question']:
        q = app.job['question']
        app.post('answer', dict(id=q['id'], value=answer(q)))
    assert app.job['finished'] and not app.job['error'], app.job


def new_world(folder, seed, options):
    """世界を1つ作って、開いた App を返す"""
    app = App(folder, drain)
    app.post('new', dict(options, name='world', seed=seed))
    assert not app.job['error'], app.job['error']
    return app


def advance(app, until, years, answer):
    app.post('advance', dict(until=until, years=years))
    settle(app, answer)
