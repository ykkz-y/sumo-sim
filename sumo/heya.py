"""部屋: 所属の割り振り、師匠の継承、独立による創設、閉鎖

部屋の記録 (world.heya の各要素):
  id, name(部屋名), kan(四股名の冠), rate(冠を付ける割合), founded(創設した場所。-1 = 開始時から), closed(閉鎖した場所。-1 = 存続),
  parent(独立元の部屋id。-1 = なし), masters(歴代師匠 [{'id': 力士id(-1 = 記録なし), 'from': 就任した場所}]),
  age(今の師匠の年齢), heir(継承が決まっている力士id。-1 = なし)
"""
from . import data

HEYA_COUNT = 28          # 開始時の部屋の数
HEYA_MAX = 36            # これを超えていると独立しにくく、閉鎖しやすい
HEYA_MIN = 20            # これを下回っていると独立しやすい
KANMURI_RATES = [0.9, 0.9, 0.5, 0.5, 0.2]  # 新十両が部屋の冠を付ける割合。部屋ごとにこの中から決まる
TAIL_RATE = 0.5          # 冠を付けない力士が、師匠の四股名の下の字をもらう割合
MASTER_RETIRE = 65       # 師匠の定年
HEIR_AGE = 55            # 弟子が引退したとき、師匠がこの年齢以上なら後継者になる
FOUND_P = {0: 0.6, 1: 0.4, 2: 0.1, 3: 0.08}  # 最高位(横綱・大関・関脇・小結)ごとの独立する確率


def is_open(h):
    return h['closed'] < 0


def open_heya(world):
    return [h for h in world.heya if is_open(h)]


def same(a, b):
    """同部屋か(本割では当てない)"""
    return a.heya >= 0 and a.heya == b.heya


def kanmuri_of(shikona, default):
    """四股名の頭にある冠(data.PREFIX のうち一番長く一致するもの)"""
    ps = [p for p in data.PREFIX if shikona.startswith(p)]
    return max(ps, key=len) if ps else default


def master_tail(world, h):
    """今の師匠の四股名から冠を除いた下の字 (豊雲 → 雲)。記録のない師匠なら空文字列"""
    m = h['masters'][-1]['id']
    if m < 0:
        return ''
    name = world.rikishi[m].shikona
    return name[len(kanmuri_of(name, name)):]


def free_kanmuri(world):
    """どの部屋の冠とも紛れない冠の候補 (「若」と「若乃」のように片方が他方を含むものも避ける)"""
    used = [h['kan'] for h in open_heya(world)]
    return [p for p in data.PREFIX if not any(p.startswith(k) or k.startswith(p) for k in used)]


def new_kanmuri(world, founder=''):
    """新しい部屋の冠。創設者の四股名の頭の字が空いていればそれ、ふさがっていれば空いている字"""
    free = free_kanmuri(world) or data.PREFIX
    own = kanmuri_of(founder, '')
    return own if own in free else world.rng.choice(free)


def rate_text(h):
    return 'ほぼ全員' if h['rate'] >= 0.8 else '半数ほど' if h['rate'] >= 0.4 else '一部'


def fill_rates(world):
    """冠を付ける割合を部屋ごとに決める前のセーブデータを補う"""
    for h in world.heya:
        h.setdefault('rate', KANMURI_RATES[h['id'] % len(KANMURI_RATES)])


def _new(world, name, kan, founded, parent, master_id, age):
    h = {'id': len(world.heya), 'name': name, 'kan': kan, 'rate': world.rng.choice(KANMURI_RATES),
         'founded': founded, 'closed': -1,
         'parent': parent, 'masters': [{'id': master_id, 'from': max(founded, 0)}], 'age': age, 'heir': -1}
    world.heya.append(h)
    return h


def create_initial(world):
    rng = world.rng
    names = rng.sample(data.HEYA_NAMES, HEYA_COUNT)
    for name in names:
        _new(world, name, new_kanmuri(world), -1, -1, -1, rng.uniform(40, 64))


def sekitori_count(world):
    n = {}
    for r in world.rikishi.values():
        if r.active and r.heya >= 0:
            n[r.heya] = n.get(r.heya, 0) + 1
    return n


def prestige(world, h):
    """名横綱・名大関が師匠の部屋には入門者が少し集まりやすい"""
    m = h['masters'][-1]['id']
    if m < 0:
        return 1.0
    best = world.rikishi[m].best_key[0]
    return 1.6 if best == 0 else 1.3 if best == 1 else 1.0


def pick_heya(world, counts=None):
    """新しい力士の所属先。関取の多い部屋ほど選ばれにくい(同部屋が多すぎると取組が組めなくなる)"""
    hs = open_heya(world)
    counts = sekitori_count(world) if counts is None else counts
    weights = [prestige(world, h) / (1 + counts.get(h['id'], 0)) ** 1.5 for h in hs]
    return world.rng.choices(hs, weights)[0]['id']


def assign_all(world):
    """部屋のないセーブデータ(旧版)の力士に部屋を割り振る"""
    counts = {}
    for r in sorted(world.rikishi.values(), key=lambda r: r.id):
        if r.heya < 0:
            r.heya = pick_heya(world, counts)
            if r.active:
                counts[r.heya] = counts.get(r.heya, 0) + 1


def heya_name(world, r):
    return world.heya[r.heya]['name'] if r.heya >= 0 else ''


def former(r):
    """「元大関〇〇」の形。最高位の東西と枚数は省く"""
    return '元' + r.best_label[1:].rstrip('0123456789') + r.shikona


def master_text(world, h):
    """今の師匠の表示。元力士なら「元〇〇(最高位)」"""
    m = h['masters'][-1]['id']
    if m < 0:
        return f'{h["name"]}親方'
    r = world.rikishi[m]
    return former(r)


def retired_age(world, r):
    return r.age + (world.basho_index - r.retired_at) / 6


def _is_master(world, rid):
    return any(is_open(h) and h['masters'][-1]['id'] == rid for h in world.heya)


def on_retire(world, r, news):
    """小結以上で引退した力士の身の振り方: 師匠が高齢なら後継者に、そうでなければ独立することがある"""
    best = r.best_key[0]
    if best > 3 or r.heya < 0:
        return
    rng = world.rng
    h = world.heya[r.heya]
    if h['age'] >= HEIR_AGE:
        cur = h['heir']
        if cur < 0 or world.rikishi[cur].best_key > r.best_key:
            h['heir'] = r.id
        return
    n = len(open_heya(world))
    p = FOUND_P[best] * (0.3 if n >= HEYA_MAX else 1.8 if n < HEYA_MIN else 1.0)
    if rng.random() >= p:
        return
    used = {x['name'] for x in world.heya if is_open(x)}
    closed = [x['name'] for x in world.heya if not is_open(x) and x['name'] not in used]
    fresh = [nm for nm in data.HEYA_NAMES if nm not in {x['name'] for x in world.heya}]
    if fresh:
        name, revive = rng.choice(fresh), False
    elif closed:
        name, revive = rng.choice(closed), True
    else:
        return
    nh = _new(world, name, new_kanmuri(world, r.shikona), world.basho_index, h['id'], r.id, r.age)
    news.append(f'部屋創設: {former(r)}が{h["name"]}部屋から独立し、'
                f'{nh["name"]}部屋を{"再興" if revive else "創設"}(冠は「{nh["kan"]}」)')


def update(world, news):
    """場所ごと: 師匠の加齢と定年による継承・閉鎖"""
    rng = world.rng
    counts = sekitori_count(world)
    n_open = len(open_heya(world))
    for h in open_heya(world):
        h['age'] += 1 / 6
        if h['age'] < MASTER_RETIRE:  # 後継者が決まっていても、継承は師匠の定年を待つ
            continue
        old = master_text(world, h)
        succ = h['heir'] if h['heir'] >= 0 and not _is_master(world, h['heir']) else -1
        if succ < 0:  # 引退した所属力士のうち、まだ若く最高位の高い者
            cands = [r for r in world.rikishi.values()
                     if r.heya == h['id'] and not r.active and r.best_key[0] <= 4
                     and 30 <= retired_age(world, r) <= 55 and not _is_master(world, r.id)]
            if cands:
                succ = min(cands, key=lambda r: (r.best_key, -r.yusho, r.id)).id
        h['heir'] = -1
        # 部屋が多すぎるときは、関取のいない部屋は後継者がいても畳むことがある
        if counts.get(h['id'], 0) == 0 and n_open > HEYA_MAX - 4 and rng.random() < 0.5:
            succ = -2
        if succ >= 0:
            s = world.rikishi[succ]
            h['masters'].append({'id': succ, 'from': world.basho_index})
            h['age'] = retired_age(world, s)
            news.append(f'部屋継承: {h["name"]}部屋は{old}の定年により、{former(s)}が継承')
        elif counts.get(h['id'], 0) == 0 and (succ == -2 or n_open > HEYA_MIN or rng.random() < 0.3):
            h['closed'] = world.basho_index
            n_open -= 1
            news.append(f'部屋閉鎖: {h["name"]}部屋が{old}の定年により閉鎖')
        else:  # 関取がいれば、部屋付きの親方が継ぐ
            h['masters'].append({'id': -1, 'from': world.basho_index})
            h['age'] = rng.uniform(40, 55)
