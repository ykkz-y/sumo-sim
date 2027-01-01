"""tools の各スクリプトに渡す、題材ごとの内容(題材ファイル)"""
import itertools
import statistics

from sumo import engine

# replay_check.py: 世界を作る指定、進め方の並び、質問への答え、比べない表
OPTIONS = {}
STEPS = ([('day', 1)] * 20 + [('basho', 1)] * 12 + [('year', 1), ('years', 3)]
         + [('day', 1)] * 18 + [('basho', 1)] * 6)
SKIP_TABLES = ()


def answerer():
    """質問から答えを選ぶ関数を作る。はいといいえを交互に選ぶ"""
    n = itertools.count()
    return lambda q: [True, False][next(n) % 2]


# simtest.py・longtest.py: 1年の進め方と、比べる指標
YEAR = ('year', 1)
REAL = {}


def check(w):
    """1年終わるごとに、番付と星取に食い違いがないかを確かめる"""
    mk, jr = w.active('幕内'), w.active('十両')
    assert len(mk) == engine.MAKUUCHI_SIZE and len(jr) == engine.JURYO_SIZE, '番付の人数'
    assert len({r.key() for r in mk + jr}) == len(mk + jr), '番付の重複'
    for r in mk + jr:
        assert len(r.stars) == w.day and r.wins + r.losses + r.absences == w.day, f'星取: {r.shikona}'
        assert len(set(r.opponents)) == len(r.opponents), f'再戦: {r.shikona}'
    assert len(w.history) == w.basho_index + w.finished, '優勝の記録の数'


def measure(w):
    """直前の年の指標"""
    year = w.history[-6:]
    ranks = [r.rank for r in w.active()]
    return {'優勝の勝ち星': statistics.fmean(h['w'] for h in year),
            '決定戦の割合': statistics.fmean(bool(h['playoff']) for h in year),
            '横綱の人数': ranks.count('横綱'), '大関の人数': ranks.count('大関')}
