"""力士と世界のデータ構造と、セーブ(SQLite)の読み書き"""
import json
import random
from dataclasses import dataclass, field
from functools import lru_cache

from . import db
from .data import BASHO, WORD_NAMES, YOMI_ON, YOMI_PREFIX, YOMI_SPECIAL, YOMI_SUFFIX

ABILS = ['oshi', 'yotsu', 'waza', 'speed', 'power', 'mental']
ABIL_JP = {'oshi': '突き押し', 'yotsu': '四つ', 'waza': '技', 'speed': '出足', 'power': '足腰', 'mental': '精神'}
STYLES = ['押し', '四つ', '技']
RANK_ORDER = {'横綱': 0, '大関': 1, '関脇': 2, '小結': 3, '前頭': 4, '十両': 5}
SANSHO = ['殊勲賞', '敢闘賞', '技能賞']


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

    def makuuchi_total(self):
        es = [e for e in self.career if e['div'] == '幕内']
        return len(es), sum(e['w'] for e in es), sum(e['l'] for e in es), sum(e['a'] for e in es)


def _dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


# meta に入れる値と、まとめて1行にする値
SCALARS = ('seed', 'start_year', 'basho_index', 'day', 'finished', 'next_id')
BLOBS = ('days', 'h2h', 'news', 'used_names')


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
        # セーブ先と、書き込み済みの内容(変わった分だけを書くために覚えておく)
        self.path = None
        self.con = None
        self._rows = {}         # 力士id -> 書いた内容
        self._careers = {}      # 力士id -> 書いた経歴の数
        self._settled = set()   # 引退した状態を書き終えた力士。編集したら touch で外す
        self._blobs = {}
        self._history = 0

    def active(self, division=None):
        rs = [r for r in self.rikishi.values() if r.active and (division is None or r.division == division)]
        return sorted(rs, key=Rikishi.key)

    def basho_name(self, idx=None):
        idx = self.basho_index if idx is None else idx
        month, name = BASHO[idx % 6]
        return f'{self.start_year + idx // 6}年{month}月 {name}'

    # ---- セーブ ----
    def touch(self, rid):
        """引退力士を書き換えたときに呼ぶ(次の flush で書き直す)"""
        self._settled.discard(rid)

    def flush(self):
        """変わった分をセーブに書く。確定はしない"""
        con = self.con
        for ord_, r in enumerate(self.rikishi.values()):
            if r.id in self._settled:
                continue
            row = _dumps({k: v for k, v in vars(r).items() if k != 'career'})
            if self._rows.get(r.id) != row:
                con.execute('INSERT OR REPLACE INTO rikishi VALUES(?,?,?)', (r.id, ord_, row))
                self._rows[r.id] = row
            done = self._careers.get(r.id, 0)
            if len(r.career) > done:
                con.executemany('INSERT INTO career VALUES(?,?,?)',
                                [(r.id, n, _dumps(e)) for n, e in enumerate(r.career[done:], done)])
                self._careers[r.id] = len(r.career)
            if not r.active:
                self._settled.add(r.id)
        con.executemany('INSERT INTO history VALUES(?,?)',
                        [(n, _dumps(h)) for n, h in enumerate(self.history[self._history:], self._history)])
        self._history = len(self.history)
        for key in BLOBS:
            value = getattr(self, key)
            text = _dumps(sorted(value) if key == 'used_names' else value)
            if self._blobs.get(key) != text:
                con.execute('INSERT OR REPLACE INTO state VALUES(?,?)', (key, text))
                self._blobs[key] = text
        db.set_meta(con, **{k: getattr(self, k) for k in SCALARS})
        db.save_rng(con, self.rng)


def load(path):
    """セーブを開いて世界を返す"""
    con = db.connect(path)
    try:
        w = World()
        w.path, w.con = path, con
        for key, value in db.get_meta(con, *SCALARS).items():
            setattr(w, key, value)
        w.rng = db.load_rng(con)
        for key, text in con.execute('SELECT key, data FROM state'):
            setattr(w, key, json.loads(text))
            w._blobs[key] = text
        w.used_names = set(w.used_names)
        # 力士の並び順は結果(同点の扱いなど)に関わるので、作ったときの順で読む
        for rid, text in con.execute('SELECT id, data FROM rikishi ORDER BY ord'):
            r = w.rikishi[rid] = Rikishi(**json.loads(text))
            w._rows[rid] = text
            if not r.active:
                w._settled.add(rid)
        for rid, text in con.execute('SELECT rikishi_id, data FROM career ORDER BY rikishi_id, n'):
            w.rikishi[rid].career.append(json.loads(text))
        w._careers = {rid: len(r.career) for rid, r in w.rikishi.items()}
        w.history = [json.loads(text) for text, in con.execute('SELECT data FROM history ORDER BY n')]
        w._history = len(w.history)
    except BaseException:
        con.close()
        raise
    return w
