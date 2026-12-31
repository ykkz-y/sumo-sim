"""シミュレーション本体: 力士生成・取組・取組編成・番付編成・世代交代"""
import bisect
import math
import random

from . import data
from .model import ABILS, RANK_ORDER, SANSHO, Rikishi, World

MAKUUCHI_SIZE = 42
JURYO_SIZE = 28
SCALE = 6.0             # 実力差 → 勝率の変換幅 (差10で約84%)。小さいほど力の差が勝敗に出る
MAKUSHITA_LEVEL = 50.0  # 十両が奇数のとき相手になる幕下力士の実力
KYUJO_MID = 13.0        # 場所中にこれ以上の怪我で途中休場
KYUJO_START = 14.0      # 場所前にこれ以上の怪我が残っていれば全休
YOKOZUNA_KYUJO = 0.6    # 横綱は勝ち越しに残り日数のこの割合より多く勝つ必要が出たら途中休場
YOKOZUNA_RETIRE_N = 2   # 横綱はこの場所数続けて YOKOZUNA_RETIRE_W 勝未満(休場を含む)なら引退。
                        # 力の落ちた横綱が長く居座ると、横綱の勝率が現実より下がる
YOKOZUNA_RETIRE_W = 10
                        # ただし全盛期を過ぎて衰え始める年齢(peak_age + PRIME_YEARS)から
YOKOZUNA_FIRST_BONUS = 1.5  # 横綱として初優勝するまで、強さに足す値(優勝しないまま引退する横綱を減らす)
KADOBAN_BONUS = 3.0     # カド番の大関の強さに足す値(現実のカド番は、皆勤すれば9割が勝ち越す)
KACHIKOSHI_BONUS = 0.0  # 7勝で負けがKACHIKOSHI_FROM以上(勝ち越しに王手)の力士の強さに足す値
KACHIKOSHI_FROM = 5
LEADER_BONUS = 3.0      # 終盤に単独で先頭に立つ力士の強さに足す値(大きいほど優勝決定戦が減り、全勝優勝が増える)
LEADER_START_DAY = 14   # LEADER_BONUS を足し始める日
PAIR_RECORD_W = 1.2     # 8日目以降、成績の差を取組の組み方にどれだけ効かせるか
OZEKI_WINS = 33         # 大関昇進の目安(三役で直近3場所の勝ち星。直近は10勝以上)
KOMUSUBI_UP_WINS = 10   # 小結でこの勝ち数以上なら、関脇に空きがなくても関脇に上げる
HARIDASHI = {1: 8}  # 前頭n枚目でこの勝ち数以上なら、三役に空きがなくても張出小結にする
# 割崩し: 優勝争いに絡んだ平幕下位を、終盤に横綱・大関(足りなければ関脇)と当てる
WARI_START_DAY = 11     # この日の取組から
WARI_MIN_NUM = 8        # 前頭この枚数以下が対象
WARI_LOSS_GAP = 1       # 幕内の最少敗数との差がこれ以内(0 = 先頭に並んでいる)
WARI_MAX_LOSSES = 3     # かつ敗数(休みを含む)がこれ以内
WARI_MAX_UPPER = 3      # 1場所で上位(関脇以上)と当たるのはここまで(自然に組まれた分も含む)
WARI_BONUS = 80         # 取組編成で優先する強さ
# 終盤は優勝争いをしている力士どうし(まだ当たっていない組)を優先して当てる
CONTEND_START_DAY = 11  # この日の取組から
CONTEND_GAP = 1         # 幕内の最少敗数との差がこれ以内の力士が対象
CONTEND_BONUS = 120     # 取組編成で優先する強さ

JURYO_LEND_POOL = 6     # 幕内が奇数の日は、十両の上位この人数の中から1人借りる
JURYO_OPP_RANGE = 3    # 幕内に借りた十両力士の相手は、幕内最下位からこの枚数以内の前頭
JURYO_OPP_PENALTY = 400  # それより上と組むときの罰点(ほかに組めないときだけ組まれる)

STYLE_W = {
    '押し': {'oshi': .45, 'yotsu': .05, 'waza': .10, 'speed': .20, 'power': .20},
    '四つ': {'oshi': .10, 'yotsu': .45, 'waza': .10, 'speed': .10, 'power': .25},
    '技': {'oshi': .10, 'yotsu': .15, 'waza': .40, 'speed': .25, 'power': .10},
}
STYLE_BIAS = {
    '押し': {'oshi': 7, 'yotsu': -7, 'waza': -3, 'speed': 2, 'power': 1},
    '四つ': {'oshi': -6, 'yotsu': 7, 'waza': 0, 'speed': -3, 'power': 3},
    '技': {'oshi': -4, 'yotsu': 0, 'waza': 9, 'speed': 5, 'power': -6},
}
# 押しは技に強く、技は四つに強く、四つは押しに強い
STYLE_ADV = {('押し', '技'), ('技', '四つ'), ('四つ', '押し')}
# 能力値の目盛り。内部の基準の値 x を ABIL_K * x - ABIL_B に広げて表示・保存する
# (幕内がおおよそ60〜95に散らばる)。勝敗の計算では基準の値に戻すので、勝率のバランスは変わらない
ABIL_K = 1.25
ABIL_B = 26.25
TALENT_SPREAD = 8     # 素質の散らばり(指数分布の平均)。大きいほど大関・横綱級が多く現れる
TALENT_KNEE = 92      # 素質がこれを超えた分は
TALENT_SOFT = 0.5     # この割合に縮める
PRIME_YEARS = 3       # 全盛期の年齢を過ぎてから衰え始めるまでの年数
CONDITION_SD = 2.5    # 場所ごとの調子のぶれ(標準偏差)
GROWTH = 0.06         # 若いうちに「現在」が「素質」へ近づく速さ(1場所で差のこの割合)
DECLINE = {'speed': 1.3, 'power': 1.0, 'oshi': 1.0, 'yotsu': 0.9, 'waza': 0.6, 'mental': 0.2}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def to_abil(x):
    """基準の値 → 能力値の目盛り"""
    return ABIL_K * x - ABIL_B


def from_abil(v):
    """能力値の目盛り → 基準の値"""
    return (v + ABIL_B) / ABIL_K


def overall(r):
    return sum(r.cur[k] * v for k, v in STYLE_W[r.style].items())


# ---------------------------------------------------------------- 力士生成

ALL_NAMES = sorted({p + s for p in data.PREFIX for s in data.SUFFIX
                    if len(p + s) <= 5 and p + s not in data.BLOCKED_NAMES})
WORD_RATE = 0.1        # 新しい四股名を実在の単語(data.WORD_NAMES)から選ぶ割合。使い切ったら組み合わせだけにする
NAME_REUSE_POOL = 100  # 名前が尽きたら、引退から時間のたった順にこの数の中から引き継ぐ


def gen_name(world):
    """新しい四股名。部品の組み合わせ(約5400通り)が尽きたら、引退力士の四股名を引き継ぐ"""
    rng = world.rng
    if rng.random() < WORD_RATE:
        words = [n for n in data.WORD_NAMES if n not in world.used_names]
        if words:
            name = rng.choice(words)
            world.used_names.add(name)
            return name
    for _ in range(200):
        name = rng.choice(data.PREFIX) + rng.choice(data.SUFFIX)
        if name not in world.used_names and name not in data.BLOCKED_NAMES and len(name) <= 5:
            world.used_names.add(name)
            return name
    # 未使用の名前が少なくなったら、残りから直接選ぶ
    free = [n for n in ALL_NAMES if n not in world.used_names]
    if free:
        name = rng.choice(free)
        world.used_names.add(name)
        return name
    # すべて使い切ったら、現役が名乗っていない四股名を、最後の名乗り手の引退が古いものから引き継ぐ
    # (現実の二代目・三代目のように)。横綱の四股名は止め名として引き継がない
    taken = {r.shikona for r in world.rikishi.values() if r.active or r.best_key[0] == 0}
    last = {}
    for r in world.rikishi.values():
        if not r.active:
            last[r.shikona] = max(last.get(r.shikona, -1), r.retired_at)
    # まだ使っていない単語は WORD_RATE の割合で出すので、ここには含めない
    names = ALL_NAMES + [n for n in data.WORD_NAMES if n in world.used_names]
    cands = sorted((n for n in names if n not in taken), key=lambda n: (last.get(n, -1), n))
    return rng.choice(cands[:NAME_REUSE_POOL])


def rand_talent(rng):
    """素質。大半は平凡で、まれに突出した力士が現れる (指数分布)。
    飛び抜けた素質が出すぎると上位を独占して大関が減るので、TALENT_KNEE を超えた分は縮める"""
    t = 58 + rng.expovariate(1 / TALENT_SPREAD)
    if t > TALENT_KNEE:
        t = TALENT_KNEE + (t - TALENT_KNEE) * TALENT_SOFT
    return clamp(t, 50, 99)


def gen_rikishi(world, age, talent=None):
    rng = world.rng
    talent = rand_talent(rng) if talent is None else talent
    style = rng.choices(['押し', '四つ', '技'], [45, 40, 15])[0]
    pot = {k: talent + STYLE_BIAS[style].get(k, 0) + rng.gauss(0, 4) for k in ABILS}
    pot['mental'] = rng.gauss(talent * 0.5 + 25, 10)
    pot = {k: clamp(to_abil(v), 1, 100) for k, v in pot.items()}
    weight = {'押し': rng.gauss(168, 14), '四つ': rng.gauss(162, 12), '技': rng.gauss(132, 11)}[style]
    r = Rikishi(
        id=world.next_id, shikona=gen_name(world),
        shusshin=rng.choices([s for s, _ in data.SHUSSHIN], [w for _, w in data.SHUSSHIN])[0],
        age=age, height=int(clamp(rng.gauss(184, 6), 168, 204)), weight=int(clamp(weight, 100, 230)),
        style=style, cur=dict(pot), pot=pot, peak_age=rng.uniform(26, 30.5), debut=world.basho_index,
    )
    world.next_id += 1
    # 年齢に応じた現在の能力
    for k in ABILS:
        if age < r.peak_age:
            r.cur[k] = pot[k] - 18 * ABIL_K * 0.94 ** ((age - 18) * 6)
        elif age > r.peak_age + 2:
            t = age - r.peak_age - 2
            r.cur[k] = pot[k] - (1.2 * t + 0.24 * t * t) * DECLINE[k] * ABIL_K
        r.cur[k] = clamp(r.cur[k], 1, 100)
    return r


def new_world(seed=None):
    w = World()
    if seed is not None:
        w.seed = seed
        w.rng = random.Random(seed)
    rng = w.rng
    cands = [gen_rikishi(w, rng.uniform(20, 35.5)) for _ in range(125)]
    cands.sort(key=overall, reverse=True)
    for r in cands[MAKUUCHI_SIZE + JURYO_SIZE:]:
        w.used_names.discard(r.shikona)
    chosen = cands[:MAKUUCHI_SIZE + JURYO_SIZE]
    slots = [('横綱', 2), ('大関', 3), ('関脇', 2), ('小結', 2), ('前頭', MAKUUCHI_SIZE - 9), ('十両', JURYO_SIZE)]
    i = 0
    for rank, n in slots:
        for j in range(n):
            r = chosen[i]
            r.rank, r.num, r.side = rank, j // 2 + 1, '東西'[j % 2]
            r.division = '十両' if rank == '十両' else '幕内'
            r.update_best()
            w.rikishi[r.id] = r
            i += 1
    start_basho(w)
    w.news.insert(0, f'{w.basho_name()} 番付発表')
    return w


def add_rikishi(world, r):
    """場所前に力士を追加する。十両最下位の力士と入れ替える。"""
    last = world.active('十両')[-1]
    r.rank, r.num, r.side, r.division = last.rank, last.num, last.side, '十両'
    r.debut = world.basho_index
    r.update_best()
    retire(world, last, '幕下陥落')
    world.rikishi[r.id] = r
    world.used_names.add(r.shikona)


def cond_text(r):
    return '好調' if r.condition >= 2 else '不調' if r.condition <= -2 else '普通'


def injury_text(r):
    if r.kyujo:
        return '休場'
    if r.injury <= 0.5:
        return ''
    return '軽傷' if r.injury < 5 else '負傷' if r.injury < KYUJO_MID else '重傷'


# ---------------------------------------------------------------- 一番の勝敗

def affinity(seed, a, b):
    """力士の組み合わせごとに固定の相性 (aから見た値)"""
    lo, hi = min(a, b), max(a, b)
    v = (((lo * 73856093) ^ (hi * 19349663) ^ (seed * 83492791)) % 2001) / 2000 * 5 - 2.5
    return v if a == lo else -v


H2H_MARKS = {'○': 'w', '●': 'l', '□': 'fw', '■': 'fl'}


def h2h_key(a, b):
    return f'{min(a, b)}-{max(a, b)}'


def h2h_term(world, a, b):
    """過去の対戦成績による得意・苦手 (aから見た値)"""
    rec = world.h2h.get(h2h_key(a.id, b.id))
    if not rec:
        return 0.0
    diff = rec[0] - rec[1] if a.id < b.id else rec[1] - rec[0]
    return clamp(diff * 0.25, -1.5, 1.5)


def strength(r, opp, day, leader):
    mental = from_abil(r.cur['mental'])
    s = from_abil(overall(r)) + r.condition - r.injury + (r.weight - 150) * 0.03 + (mental - 50) * 0.02
    if opp is not None and (r.style, opp.style) in STYLE_ADV:
        s += 2.0
    if r.kadoban:
        s += KADOBAN_BONUS
    if r.rank == '横綱' and not any(e['yusho'] for e in r.career if e['rank'] == '横綱'):
        s += YOKOZUNA_FIRST_BONUS
    if r.wins == 7 and r.losses >= KACHIKOSHI_FROM:  # 勝ち越しに王手の一番は気迫で強くなる
        s += KACHIKOSHI_BONUS
    under_pressure = ((day >= 12 and r.division == '幕内' and r.wins >= leader)
                      or (day == 15 and r.wins == 7)
                      or (r.kadoban and r.wins == 7))
    if under_pressure:
        s += (mental - 50) * 0.08
    return s


def sole_leader(world, day):
    """終盤に、優勝争いで単独の先頭に立っている力士の id。いなければ None"""
    if day < LEADER_START_DAY:
        return None
    lost = {r.id: r.losses + r.absences for r in world.active('幕内')}
    best = min(lost.values())
    top = [i for i, n in lost.items() if n == best]
    return top[0] if len(top) == 1 else None


def bout_prob(world, a, b, day, leader, sole=None):
    d = strength(a, b, day, leader) - strength(b, a, day, leader)
    if sole is not None:
        d += LEADER_BONUS * ((a.id == sole) - (b.id == sole))
    d += affinity(world.seed, a.id, b.id) + h2h_term(world, a, b)
    return 1 / (1 + math.exp(-d / SCALE))


def pick_kimarite(w, rng):
    g = {'押し': from_abil(w.cur['oshi']), '四つ': from_abil(w.cur['yotsu']), '技': from_abil(w.cur['waza']) * 0.6}
    g[w.style] *= 2.2
    group = rng.choices(list(g), list(g.values()))[0]
    ks = data.KIMARITE[group]
    return rng.choices([k for k, _ in ks], [v for _, v in ks])[0]


def roll_injury(world, r, day):
    rng = world.rng
    p = 0.0035
    if r.age > 26:
        p *= 1 + (r.age - 26) * 0.06
    p *= 1 + r.injury / 25
    if r.weight > 165:
        p *= 1 + (r.weight - 165) / 150
    if rng.random() >= p:
        return
    sev = min(35.0, rng.expovariate(1 / 8) + 2)
    r.injury += sev
    if sev >= 22:  # 大怪我は後遺症が残る
        for k in ('speed', 'power'):
            loss = rng.uniform(1, 4) * ABIL_K
            r.pot[k] = clamp(r.pot[k] - loss, 1, 100)
            r.cur[k] = clamp(r.cur[k] - loss, 1, 100)
    if r.injury >= KYUJO_MID and day < 15:
        r.fusen_pending = True
        if r.division == '幕内':
            world.news.append(f'{day}日目: {r.shikona}({r.label()})が負傷、{day + 1}日目から休場')


def apply_result(world, w, l, fusen):
    w.wins += 1
    l.losses += 1
    w.stars += '□' if fusen else '○'
    l.stars += '■' if fusen else '●'
    w.opponents.append(l.id)
    l.opponents.append(w.id)
    w.streak += 1
    w.best_streak = max(w.best_streak, w.streak)
    l.streak = 0
    if not fusen:
        rec = world.h2h.setdefault(h2h_key(w.id, l.id), [0, 0])
        rec[0 if w.id < l.id else 1] += 1
        if w.rank == '前頭' and l.rank == '横綱':
            w.kinboshi += 1
            w.kin_now += 1


def play(world, a, b, day, leader, division, sole=None):
    """一番取らせて取組結果の辞書を返す。両者休場なら None。"""
    rng = world.rng
    if a.fusen_pending and b.fusen_pending:
        for r in (a, b):
            r.stars += 'や'
            r.absences += 1
        return None
    if a.side == '西' and b.side == '東':
        a, b = b, a
    if a.fusen_pending or b.fusen_pending:
        w, l = (b, a) if a.fusen_pending else (a, b)
        apply_result(world, w, l, True)
        return {'a': a.id, 'b': b.id, 'w': w.id, 'k': '不戦', 'div': division}
    w, l = (a, b) if rng.random() < bout_prob(world, a, b, day, leader, sole) else (b, a)
    apply_result(world, w, l, False)
    roll_injury(world, a, day)
    roll_injury(world, b, day)
    return {'a': a.id, 'b': b.id, 'w': w.id, 'k': pick_kimarite(w, rng), 'div': division}


# ---------------------------------------------------------------- 取組編成

class _Budget(Exception):
    pass


def wari_targets(world, rs, day):
    """割崩しの対象。{優勝争いに絡む平幕下位の id: 当てたい上位力士の id の集合}

    現実の割崩しにならい、終盤に優勝争いをしている前頭下位を、まだ当たっていない
    横綱・大関(残っていなければ関脇)と組む。上位との対戦は自然に組まれた分も含めて
    WARI_MAX_UPPER 番まで。
    """
    if day < WARI_START_DAY:
        return {}

    def lost(r):
        return r.losses + r.absences
    best = min(lost(r) for r in world.active('幕内'))
    res = {}
    for c in rs:
        if (c.rank != '前頭' or c.num < WARI_MIN_NUM or lost(c) > WARI_MAX_LOSSES
                or lost(c) > best + WARI_LOSS_GAP):
            continue
        n_upper = sum(1 for i in c.opponents if RANK_ORDER[world.rikishi[i].rank] <= 2)
        if n_upper >= WARI_MAX_UPPER:
            continue
        unfaced = [u for u in rs if u.id not in c.opponents]
        ups = [u for u in unfaced if RANK_ORDER[u.rank] <= 1] or [u for u in unfaced if u.rank == '関脇']
        if ups:
            res[c.id] = {u.id for u in ups}
    return res


def contenders(world, rs, day):
    """終盤の優勝争いの力士。{id: (先頭との敗数差, 上位と当てられるか)}

    平幕は、割崩しと同じく上位(関脇以上)との対戦が WARI_MAX_UPPER 番に達していたら、
    それ以上は上位と当てない。
    """
    if day < CONTEND_START_DAY:
        return {}

    def lost(r):
        return r.losses + r.absences
    best = min(lost(r) for r in world.active('幕内'))
    res = {}
    for r in rs:
        if r.rank == '十両':  # 幕内に借りた十両力士は優勝争いに数えない
            continue
        if lost(r) - best <= CONTEND_GAP:
            n_upper = sum(1 for i in r.opponents if RANK_ORDER[world.rikishi[i].rank] <= 2)
            res[r.id] = (lost(r) - best, r.rank != '前頭' or n_upper < WARI_MAX_UPPER)
    return res


def make_pairs(rs, day, wari=None, contend=None, broken=None):
    """番付順に並んだ力士(偶数人)から、その日の取組を決める。

    序盤は番付の近い者同士、後半は成績の近い者同士を当てる。
    役力士同士の対戦は番付が上位の組み合わせほど終盤に回す。
    wari (wari_targets の結果) があれば、その力士と上位の対戦を優先する(割崩し)。
    contend (contenders の結果) があれば、優勝争いの力士どうしの対戦を優先する。
    先頭に並んだ平幕の割崩しのためなら、横綱・大関どうしや三役との取組も崩す
    (千秋楽の結びの横綱同士は除く)。崩した取組は broken (リスト) に入れる。
    ただし横綱・大関どうしの対戦は先に確定させ、崩さない。
    """
    idx = {r.id: i for i, r in enumerate(rs)}
    n_san = sum(1 for r in rs if RANK_ORDER[r.rank] <= 3)
    wari = wari or {}
    contend = contend or {}
    bottom = max((r.num for r in rs if r.rank == '前頭'), default=0)

    def cost(a, b):
        # 幕内が奇数の日に借りた十両力士は、現実と同じく前頭の最下位近くとだけ当てる
        if '十両' in (a.rank, b.rank):
            o = b if a.rank == '十両' else a
            far = bottom - o.num if o.rank == '前頭' else bottom + 10
            if far > JURYO_OPP_RANGE:
                return base_cost(a, b) + JURYO_OPP_PENALTY + far * 10
        return base_cost(a, b)

    def base_cost(a, b):
        ia, ib = idx[a.id], idx[b.id]
        if a.id in contend and b.id in contend and max(RANK_ORDER[a.rank], RANK_ORDER[b.rank]) > 1:
            # 横綱・大関どうしは予定日に必ず当たるので、ここでは前倒ししない
            (ga, ok_a), (gb, ok_b) = contend[a.id], contend[b.id]
            if (ok_a or RANK_ORDER[b.rank] > 2) and (ok_b or RANK_ORDER[a.rank] > 2):
                return -CONTEND_BONUS + (ga + gb) * 10  # 先頭に近い力士どうしほど優先
        if b.id in wari.get(a.id, ()) or a.id in wari.get(b.id, ()):
            # 上位の中では、13日目までは番付の低い相手から、14日目以降は高い相手を優先
            u = max(ia, ib)
            return -WARI_BONUS - (u if day < 14 else n_san - u)
        if ia < n_san and ib < n_san:
            target = 15 - (ia + ib - 1)
            if a.rank == b.rank == '横綱':  # 横綱同士は予定日より前には組まず、予定日以降は崩さない
                return -1000 if day >= target else 300 + (target - day) * 4
            if day >= target:
                return -50 - (day - target) * 2
            return 30 + (target - day) * 4
        c = abs(ia - ib)
        if day >= 8:
            c = c * max(0.25, 1 - (day - 7) * 0.1) + abs(a.wins - b.wins) * (day - 7) * PAIR_RECORD_W
        return c

    def solve(remaining, allow_rematch, budget):
        if not remaining:
            return []
        budget[0] -= 1
        if budget[0] < 0:
            raise _Budget()
        # 対戦可能な相手が最も少ない力士から決める (同数なら番付上位から)
        a = remaining[0]
        if not allow_rematch:
            ids = {r.id for r in remaining}
            a = min(remaining, key=lambda r: len(ids.difference(r.opponents)))
        rest = [x for x in remaining if x is not a]
        cands = []
        for b in rest:
            rematch = b.id in a.opponents
            if rematch and not allow_rematch:
                continue
            cands.append((cost(a, b) + (500 if rematch else 0), idx[b.id], b))
        cands.sort(key=lambda c: c[:2])
        for _, _, b in cands[:10]:
            res = solve([x for x in rest if x is not b], allow_rematch, budget)
            if res is not None:
                return [(a, b)] + res
        return None

    def improve(pairs):
        """2組の相手を入れ替えて不自然な取組を減らす"""
        def ok(a, b):
            return b.id not in a.opponents
        for _ in range(20):
            changed = False
            for i in range(len(pairs)):
                for j in range(i + 1, len(pairs)):
                    (a, b), (c, d) = pairs[i], pairs[j]
                    now = cost(a, b) + cost(c, d)
                    for p, q in (((a, c), (b, d)), ((a, d), (b, c))):
                        if ok(*p) and ok(*q) and cost(*p) + cost(*q) < now - 1e-9:
                            pairs[i], pairs[j] = p, q
                            (a, b), (c, d) = p, q
                            now = cost(a, b) + cost(c, d)
                            changed = True
            if not changed:
                break
        return pairs

    def order(pairs):
        """番付上位の力士が出る取組ほど先頭に (表示では逆順にして結びの一番にする)"""
        return sorted(pairs, key=lambda p: min(idx[p[0].id], idx[p[1].id]))

    # 横綱・大関どうしの対戦は、予定日を迎えたものを、ほかの取組より先に確定させる
    # (千秋楽の結びの横綱同士などは予定日を動かさない)。横綱・大関と関脇・小結の対戦は、
    # 早めに組まないと当たりきれなくなるものを確定させる。現実と同じく、休場しない限り必ず当たる。
    # (成績の近い平幕や割崩しの相手に取られて、上位どうしの対戦が抜けたり千秋楽の結びが
    # 横綱同士にならなかったりするのを防ぐ)
    ups = [r for r in rs if RANK_ORDER[r.rank] <= 1]
    sans = [r for r in rs if RANK_ORDER[r.rank] in (2, 3)]

    def target_of(a, b):
        return 15 - (idx[a.id] + idx[b.id] - 1)
    left = 16 - day  # 今日を含む残り日数
    # 三役との対戦に使える日数 = 残り日数 - 予定日が先にある横綱・大関どうしの対戦
    free = {a.id: left - sum(1 for b in ups if b is not a and b.id not in a.opponents and target_of(a, b) > day)
            for a in ups}
    free.update({a.id: left for a in sans})
    need = {a.id: sum(1 for b in sans if b.id not in a.opponents) for a in ups}
    need.update({a.id: sum(1 for b in ups if b.id not in a.opponents) for a in sans})
    due = []
    for i, a in enumerate(ups):
        for b in ups[i + 1:] + sans:
            if b.id in a.opponents:
                continue
            target = target_of(a, b)
            slack = min(free[a.id] - need[a.id], free[b.id] - need[b.id])
            if day >= target if b in ups else slack <= 1:
                # 横綱同士 → 横綱・大関どうし → 三役との対戦。その中では余裕のないもの → 予定日の早いもの
                due.append((a.rank != '横綱' or b.rank != '横綱', b not in ups, slack, target, idx[a.id], idx[b.id],
                            a, b))
    due.sort(key=lambda t: t[:5])
    fixed, used = [], set()

    # 割崩し: 先頭に並んだ平幕に当てたい上位が、全員ほかの上位との取組で埋まっているなら、
    # 優先度の低い取組を崩して当てる。千秋楽の結びの横綱同士(番付最上位の2人)は崩さない
    by_id = {r.id: r for r in rs}
    for cid, targets in (wari or {}).items():
        if contend.get(cid, (1,))[0] != 0 or cid in used:
            continue
        busy = {x.id for *_, a, b in due for x in (a, b)}
        if any(u not in busy and u not in used for u in targets):
            continue  # 空いている上位がいれば、ふつうの取組編成で当てる
        for k in range(len(due) - 1, -1, -1):
            a, b = due[k][-2:]
            if a.rank == b.rank == '横綱' and target_of(a, b) == 15:
                continue
            u = next((x for x in (a, b) if x.id in targets and x.id not in used), None)
            if u is not None:
                del due[k]
                fixed.append((by_id[cid], u))
                used |= {cid, u.id}
                if broken is not None:
                    broken.append((a, b))
                break
    for *_, a, b in due:
        if a.id not in used and b.id not in used:
            fixed.append((a, b))
            used |= {a.id, b.id}
    rest = [r for r in rs if r.id not in used]
    for allow in (False, True):
        try:
            res = solve(rest, allow, [4000])
        except _Budget:
            res = None
        if res is not None:
            return order(fixed + improve(res))  # 確定させた取組は入れ替えない
    return order(fixed + [(rest[i], rest[i + 1]) for i in range(0, len(rest), 2)])


# ---------------------------------------------------------------- 場所の進行

def advance_day(world):
    """1日進める。千秋楽終了後に呼ぶと次の場所の番付発表になる。"""
    if world.finished:
        next_basho(world)
        return
    day = world.day + 1
    mk, jr = world.active('幕内'), world.active('十両')
    pending = [r for r in mk + jr if r.fusen_pending]
    for r in mk + jr:
        if r.kyujo:
            r.stars += 'や'
            r.absences += 1
    m_act = [r for r in mk if not r.kyujo]
    j_act = [r for r in jr if not r.kyujo]
    if len(m_act) % 2 == 1 and j_act:
        # 幕内が奇数なら十両上位から1人借りる。現実と同じく日替わりにするため、
        # 今場所まだ幕内力士と当たった数の少ない者を選ぶ(同じ相手との再戦を避けられる)
        def n_mk(r):
            return sum(1 for i in r.opponents if world.rikishi[i].division == '幕内')
        j = min(j_act[:JURYO_LEND_POOL], key=lambda r: (n_mk(r), j_act.index(r)))
        j_act.remove(j)
        m_act.append(j)
    leader = max((r.wins for r in mk), default=0)
    sole = sole_leader(world, day)
    bouts = []
    wari = wari_targets(world, m_act, day)
    broken = []
    for a, b in make_pairs(m_act, day, wari, contenders(world, m_act, day), broken):
        if b.id in wari.get(a.id, ()) or a.id in wari.get(b.id, ()):
            c, u = (a, b) if a.id in wari else (b, a)
            world.news.append(f'{day}日目: 割崩し 優勝争いの{c.shikona}({c.label()} {c.record()})を'
                              f'{u.label()}{u.shikona}に当てる')
        bout = play(world, a, b, day, leader, '幕内', sole)
        if bout:
            bouts.append(bout)
    for a, b in broken:
        world.news.append(f'{day}日目: 割崩しのため予定の{a.label()}{a.shikona}-{b.label()}{b.shikona}を崩す')
    odd = j_act.pop() if len(j_act) % 2 == 1 else None
    for a, b in make_pairs(j_act, day):
        bout = play(world, a, b, day, leader, '十両')
        if bout:
            bouts.append(bout)
    if odd is not None:  # 十両が奇数なら幕下力士と対戦 (相手は記録しない)
        if odd.fusen_pending:
            odd.losses += 1
            odd.stars += '■'
        else:
            p = 1 / (1 + math.exp(-(strength(odd, None, day, leader) - MAKUSHITA_LEVEL) / SCALE))
            if world.rng.random() < p:
                odd.wins += 1
                odd.stars += '○'
            else:
                odd.losses += 1
                odd.stars += '●'
    for r in pending:
        r.fusen_pending = False
        r.kyujo = True
    if day < 15:  # 横綱は負け越しそうになったら翌日から休場する
        for r in mk:
            if (r.rank == '横綱' and not r.kyujo and not r.fusen_pending
                    and 8 - r.wins > YOKOZUNA_KYUJO * (15 - day)):
                r.kyujo = True
                world.news.append(f'{day}日目: {r.shikona}({r.label()})が{r.record()}で{day + 1}日目から休場')
    world.days.append(bouts)
    world.day = day
    if day == 15:
        finish_basho(world)


def run_playoff(world, cands):
    """優勝決定戦。(優勝者, 説明) を返す。"""
    rng = world.rng

    def fight(a, b):
        return (a, b) if rng.random() < bout_prob(world, a, b, 16, 99) else (b, a)

    cands = list(cands)
    rng.shuffle(cands)
    names = '・'.join(r.shikona for r in sorted(cands, key=Rikishi.key))
    while len(cands) > 3:  # 4人以上はトーナメントで絞る
        nxt = [cands.pop()] if len(cands) % 2 == 1 else []
        for i in range(0, len(cands), 2):
            nxt.append(fight(cands[i], cands[i + 1])[0])
        cands = nxt
    if len(cands) == 2:
        champ = fight(*cands)[0]
    elif len(cands) == 3:  # 巴戦: 2連勝した者が優勝
        winner, challenger = fight(cands[0], cands[1])
        waiting = cands[2]
        while True:
            w, l = fight(winner, waiting)
            if w is winner:
                break
            winner, challenger, waiting = w, l, challenger
        champ = winner
    else:
        champ = cands[0]
    kind = '巴戦' if names.count('・') == 2 else '決定戦'
    return champ, f'{kind}({names})'


def bout_log(world, r):
    """今場所の日ごとの取組。[相手id, 決まり手] の並びで、休場や幕下力士との対戦の日は None。
    勝ち負けは同じ日の星(r.stars)で分かる。"""
    log = []
    for bouts in world.days:
        b = next((b for b in bouts if r.id in (b['a'], b['b'])), None)
        log.append([b['b'] if b['a'] == r.id else b['a'], b['k']] if b else None)
    return log


def head_to_heads(world, r):
    """r の相手ごとの対戦成績。相手id -> {'w': 勝, 'l': 敗, 'fw': 不戦勝, 'fl': 不戦敗, 'bouts': [...]}。
    bouts は古い順の (場所番号, 日, 星, 決まり手)。勝敗に不戦は含めない。
    world.h2h は引退した力士の分が消えるので、経歴の取組から数える。"""
    logs = [(e['b'], e['stars'], e['bouts']) for e in r.career if 'bouts' in e]
    if r.active and world.day and not world.finished:  # 場所中の分はまだ経歴に無い
        logs.append((world.basho_index, r.stars, bout_log(world, r)))
    res = {}

    def rec(oid):
        return res.setdefault(oid, {'w': 0, 'l': 0, 'fw': 0, 'fl': 0, 'bouts': []})

    for basho, stars, log in logs:
        for day, (mark, bout) in enumerate(zip(stars, log), 1):
            if bout and mark in H2H_MARKS:
                o = rec(bout[0])
                o[H2H_MARKS[mark]] += 1
                o['bouts'].append((basho, day, mark, bout[1]))
    # 取組の記録を始める前の対戦は経歴に無いが、現役どうしなら world.h2h に通算の勝敗がある
    sid = str(r.id)
    for k, (lo_w, hi_w) in world.h2h.items():
        a, b = k.split('-')
        if sid in (a, b):
            o = rec(int(b if a == sid else a))
            o['w'], o['l'] = (lo_w, hi_w) if a == sid else (hi_w, lo_w)
    return res


def finish_basho(world):
    mk = world.active('幕内')
    top = max(r.wins for r in mk)
    cands = [r for r in mk if r.wins == top]
    playoff = ''
    if len(cands) > 1:
        champ, playoff = run_playoff(world, cands)
        jun = [r for r in cands if r is not champ]
    else:
        champ = cands[0]
        second = max(r.wins for r in mk if r is not champ)
        jun = [r for r in mk if r.wins == second and r is not champ]
    champ.yusho += 1

    # 三賞: 関脇以下で勝ち越した力士が対象
    beaten = {}
    for bouts in world.days:
        for b in bouts:
            if b['k'] != '不戦':
                beaten.setdefault(b['w'], []).append(b['a'] if b['w'] == b['b'] else b['b'])
    elig = [r for r in mk if RANK_ORDER[r.rank] >= 2 and r.wins >= 8]
    sansho = {s: [] for s in SANSHO}

    def shukun_score(r):
        score = 0
        for oid in beaten.get(r.id, []):
            o = world.rikishi[oid]
            score += (3 if o.rank == '横綱' else 0) + (3 if o is champ else 0) + (1 if o.rank == '大関' else 0)
        return score
    if champ in elig:
        sansho['殊勲賞'].append(champ)
    best = max((r for r in elig if r is not champ), key=lambda r: (shukun_score(r), r.wins), default=None)
    if best is not None and shukun_score(best) >= 3 and best.wins >= 9:
        sansho['殊勲賞'].append(best)

    def is_new(r):
        return not any(e['div'] == '幕内' for e in r.career)
    kanto = [r for r in elig if r.wins >= 11 or (r.wins >= 10 and is_new(r))]
    sansho['敢闘賞'] = sorted(kanto, key=lambda r: -r.wins)[:2]
    waza_top = sorted(mk, key=lambda r: -r.cur['waza'])[:8]
    gino = [r for r in elig if r.wins >= 9 and r in waza_top]
    if gino:
        sansho['技能賞'].append(max(gino, key=lambda r: (r.wins, r.cur['waza'])))

    for s, rs in sansho.items():
        for r in rs:
            r.sansho[s] += 1
    for r in world.active():
        r.career.append({
            'b': world.basho_index, 'label': r.label(), 'rank': r.rank, 'div': r.division,
            'k': list(r.key()), 'w': r.wins, 'l': r.losses, 'a': r.absences, 'stars': r.stars,
            'yusho': r is champ, 'jun': r in jun, 'kin': r.kin_now,
            'sansho': [s for s in SANSHO if r in sansho[s]], 'bouts': bout_log(world, r),
        })
    world.history.append({
        'b': world.basho_index, 'yusho': champ.id, 'label': champ.label(), 'w': champ.wins,
        'l': champ.losses, 'playoff': playoff, 'jun': [r.id for r in jun],
        'sansho': {s: [r.id for r in rs] for s, rs in sansho.items()},
    })
    world.finished = True
    world.news.append(f'優勝: {champ.shikona}({champ.label()}) {champ.record()} {champ.yusho}回目'
                      + (f' ※{playoff}' if playoff else ''))
    for s in SANSHO:
        world.news.append(f'{s}: ' + ('、'.join(f'{r.shikona}({r.record()})' for r in sansho[s]) or '該当なし'))
    if world.basho_index % 6 == 5:  # 九州場所で年間最多勝を発表
        year = world.start_year + world.basho_index // 6
        totals = annual_wins(world).get(year)
        if totals:
            leaders, best = annual_leaders(world, totals)
            world.news.append(f'{year}年 年間最多勝: ' + '、'.join(r.shikona for r in leaders) + f' {best}勝')


# ---------------------------------------------------------------- 場所間の処理

def retire(world, r, reason):
    r.active = False
    r.retired_at = world.basho_index
    r.retire_reason = reason
    sid = str(r.id)
    for k in [k for k in world.h2h if sid in k.split('-')]:
        del world.h2h[k]


def decide_retirements(world, news):
    rng = world.rng
    for r in world.active():
        make_koshi = r.wins < 8
        retiring = False
        if r.rank == '横綱':
            ys = [e for e in r.career if e['rank'] == '横綱']
            n = YOKOZUNA_RETIRE_N
            if len(ys) >= n and all(e['w'] < YOKOZUNA_RETIRE_W for e in ys[-n:]) and r.age >= r.peak_age + PRIME_YEARS:
                retiring = True
        else:
            p = 0.0
            if r.age >= 40:
                p = 1.0
            elif r.division == '十両':
                if make_koshi and any(e['rank'] in ('横綱', '大関') for e in r.career):
                    p = 0.7
                elif r.age >= 35:
                    p = 0.6 if make_koshi else 0.2
                elif r.age >= 32 and make_koshi:
                    p = 0.25
            elif make_koshi:
                if r.age >= 37:
                    p = 0.35
                elif r.age >= 34 and r.wins <= 4:
                    p = 0.15
            if r.injury >= 25 and r.age >= 31:
                p += 0.3
            retiring = rng.random() < p
        if retiring:
            news.append(f'引退: {r.shikona}({r.label()}、{int(r.age)}歳、最高位{r.best_label})')
            retire(world, r, '引退')


def yokozuna_status(r):
    """横綱昇進の判定。'standard'(2場所連続優勝またはそれに準ずる)/'borderline'(諮問候補)/None"""
    es = r.career[-2:]
    if len(es) < 2 or any(e['rank'] != '大関' for e in es):
        return None
    prev, last = es
    if last['yusho'] and (prev['yusho'] or (prev['jun'] and prev['w'] >= 13)):
        return 'standard'
    if last['jun'] and last['w'] >= 13 and prev['yusho']:
        return 'standard'
    if ((last['yusho'] and prev['w'] >= 12)
            or (last['jun'] and last['w'] >= 12 and prev['yusho'])
            or (last['jun'] and last['w'] >= 13 and prev['jun'] and prev['w'] >= 13)):
        return 'borderline'
    return None


def ozeki_status(r):
    """大関昇進の判定。'standard'(三役で直近3場所33勝・直近10勝以上)/'borderline'(諮問候補)/None
    起点(3場所前)は前頭1枚目でもよく、目安は三役起点と同じ。"""
    es = r.career[-3:]
    if len(es) < 3 or any(e['w'] < 8 for e in es):
        return None
    hira = es[0]['rank'] == '前頭' and es[0]['k'][1] == 1
    if not (hira or es[0]['rank'] in ('関脇', '小結')) or any(e['rank'] not in ('関脇', '小結') for e in es[1:]):
        return None
    total, last = sum(e['w'] for e in es), es[-1]['w']
    if total >= OZEKI_WINS and last >= 10:
        return 'standard'
    if (total >= OZEKI_WINS - 2 and last >= 10) or (total >= OZEKI_WINS + 1 and last >= 9):
        return 'borderline'
    return None


def ozeki_32(r):
    """目安に1勝届かない大関候補を、諮問しないで進めるときに昇進させるか。
    現実(1969年以降)の32勝は12例中6例が昇進。前頭筆頭が起点だと見送られ、直近の優勝か
    関脇での3場所なら昇進することが多い。この条件だと12例中10例で現実の判断と一致する"""
    es = r.career[-3:]
    if sum(e['w'] for e in es) != OZEKI_WINS - 1 or es[-1]['w'] < 10:
        return False
    if any(e['rank'] not in ('関脇', '小結') for e in es):
        return False
    return es[-1]['yusho'] or all(e['rank'] == '関脇' for e in es)


def _drive(steps, decide):
    """番付編成を最後まで進める。途中の諮問には decide で答える"""
    try:
        question = next(steps)
        while True:
            question = steps.send(decide(*question))
    except StopIteration:
        pass


def banzuke_steps(world, news, ask):
    """番付を編成するジェネレーター。ask なら昇進候補ごとに (kind, r, recommended) を yield して中断し、
    send で返した bool を答えとして再開する。ask でなければ中断せず、目安を満たした場合のみ昇進させる。
    画面側が答えを待ってから続けられるようにするため、コールバックではなくこの形にしている。"""
    rng = world.rng
    act = world.active()
    old_key = {r.id: r.key() for r in act}
    old_div = {r.id: r.division for r in act}
    n_mae_old = sum(1 for r in act if r.rank == '前頭')

    def net(r):
        return r.wins - r.losses - r.absences

    def by_result(rs):
        return sorted(rs, key=lambda r: (-r.wins, old_key[r.id]))

    def consult(kind, r, status):
        if status is None:
            return False
        if ask:
            ok = yield (kind, r, status == 'standard')
        else:  # 諮問しないときは目安どおり。32勝は現実の判断にならって一部を昇進させる
            ok = status == 'standard' or (kind == '大関' and ozeki_32(r))
        if not ok and ask:
            news.append(f'{kind}昇進見送り: {r.shikona}')
        return ok

    yokozuna = by_result(r for r in act if r.rank == '横綱')
    ozeki, demoted, new_yokozuna, new_ozeki = [], [], [], []
    for r in (r for r in act if r.rank == '大関'):
        if (yield from consult('横綱', r, yokozuna_status(r))):
            new_yokozuna.append(r)
            r.kadoban = False
            news.append(f'新横綱: {r.shikona}')
        elif r.wins < 8 and r.kadoban:
            demoted.append(r)
            r.kadoban, r.ozeki_return = False, True
            news.append(f'大関陥落: {r.shikona}(来場所10勝以上で復帰)')
        else:
            r.kadoban = r.wins < 8
            ozeki.append(r)
            if r.kadoban:
                news.append(f'カド番: {r.shikona}')

    sekiwake, kom_keep, sek78, pool, base = list(demoted), [], [], [], {}
    for r in (r for r in act if r.rank in ('関脇', '小結')):
        if r.rank == '関脇' and r.ozeki_return:
            r.ozeki_return = False
            if r.wins >= 10:
                new_ozeki.append(r)
                news.append(f'大関復帰: {r.shikona}')
                continue
        if (yield from consult('大関', r, ozeki_status(r))):
            new_ozeki.append(r)
            news.append(f'新大関: {r.shikona}')
        elif r.rank == '関脇':
            if r.wins >= 8:
                sekiwake.append(r)
            elif r.wins == 7:
                sek78.append(r)
            else:
                pool.append(r)
                base[r.id] = -4
        elif r.wins >= KOMUSUBI_UP_WINS:
            sekiwake.append(r)
        elif r.wins >= 8:
            kom_keep.append(r)
        else:
            pool.append(r)
            base[r.id] = -2
    for r in act:
        if r.rank in ('前頭', '十両'):
            pool.append(r)
            base[r.id] = (n_mae_old if r.rank == '十両' else 0) + 2 * (r.num - 1) + (r.side == '西')

    # 想定位置: 勝ち越し/負け越し1つにつき1枚(2つ分)上下
    pos = {r.id: base[r.id] - 2 * net(r) for r in pool}

    def take_best(need_kk=True):
        cs = [r for r in pool if old_div[r.id] == '幕内' and (r.wins >= 8 or not need_kk)]
        if not cs:
            return None
        r = min(cs, key=lambda r: (pos[r.id], old_key[r.id]))
        pool.remove(r)
        return r

    kom_keep = by_result(kom_keep)
    while len(sekiwake) < 2:
        r = kom_keep.pop(0) if kom_keep else take_best() or (sek78.pop(0) if sek78 else take_best(False))
        sekiwake.append(r)
    komusubi = kom_keep
    for r in sek78:
        if len(komusubi) < 2:
            komusubi.append(r)
        else:
            pool.append(r)
            pos[r.id] = -1
    while len(komusubi) < 2:
        komusubi.append(take_best() or take_best(False))
    # 三役に空きがなくても、前頭上位で十分に勝ち越した力士は張出小結にする
    for r in sorted((r for r in pool if r.rank == '前頭' and r.wins >= HARIDASHI.get(r.num, 99)),
                    key=lambda r: (pos[r.id], old_key[r.id])):
        pool.remove(r)
        komusubi.append(r)

    # 十両から幕下への陥落
    for r in list(pool):
        if r.rank == '十両' and r.wins < 8 and pos[r.id] > n_mae_old + JURYO_SIZE - 1:
            pool.remove(r)
            news.append(f'幕下陥落: {r.shikona}({r.label()} {r.record()})')
            retire(world, r, '幕下陥落')

    top = yokozuna + new_yokozuna + by_result(ozeki) + new_ozeki
    sekiwake = demoted + by_result(r for r in sekiwake if r not in demoted)
    komusubi = by_result(komusubi)
    n_upper = len(top) + len(sekiwake) + len(komusubi)
    n_mae = MAKUUCHI_SIZE - n_upper

    # 空いた枠は新十両で埋める
    for i in range(MAKUUCHI_SIZE + JURYO_SIZE - n_upper - len(pool)):
        age = rng.uniform(19, 25.5)
        r = gen_rikishi(world, age, clamp(rand_talent(rng) - (age - 19) * 0.7, 50, 99))
        world.rikishi[r.id] = r
        pool.append(r)
        pos[r.id] = 1000 + i
        news.append(f'新十両: {r.shikona}({r.shusshin}出身、{int(r.age)}歳)')

    pool.sort(key=lambda r: (pos[r.id], old_key.get(r.id, (9, 0, 0))))
    slots = [('前頭', i // 2 + 1, '東西'[i % 2]) for i in range(n_mae)]
    slots += [('十両', i // 2 + 1, '東西'[i % 2]) for i in range(len(pool) - n_mae)]

    slot_keys = [(RANK_ORDER[rank], num, int(side == '西')) for rank, num, side in slots]

    def violation(r, i):
        """勝ち越したのに下がる/負け越したのに上がるのは不自然なので、その枚数を数える"""
        ok = old_key.get(r.id)
        if ok is None or ok[0] < 4:
            return 0
        if r.wins >= 8:
            return max(0, i - (bisect.bisect_right(slot_keys, ok) - 1))
        return max(0, bisect.bisect_left(slot_keys, ok) - i)

    for _ in range(60):
        changed = False
        for i in range(len(pool) - 1):
            a, b = pool[i], pool[i + 1]
            if violation(a, i) + violation(b, i + 1) > violation(a, i + 1) + violation(b, i):
                pool[i], pool[i + 1] = b, a
                changed = True
        if not changed:
            break

    def assign(rs, rank):
        for i, r in enumerate(rs):
            r.rank, r.num, r.side, r.division = rank, i // 2 + 1, '東西'[i % 2], '幕内'
    assign(yokozuna + new_yokozuna, '横綱')
    assign(by_result(ozeki) + new_ozeki, '大関')
    assign(sekiwake, '関脇')
    assign(komusubi, '小結')
    for r, (rank, num, side) in zip(pool, slots):
        r.rank, r.num, r.side = rank, num, side
        r.division = '幕内' if rank == '前頭' else '十両'
        if r.division == '幕内' and old_div.get(r.id) == '十両':
            first = not any(e['div'] == '幕内' for e in r.career)
            news.append(f'{"新入幕" if first else "再入幕"}: {r.shikona}({r.label()})')
    for r in world.active():
        r.update_best()


def develop(r, rng):
    """場所ごとの成長・衰え"""
    r.age += 1 / 6
    for k in ABILS:
        c = r.cur[k]
        if r.age < r.peak_age:
            c += (r.pot[k] - c) * GROWTH + rng.gauss(0, 0.3) * ABIL_K
        elif r.age < r.peak_age + PRIME_YEARS:
            c += rng.gauss(0, 0.3) * ABIL_K
        else:
            t = r.age - r.peak_age - PRIME_YEARS
            c -= ((0.2 + 0.08 * t) * DECLINE[k] + rng.gauss(0, 0.25)) * ABIL_K
        r.cur[k] = clamp(c, 1, 100)


def start_basho(world):
    """場所前の状態づくり: 調子を決め、成績をリセットし、全休を判定する"""
    rng = world.rng
    world.day, world.days, world.finished = 0, [], False
    for r in world.active():
        r.condition = rng.gauss(0, CONDITION_SD)
        r.stars, r.wins, r.losses, r.absences, r.opponents, r.kin_now = '', 0, 0, 0, [], 0
        r.fusen_pending = False
        r.kyujo = r.injury >= (9 if r.rank == '横綱' else KYUJO_START)
        if r.kyujo and r.division == '幕内':
            world.news.append(f'休場: {r.shikona}({r.label()})は初日から休場')


def next_basho(world, decide=None):
    """番付発表をして次の場所へ。decide(kind, r, recommended) -> bool を渡すと昇進候補ごとに判断を仰ぐ"""
    _drive(next_basho_steps(world, decide is not None), decide)


def next_basho_steps(world, ask):
    """next_basho を、諮問のたびに中断できる形にしたもの(banzuke_steps を参照)。
    中断している間の世界は編成の途中なので、保存や進行をしてはいけない"""
    news = []
    decide_retirements(world, news)
    yield from banzuke_steps(world, news, ask)
    world.basho_index += 1
    for r in world.active():
        if r.career:
            develop(r, world.rng)
        else:  # 新十両
            r.debut = world.basho_index
        r.injury = max(0.0, r.injury * world.rng.uniform(0.35, 0.7) - 3)
    order = ['新横綱', '横綱昇進見送り', '新大関', '大関昇進見送り', '大関復帰', '大関陥落', 'カド番',
             '新入幕', '再入幕', '引退', '新十両', '幕下陥落']
    news.sort(key=lambda s: order.index(s.split(':')[0]))
    world.news = [f'{world.basho_name()} 番付発表'] + news
    start_basho(world)


def finish_current_basho(world, decide=None):
    """今の場所を千秋楽まで進める (終了済みなら次の場所を千秋楽まで)"""
    if world.finished:
        next_basho(world, decide)
    while not world.finished:
        advance_day(world)


def annual_wins(world):
    """年ごとの幕内勝ち星。{年: {力士id: [勝, 敗, 休]}} (6場所すべて終わった年のみ)"""
    done = {world.start_year + h['b'] // 6 for h in world.history if h['b'] % 6 == 5}
    years = {}
    for r in world.rikishi.values():
        for e in r.career:
            y = world.start_year + e['b'] // 6
            if e['div'] == '幕内' and y in done:
                t = years.setdefault(y, {}).setdefault(r.id, [0, 0, 0])
                t[0] += e['w']
                t[1] += e['l']
                t[2] += e['a']
    return years


def annual_leaders(world, totals):
    """年間最多勝の力士 (同数なら複数) と勝数"""
    best = max(t[0] for t in totals.values())
    return [world.rikishi[i] for i, t in totals.items() if t[0] == best], best


def yokozuna_by_basho(world):
    """場所ごとの番付上の横綱 [[力士, ...], ...] (添字は場所番号)。番付発表済みなら今場所も含める"""
    out = [[] for _ in range(world.basho_index + 1)]
    for r in world.rikishi.values():
        bs = {e['b'] for e in r.career if e['rank'] == '横綱'}
        if r.active and r.rank == '横綱':
            bs.add(world.basho_index)
        for b in bs:
            out[b].append(r)
    first = {}
    for b, rs in enumerate(out):
        for r in rs:
            first.setdefault(r.id, b)
    for rs in out:
        rs.sort(key=lambda r: (first[r.id], r.id))
    return out


def yokozuna_eras(world, by_basho, match=None):
    """横綱の時代を (最初の場所, 最後の場所, 延べの横綱, 最少人数, 最多人数) で古い順に返す。
    match がなければ顔ぶれが変わるごとに区切り、match(人数) を渡すとそれを満たす続いた期間をまとめる"""
    eras = []
    for b, rs in enumerate(by_basho):
        n = len(rs)
        if match and not match(n):
            continue
        if eras and eras[-1][1] == b - 1 and (match or rs == by_basho[b - 1]):
            s, _, names, lo, hi = eras[-1]
            eras[-1] = (s, b, names + [r for r in rs if r not in names], min(lo, n), max(hi, n))
        else:
            eras.append((b, b, list(rs), n, n))
    return eras


def yokozuna_change(by_basho, b):
    """場所 b の番付で前の場所から横綱の顔ぶれがどう変わったか (新横綱, いなくなった横綱)"""
    if not 0 < b < len(by_basho):
        return [], []
    prev, now = by_basho[b - 1], by_basho[b]
    return [r for r in now if r not in prev], [r for r in prev if r not in now]
