"""力士と世界(セーブデータ)のデータ構造"""
import json
import random
from dataclasses import dataclass, field, fields
from functools import lru_cache

from .data import BASHO, WORD_NAMES, YOMI_ON, YOMI_PREFIX, YOMI_SPECIAL, YOMI_SUFFIX

ABILS = ['oshi', 'yotsu', 'waza', 'speed', 'power', 'mental']
ABIL_JP = {'oshi': '突き押し', 'yotsu': '四つ', 'waza': '技', 'speed': '出足', 'power': '足腰', 'mental': '精神'}
STYLES = ['押し', '四つ', '技']
RANK_ORDER = {'横綱': 0, '大関': 1, '関脇': 2, '小結': 3, '前頭': 4, '十両': 5}
SANSHO = ['殊勲賞', '敢闘賞', '技能賞']
SAVE_VERSION = 2


def rank_label(rank, num, side):
    if rank in ('前頭', '十両'):
        return f'{side}{rank}{num}'
    return f'{side}{rank}' + (str(num) if num > 1 else '')


@lru_cache(maxsize=None)
def auto_yomi(name):
    """四股名の読み。単語の四股名は表から、ほかは部品から作る。どちらでもない名前は空文字"""
    for table in (WORD_NAMES, YOMI_SPECIAL):
        if name in table:
            return table[name]
    for i in range(1, len(name)):
        pre, suf = YOMI_PREFIX.get(name[:i]), name[i:]
        if pre and suf in YOMI_SUFFIX:
            if isinstance(pre, tuple):
                pre = pre[suf in YOMI_ON]
            if pre.endswith('の') and suf[0] in 'ノの乃':  # 「阿武ノ海」などで「の」を重ねない
                pre = pre[:-1]
            return pre + YOMI_SUFFIX[suf]
    return ''


@dataclass(eq=False)
class Rikishi:
    id: int
    shikona: str
    shusshin: str
    age: float
    height: int
    weight: int
    style: str
    cur: dict
    pot: dict
    peak_age: float
    division: str = '十両'
    rank: str = '十両'
    num: int = 1
    side: str = '東'
    active: bool = True
    condition: float = 0.0
    injury: float = 0.0
    kyujo: bool = False
    fusen_pending: bool = False
    # 今場所の成績
    stars: str = ''
    wins: int = 0
    losses: int = 0
    absences: int = 0
    opponents: list = field(default_factory=list)
    kin_now: int = 0
    # 大関の地位に関するフラグ
    kadoban: bool = False
    ozeki_return: bool = False
    # 通算記録
    career: list = field(default_factory=list)
    yusho: int = 0
    kinboshi: int = 0
    sansho: dict = field(default_factory=lambda: {s: 0 for s in SANSHO})
    streak: int = 0
    best_streak: int = 0
    debut: int = 0
    retired_at: int = -1
    retire_reason: str = ''
    best_key: list = field(default_factory=lambda: [9, 99, 1])
    best_label: str = ''
    yomi: str = ''  # 手で入力した四股名の読み。空なら auto_yomi で決める

    def key(self):
        return (RANK_ORDER[self.rank], self.num, 0 if self.side == '東' else 1)

    def label(self):
        return rank_label(self.rank, self.num, self.side)

    def yomi_text(self):
        return self.yomi or auto_yomi(self.shikona)

    def record(self):
        s = f'{self.wins}勝{self.losses}敗'
        if self.absences:
            s += f'{self.absences}休'
        return s

    def update_best(self):
        k = list(self.key())
        if k < self.best_key or not self.best_label:
            self.best_key = k
            self.best_label = self.label()

    def recompute_best(self):
        """経歴から最高位を求め直す (旧版で東西を区別していなかったセーブデータの修正用)"""
        cands = [(e['k'], e['label']) for e in self.career]
        if self.active:
            cands.append((list(self.key()), self.label()))
        if cands:
            self.best_key, self.best_label = min(cands, key=lambda c: c[0])

    def makuuchi_total(self):
        es = [e for e in self.career if e['div'] == '幕内']
        return len(es), sum(e['w'] for e in es), sum(e['l'] for e in es), sum(e['a'] for e in es)

    @classmethod
    def from_dict(cls, d):
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


class World:
    def __init__(self):
        self.seed = random.randrange(1 << 30)
        self.rng = random.Random()
        self.start_year = 2027
        self.basho_index = 0
        self.day = 0            # 消化済みの日数 (0 = 初日前)
        self.finished = False   # 千秋楽まで終了したか
        self.rikishi = {}
        self.next_id = 1
        self.days = []          # 今場所の取組結果 (日ごと)
        self.history = []       # 場所ごとの優勝・三賞
        self.h2h = {}           # 'a-b' (a<b) -> [aの勝ち, bの勝ち]
        self.news = []
        self.used_names = set()

    def active(self, division=None):
        rs = [r for r in self.rikishi.values() if r.active and (division is None or r.division == division)]
        return sorted(rs, key=Rikishi.key)

    def basho_name(self, idx=None):
        idx = self.basho_index if idx is None else idx
        month, name = BASHO[idx % 6]
        return f'{self.start_year + idx // 6}年{month}月 {name}'

    def to_dict(self):
        """保存用の辞書。経歴が長いと複製に時間がかかるので、中のリストや辞書は世界と共有する(書き換えないこと)"""
        return {
            'version': SAVE_VERSION, 'seed': self.seed, 'start_year': self.start_year,
            'basho_index': self.basho_index, 'day': self.day, 'finished': self.finished,
            'next_id': self.next_id, 'days': self.days, 'history': self.history, 'h2h': self.h2h,
            'news': self.news, 'used_names': sorted(self.used_names),
            'rikishi': [dict(vars(r)) for r in self.rikishi.values()],
        }

    @classmethod
    def from_dict(cls, d):
        if d.get('version') == 1:  # 能力値の目盛りを広げる前のデータは変換する
            for r in d['rikishi']:
                for k in ('cur', 'pot'):
                    r[k] = {a: max(1.0, min(100.0, 1.25 * v - 26.25)) for a, v in r[k].items()}
        elif d.get('version') != SAVE_VERSION:
            raise ValueError('対応していないセーブデータです')
        w = cls()
        for k in ('seed', 'start_year', 'basho_index', 'day', 'finished', 'next_id', 'days',
                  'history', 'h2h', 'news'):
            setattr(w, k, d[k])
        w.used_names = set(d['used_names'])
        w.rikishi = {r['id']: Rikishi.from_dict(r) for r in d['rikishi']}
        for r in w.rikishi.values():
            r.recompute_best()
        return w

    def save(self, path):
        with open(path, 'w', encoding='utf-8') as f:
            # json.dump は少しずつ書き出すので遅い。文字列にまとめてから書く
            f.write(json.dumps(self.to_dict(), ensure_ascii=False))

    @classmethod
    def load(cls, path):
        with open(path, encoding='utf-8') as f:
            return cls.from_dict(json.load(f))
