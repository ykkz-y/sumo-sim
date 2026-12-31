"""画面に出す表の列と行の組み立て。PC 版(gui.py)とブラウザ版(web/)で共有するので tkinter は使わない。

行は (iid, 値の並び, タグの並び)。列は (id, 見出し, 幅, 寄せ)。
"""
from . import engine
from .model import ABIL_JP, ABILS, SANSHO, auto_yomi

# スマホで表の左に寄せて並べる列と幅(ここにない列は、横にスクロールした先に元の順で並ぶ)
M_BANZUKE = {'rank': 72, 'name': 74, 'w': 26, 'l': 26, 'stars': 206, 'a': 26}
M_BOUTS = {'en': 74, 'ew': 46, 'em': 26, 'k': 92, 'wm': 26, 'ww': 46, 'wn': 74, 'er': 80, 'wr': 80}
M_RIK_BOUTS = {'d': 54, 'm': 26, 'k': 92, 'on': 74, 'or': 78, 'orec': 80}
M_YUSHO = {'b': 146, 'name': 74, 'rank': 78, 'rec': 80}
M_YOKOZUNA = {'n': 36, 'name': 74, 'promo': 200, 'yusho': 64}
M_ERA = {'from': 146, 'len': 50, 'n': 72, 'names': 220}
M_OZEKI = {'n': 36, 'name': 74, 'promo': 200, 'sum': 60}
M_CAREER = {'b': 146, 'rank': 78, 'rec': 80, 'note': 100, 'stars': 206}
M_H2H = {'name': 78, 'n': 46, 'w': 40, 'l': 40, 'rate': 52, 'rank': 110}
M_MEIKAN = {'name': 78, 'state': 100, 'best': 80, 'yusho': 44, 'age': 44}
# 「横綱の時代」の絞り込み {名前: 横綱の人数の条件} (None は顔ぶれが変わるごとに区切る)
ERAS = {
    'すべて': None,
    '横綱空位': lambda n: n == 0,
    '一人横綱': lambda n: n == 1,
    '4横綱以上': lambda n: n >= 4,
}
RANKINGS = {
    '優勝回数': lambda r: r.yusho,
    '幕内勝利数': lambda r: r.makuuchi_total()[1],
    '幕内在位場所数': lambda r: r.makuuchi_total()[0],
    '横綱在位場所数': lambda r: sum(1 for e in r.career if e['rank'] == '横綱'),
    '最多連勝': lambda r: r.best_streak,
    '金星': lambda r: r.kinboshi,
    '三賞': lambda r: sum(r.sansho.values()),
}


def jun_text(world, e):
    """優勝決定戦で敗れた(優勝者と同じ勝ち星)なら優勝同点、それ以外は優勝次点"""
    if not e['jun'] or e['div'] != '幕内':
        return ''
    h = next((h for h in reversed(world.history) if h['b'] == e['b']), None)
    return '優勝同点' if h and h['w'] == e['w'] else '優勝次点'


def entry_note(world, e):
    notes = (['優勝'] if e['yusho'] else [jun_text(world, e)] if jun_text(world, e) else []) + e['sansho']
    if e['kin']:
        notes.append(f'金星{e["kin"]}')
    return ' '.join(notes)


def stars_record(s):
    return f'{s.count("○") + s.count("□")}-{s.count("●") + s.count("■")}' + (f'-{s.count("や")}' if 'や' in s else '')


def record_text(w, l, a):
    return f'{w}勝{l}敗' + (f'{a}休' if a else '')


def pre_promotion(world, es, n, with_rank=False):
    """昇進前 n 場所の成績を「14-1 優勝」の形で1場所ずつ(古い順)。足りない分は空欄"""
    out = []
    for e in es[-n:] if n else []:
        t = f'{e["w"]}-{e["l"]}' + (f'-{e["a"]}' if e['a'] else '')
        note = '優勝' if e['yusho'] else jun_text(world, e)
        rank = e['label'][1:] + ' ' if with_rank else ''
        out.append(rank + t + (' ' + note if note else ''))
    return [''] * (n - len(out)) + out


# 力士の15日間の取組を表示する表の列
BOUT_COLS = [
    ('d', '日', 70, 'w'), ('m', '', 30, 'center'), ('k', '決まり手', 110, 'center'),
    ('or', '相手の番付', 100, 'w'), ('on', '相手', 100, 'w'), ('orec', '相手の成績', 90, 'center'),
    ('rec', '自分の成績', 80, 'center'),
]


def bout_rows(world, stars, log, basho=None):
    """15日間の取組の表の行。log は engine.bout_log の形。
    basho が None なら今場所(相手の番付・成績は現在のもの)、場所番号なら過去の場所。
    行の iid は相手の力士id(ダブルクリックで相手の詳細を開くため)。"""
    rows = []
    for d, (mark, bout) in enumerate(zip(stars, log), 1):
        if bout is None:
            iid, opp, kim = f'x{d}', ('', '休場' if mark == 'や' else '幕下力士', ''), ''
        else:
            o = world.rikishi[bout[0]]
            e = None if basho is None else next((e for e in reversed(o.career) if e['b'] == basho), None)
            if basho is None:
                opp = (o.label(), o.shikona, o.record())
            elif e:
                opp = (e['label'], o.shikona, record_text(e['w'], e['l'], e['a']))
            else:
                opp = ('', o.shikona, '')
            iid, kim = str(o.id), bout[1]
        rows.append((iid, (f'{d}日目', mark, kim, *opp, stars_record(stars[:d])),
                     ('kyujo',) if mark == 'や' else ()))
    return rows


# 力士ごとの対戦成績の表の列と、その相手との取組の表の列
H2H_COLS = [
    ('name', '相手', 110, 'w'), ('rank', '番付', 110, 'w'), ('best', '最高位', 100, 'w'),
    ('n', '対戦', 50, 'e'), ('w', '勝', 44, 'e'), ('l', '敗', 44, 'e'), ('rate', '勝率', 60, 'e'),
    ('fusen', '不戦', 90, 'center'), ('last', '直近の対戦', 180, 'w'),
]
H2H_BOUT_COLS = [
    ('b', '場所', 180, 'w'), ('d', '日', 70, 'w'), ('m', '', 30, 'center'), ('k', '決まり手', 110, 'center'),
    ('mine', '自分の番付', 100, 'w'), ('opp', '相手の番付', 100, 'w'),
]


BANZUKE_COLS = [
    ('rank', '番付', 110, 'w'), ('name', '四股名', 100, 'w'), ('w', '勝', 34, 'e'), ('l', '敗', 34, 'e'),
    ('a', '休', 34, 'e'), ('stars', '星取表', 270, 'w'), ('style', '型', 44, 'center'),
    ('age', '年齢', 44, 'e'), ('ovr', '実力', 44, 'e'), ('cond', '調子', 50, 'center'),
    ('inj', '怪我', 50, 'center'), ('from', '出身', 100, 'w'), ('yusho', '優勝', 44, 'e'),
]
BOUTS_COLS = [
    ('er', '東', 100, 'w'), ('en', '', 100, 'w'), ('ew', '成績', 70, 'center'), ('em', '', 30, 'center'),
    ('k', '決まり手', 110, 'center'), ('wm', '', 30, 'center'), ('ww', '成績', 70, 'center'),
    ('wn', '', 100, 'w'), ('wr', '西', 100, 'w'),
]
YUSHO_COLS = [
    ('b', '場所', 150, 'w'), ('name', '優勝', 100, 'w'), ('rank', '番付', 90, 'w'),
    ('rec', '成績', 80, 'center'), ('n', '回数', 44, 'e'), ('po', '決定戦', 200, 'w'),
    ('s1', '殊勲賞', 150, 'w'), ('s2', '敢闘賞', 150, 'w'), ('s3', '技能賞', 100, 'w'),
]
YOKOZUNA_COLS = [
    ('n', '代', 44, 'e'), ('name', '四股名', 100, 'w'), ('from', '出身', 90, 'w'),
    ('promo', '昇進場所', 200, 'w'), ('p2', '2場所前', 110, 'w'), ('p1', '直前場所', 110, 'w'), ('age', '昇進年齢', 64, 'e'),
    ('nb', '在位', 50, 'e'), ('rec', '横綱での成績', 130, 'center'), ('pct', '勝率', 60, 'e'), ('yy', '横綱で優勝', 74, 'e'),
    ('yusho', '通算優勝', 64, 'e'), ('end', '引退', 150, 'w'),
]
ERA_COLS = [
    ('from', '始まり', 150, 'w'), ('to', '終わり', 150, 'w'), ('len', '場所数', 60, 'e'),
    ('n', '人数', 80, 'center'), ('names', '横綱', 330, 'w'),
    ('start', '始まりのできごと', 230, 'w'), ('end', '終わりのできごと', 230, 'w'),
]
OZEKI_COLS = [
    ('n', '代', 44, 'e'), ('name', '四股名', 100, 'w'), ('from', '出身', 90, 'w'),
    ('promo', '昇進場所', 200, 'w'), ('p3', '3場所前', 150, 'w'), ('p2', '2場所前', 150, 'w'),
    ('p1', '直前場所', 150, 'w'), ('sum', '3場所計', 60, 'e'),
    ('age', '昇進年齢', 64, 'e'), ('nb', '大関在位', 64, 'e'), ('best', '最高位', 80, 'w'),
    ('end', '引退', 150, 'w'),
]
ANNUAL_COLS = [
    ('y', '年', 70, 'w'), ('name', '年間最多勝', 160, 'w'), ('rec', '成績', 110, 'center'),
    ('second', '次点', 260, 'w'),
]
RANKING_COLS = [
    ('n', '順位', 50, 'e'), ('name', '四股名', 110, 'w'), ('v', '記録', 70, 'e'),
    ('best', '最高位', 100, 'w'), ('state', '現在', 110, 'w'),
]
PAST_COLS = [
    ('rank', '番付', 110, 'w'), ('name', '四股名', 110, 'w'), ('rec', '成績', 90, 'center'),
    ('stars', '星取表', 270, 'w'), ('note', '備考', 220, 'w'),
]
MEIKAN_COLS = [
    ('name', '四股名', 110, 'w'), ('yomi', 'よみ', 150, 'w'), ('state', '現在', 110, 'w'),
    ('best', '最高位', 100, 'w'),
    ('age', '年齢', 44, 'e'), ('from', '出身', 100, 'w'), ('style', '型', 44, 'center'),
    ('nb', '幕内場所', 70, 'e'), ('w', '幕内勝', 60, 'e'), ('l', '幕内敗', 60, 'e'),
    ('yusho', '優勝', 44, 'e'), ('sansho', '三賞', 44, 'e'), ('kin', '金星', 44, 'e'),
]
ABIL_COLS = [
    ('k', '能力', 80, 'w'), ('cur', '現在', 50, 'e'), ('pot', '素質', 50, 'e'),
]
CAREER_COLS = [
    ('b', '場所', 180, 'w'), ('rank', '番付', 100, 'w'), ('rec', '成績', 90, 'center'),
    ('stars', '星取表', 270, 'w'), ('note', '備考', 150, 'w'),
]


def current_row(world, r, top, mobile=False):
    tags = ('kyujo',) if r.kyujo else ('lead',) if r.division == '幕内' and r.wins == top and world.day else ()
    return (str(r.id), (
        r.label() + ((' カド' if mobile else ' (カド番)') if r.kadoban else ''), r.shikona,
        r.wins, r.losses, r.absences or '',
        r.stars, r.style, int(r.age), round(engine.overall(r)), engine.cond_text(r), engine.injury_text(r),
        r.shusshin, r.yusho or '',
    ), tags)


# 力士の編集画面の基本情報の欄 (キー, 見出し)。型と能力の欄は別に持つ
EDIT_FIELDS = [
    ('shikona', '四股名'), ('yomi', 'よみ (空欄=自動)'), ('shusshin', '出身'), ('age', '年齢'),
    ('height', '身長 (cm)'), ('weight', '体重 (kg)'), ('peak_age', '全盛期の年齢'), ('injury', '怪我 (0=なし)'),
]
# 数値の欄 {キー: (型, 下限, 上限, エラーに出す名前)}
EDIT_NUMBERS = {
    'age': (float, 15, 45, '年齢'), 'height': (int, 150, 230, '身長'), 'weight': (int, 70, 300, '体重'),
    'peak_age': (float, 20, 40, '全盛期の年齢'), 'injury': (float, 0, 40, '怪我'),
}


def edit_values(r):
    """編集画面の欄の最初の値(文字列)。能力は '3xxx' が現在、'4xxx' が素質"""
    values = {'shikona': r.shikona, 'yomi': r.yomi_text(), 'shusshin': r.shusshin, 'age': round(r.age, 1),
              'height': r.height, 'weight': r.weight, 'peak_age': round(r.peak_age, 1),
              'injury': round(r.injury, 1), 'style': r.style}
    for k in ABILS:
        values[f'3{k}'], values[f'4{k}'] = round(r.cur[k]), round(r.pot[k])
    return {k: str(v) for k, v in values.items()}


def apply_edit(r, values):
    """編集画面の値を力士に反映する。入力が不正なら ValueError(力士は変えない)"""
    v = {k: s.strip() for k, s in values.items()}
    if not v['shikona']:
        raise ValueError('四股名を入力してください')

    def number(typ, text):
        try:
            return typ(float(text))
        except (ValueError, OverflowError):
            raise ValueError('数値の欄には数字を入力してください') from None
    parsed = {}
    for key, (typ, lo, hi, name) in EDIT_NUMBERS.items():
        parsed[key] = number(typ, v[key])
        if not lo <= parsed[key] <= hi:
            raise ValueError(f'{name}は {lo}〜{hi} の範囲で入力してください')
    abil = {}
    for key in v:
        if key[1:] in ABILS:
            abil[key] = number(float, v[key])
            if not 1 <= abil[key] <= 100:
                raise ValueError('能力は 1〜100 の範囲で入力してください')
    # よみは、欄を書き換えたときだけ手入力として残す。四股名だけを変えたら新しい名前から作り直す
    if v['yomi'] != r.yomi_text():
        r.yomi = '' if v['yomi'] == auto_yomi(v['shikona']) else v['yomi']
    elif v['shikona'] != r.shikona:
        r.yomi = ''
    r.shikona, r.shusshin, r.style = v['shikona'], v['shusshin'], v['style']
    # 小数部は場所ごとの加齢で変わるため、表示値から動かしたときだけ上書きする
    for key, value in parsed.items():
        if value != round(getattr(r, key), 1):
            setattr(r, key, value)
    for key, value in abil.items():
        target = r.cur if key[0] == '3' else r.pot
        if value != round(target[key[1:]]):
            target[key[1:]] = value


def promotion_question(world, kind, r, recommended):
    """大関・横綱の昇進の諮問の (題名, 本文)"""
    n = 2 if kind == '横綱' else 3
    es = r.career[-n:]
    lines = [f'  {world.basho_name(e["b"])}  {e["label"]}  {record_text(e["w"], e["l"], e["a"])}'
             + (' 優勝' if e['yusho'] else f' {jun_text(world, e)}' if e['jun'] else '') for e in es]
    guide = '2場所連続優勝またはそれに準ずる成績' if kind == '横綱' else '三役で直近3場所33勝(直近10勝以上)'
    msg = (f'{r.shikona}の{kind}昇進について諮問します。\n\n' + '\n'.join(lines)
           + f'\n\n直近{n}場所 計{sum(e["w"] for e in es)}勝\n目安: {guide}\n'
           + ('→ 目安を満たしています' if recommended else '→ 目安にわずかに届きません')
           + f'\n\n{kind}に昇進させますか?')
    return '横綱審議委員会' if kind == '横綱' else '大関昇進の諮問', msg


def state_text(world, r):
    if r.active:
        return r.label()
    return f'{r.retire_reason}({world.start_year + r.retired_at // 6}年)'


def day_bout_rows(world, day):
    """day 日目の全取組の行。iid は「r番号-東のid-西のid」"""
    def rec(r):
        return stars_record(r.stars[:day])
    rows = []
    bouts = world.days[day - 1]
    for div in ('十両', '幕内'):
        rows.append((None, ('', f'― {div} ―') + ('',) * 7, ('sep',)))
        for b in reversed([b for b in bouts if b['div'] == div]):
            e, x = world.rikishi[b['a']], world.rikishi[b['b']]
            e_won = b['w'] == e.id
            fusen = b['k'] == '不戦'
            rows.append((None, (
                e.label(), e.shikona, rec(e), ('□' if fusen else '○') if e_won else ('■' if fusen else '●'),
                b['k'], ('■' if fusen else '●') if e_won else ('□' if fusen else '○'), rec(x),
                x.shikona, x.label(),
            ), (), f'{e.id}-{x.id}'))
    return [(f'r{i}-{row[3]}' if len(row) > 3 else f'r{i}', row[1], row[2])
            for i, row in enumerate(rows)]


def yusho_rows(world):
    rows, count = [], {}
    for h in world.history:
        c = world.rikishi[h['yusho']]
        count[c.id] = count.get(c.id, 0) + 1
        names = [', '.join(world.rikishi[i].shikona for i in h['sansho'][s]) or '―' for s in SANSHO]
        rows.append((f'h{h["b"]}', (world.basho_name(h['b']), c.shikona, h['label'],
                                    f'{h["w"]}勝{h["l"]}敗', count[c.id], h['playoff'], *names), ()))
    return rows[::-1]


def ranking_rows(world, name):
    fn = RANKINGS[name]
    scored = sorted(((fn(r), r) for r in world.rikishi.values()), key=lambda x: (-x[0], x[1].id))
    rows = [(str(r.id), (i + 1, r.shikona, v, r.best_label, state_text(world, r)), ())
            for i, (v, r) in enumerate(scored[:50]) if v > 0]
    return rows


def past_rows(world, b):
    """場所番号 b の幕内の番付"""
    rows = []
    es = []
    for r in world.rikishi.values():
        if r.debut > b or (0 <= r.retired_at < b):
            continue
        for e in r.career:
            if e['b'] == b and e['div'] == '幕内':
                es.append((e['k'], r, e))
    for _, r, e in sorted(es, key=lambda x: x[0]):
        rows.append((str(r.id), (e['label'], r.shikona, record_text(e['w'], e['l'], e['a']),
                                 e['stars'], entry_note(world, e)), ('lead',) if e['yusho'] else ()))
    return rows


def yokozuna_rows(world):
    w = world
    items = []
    for r in w.rikishi.values():
        if r.best_key[0] != 0:
            continue
        es = [e for e in r.career if e['rank'] == '横綱']
        first = es[0]['b'] if es else w.basho_index
        items.append((first, r.id, r, es))
    rows = []
    for n, (first, _, r, es) in enumerate(sorted(items, key=lambda x: x[:2]), start=1):
        wins, losses, absences = (sum(e[k] for e in es) for k in ('w', 'l', 'a'))
        last = w.basho_index if r.active else r.retired_at
        start = r.career and r.career[0]['rank'] == '横綱'
        promo = w.basho_name(first) + ('(開始時)' if start else '')
        pre = pre_promotion(w, [] if start else [e for e in r.career if e['b'] < first], 2)
        end = '現役' if r.active else w.basho_name(r.retired_at)
        rows.append((str(r.id), (
            n, r.shikona, r.shusshin, promo, *pre, int(r.age - (last - first) / 6), len(es),
            record_text(wins, losses, absences) if es else '',
            f'{wins / (wins + losses):.3f}' if wins + losses else '',
            sum(e['yusho'] for e in es), r.yusho, end,
        ), ('lead',) if r.active else ()))
    return rows[::-1]


def era_view(world, name):
    """横綱の時代の (内訳の説明, 行)。name は ERAS の名前"""
    w = world
    by_basho = engine.yokozuna_by_basho(w)
    total = len(by_basho)
    counts = [len(rs) for rs in by_basho]

    def longest(name):
        eras = engine.yokozuna_eras(w, by_basho, ERAS[name])
        if not eras:
            return f'{name} なし'
        s, e = max(eras, key=lambda x: x[1] - x[0])[:2]
        return f'{name} {e - s + 1}場所({w.basho_name(s)}から)'
    text = (
        f'全{total}場所 平均{sum(counts) / total:.2f}人　'
        + '　'.join(f'{f"{n}人" if n else "空位"} {counts.count(n)}場所({counts.count(n) / total:.1%})'
                   for n in sorted(set(counts)))
        + '\n最長: ' + '　'.join(longest(k) for k, match in ERAS.items() if match))

    def change(b):
        new, gone = engine.yokozuna_change(by_basho, b)
        return ' '.join([f'{r.shikona}が{"番付から外れる" if r.active else "引退"}' for r in gone]
                        + [f'{r.shikona}が新横綱' for r in new])
    rows = []
    for s, e, rs, lo, hi in engine.yokozuna_eras(w, by_basho, ERAS[name]):
        names = '・'.join(r.shikona for r in rs)
        if len(rs) > hi:  # 期間の途中で入れ替わりがあり、同時にいた人数より多い
            names = f'延べ{len(rs)}人: {names}'
        rows.append((f'e{s}', (
            w.basho_name(s), '(継続中)' if e == total - 1 else w.basho_name(e), e - s + 1,
            '空位' if hi == 0 else f'{hi}人' if lo == hi else f'{lo}〜{hi}人', names or '―',
            change(s) if s else '(開始時)', change(e + 1),
        ), ('sep',) if hi == 0 else ('lead',) if hi >= 4 else ()))
    return text, rows[::-1]


def ozeki_rows(world):
    """歴代大関。再昇進は代を空けて載せる。陥落翌場所の10勝による特例復帰は昇進に数えない"""
    w = world
    items = []
    for r in w.rikishi.values():
        if r.best_key[0] > 1:
            continue
        es = list(r.career)
        # 番付発表後、まだ取っていない今場所に新大関・再大関なら今場所も昇進として扱う
        now = r.active and r.rank == '大関' and not (es and es[-1]['b'] == w.basho_index)
        ranks = [e['rank'] for e in es] + (['大関'] if now else [])
        for i, rank in enumerate(ranks):
            prev = ranks[i - 1] if i else None
            if rank != '大関' or prev in ('大関', '横綱'):
                continue
            if i >= 2 and prev == '関脇' and ranks[i - 2] == '大関':
                continue  # 特例復帰
            b = es[i]['b'] if i < len(es) else w.basho_index
            n = 0  # この昇進からの大関在位(特例復帰をはさんでも続けて数える)
            for j in range(i, len(ranks)):
                if ranks[j] == '大関':
                    n += 1
                elif not (ranks[j] == '関脇' and j + 1 < len(ranks) and ranks[j + 1] == '大関'):
                    break
            items.append((b, r.id, r, i == 0, es[max(0, i - 3):i], n,
                          any(x == '大関' for x in ranks[:i])))
    latest = {r.id: b for b, _, r, *_ in items}  # 力士ごとの最後の昇進(色を付けるのはこの行だけ)
    rows, num = [], 0
    for b, _, r, start, pre, n, again in sorted(items, key=lambda x: x[:2]):
        if not again:
            num += 1
        last = w.basho_index if r.active else r.retired_at
        rows.append((f'{r.id}:{b}', (
            '' if again else num, r.shikona, r.shusshin,
            w.basho_name(b) + ('(開始時)' if start else '(再昇進)' if again else ''),
            *pre_promotion(w, [] if start else pre, 3, with_rank=True),
            '' if start else f'{sum(e["w"] for e in pre)}勝',
            int(r.age - (last - b) / 6), n, r.best_label,
            '現役' if r.active else w.basho_name(r.retired_at),
        ), ('lead',) if r.active and r.rank == '大関' and b == latest[r.id] else ()))
    return rows[::-1]


def annual_rows(world):
    w = world
    rows = []
    for year, totals in sorted(engine.annual_wins(w).items(), reverse=True):
        leaders, best = engine.annual_leaders(w, totals)
        t = totals[leaders[0].id]
        others = sorted(((v[0], i) for i, v in totals.items() if v[0] < best), reverse=True)
        second = [f'{w.rikishi[i].shikona}({v}勝)' for v, i in others if v == others[0][0]] if others else []
        rows.append((f'{year}:{leaders[0].id}', (
            f'{year}年', '、'.join(r.shikona for r in leaders),
            record_text(*t) if len(leaders) == 1 else f'{best}勝', '、'.join(second),
        ), ()))
    return rows


def meikan_rows(world, text, retired):
    w = world
    rs = [r for r in w.rikishi.values() if (r.active or retired)
          and (text in r.shikona or text in r.yomi_text())]
    rs.sort(key=lambda r: (not r.active, r.key() if r.active else tuple(r.best_key), -r.yusho))
    rows = []
    for r in rs:
        n, wins, losses, _ = r.makuuchi_total()
        rows.append((str(r.id), (r.shikona, r.yomi_text(), state_text(world, r), r.best_label, int(r.age),
                                 r.shusshin, r.style,
                                 n or '', wins or '', losses or '', r.yusho or '',
                                 sum(r.sansho.values()) or '', r.kinboshi or ''),
                     () if r.active else ('kyujo',)))
    return rows


def detail_head(world, r):
    n, wins, losses, absences = r.makuuchi_total()
    sansho = ' '.join(f'{s}{c}' for s, c in r.sansho.items() if c) or 'なし'
    yomi = r.yomi_text()
    return (
        f'{r.shikona}{f"({yomi})" if yomi else ""}  {state_text(world, r)}  最高位 {r.best_label}\n'
        f'{r.shusshin}出身  {int(r.age)}歳  {r.height}cm {r.weight}kg  {r.style}相撲  '
        f'実力 {engine.overall(r):.0f}  全盛期 {r.peak_age:.0f}歳前後\n'
        f'幕内 {n}場所 {record_text(wins, losses, absences)}  優勝 {r.yusho}回  三賞 {sansho}  '
        f'金星 {r.kinboshi}  最多連勝 {r.best_streak}')


def abil_rows(r):
    return [(k, (ABIL_JP[k], round(r.cur[k]), round(r.pot[k])), ()) for k in ABILS]


def career_rows(world, r, mobile=False):
    """経歴の行(古い順)。場所中なら今場所(iid は now)も載せる"""
    w = world
    rows = [(str(i), (w.basho_name(e['b']), e['label'], record_text(e['w'], e['l'], e['a']), e['stars'],
                      entry_note(w, e)), ('lead',) if e['yusho'] else ()) for i, e in enumerate(r.career)]
    if r.active and w.day and not w.finished:  # 場所中なら今場所も載せる
        rows.append(('now', (w.basho_name() + ('' if mobile else '(場所中)'), r.label(), r.record(), r.stars,
                             '場所中' if mobile else ''), ()))
    return rows


def h2h_rows(world, h2h, col, desc):
    """対戦成績の表の行。col の列で並べ替える(desc なら降順)"""
    w = world
    items = []
    for oid, h in h2h.items():
        o, n = w.rikishi[oid], h['w'] + h['l']
        rate = h['w'] / n if n else -1
        last = h['bouts'][-1] if h['bouts'] else (-1, 0, '', '')
        fusen = ' '.join(f'{c}{t}' for c, t in ((h['fw'], '勝'), (h['fl'], '敗')) if c)
        banzuke = (not o.active, o.key() if o.active else tuple(o.best_key))  # 現役が先、引退は最高位順
        keys = {'name': o.shikona, 'rank': banzuke, 'best': tuple(o.best_key), 'n': n, 'w': h['w'],
                'l': h['l'], 'rate': (rate, n), 'fusen': h['fw'] + h['fl'], 'last': last[:2]}
        row = (str(oid), (o.shikona, state_text(world, o), o.best_label, n, h['w'], h['l'],
                          f'{rate:.0%}' if n else '', fusen,
                          f'{w.basho_name(last[0])} {last[2]}' if h['bouts'] else ''),
               () if o.active else ('kyujo',))
        items.append((keys, banzuke, row))
    items.sort(key=lambda x: x[1])
    items.sort(key=lambda x: x[0][col], reverse=desc)  # 同じ値なら番付順のまま
    return [row for _, _, row in items]


def h2h_summary(h2h):
    wins, losses = (sum(h[k] for h in h2h.values()) for k in 'wl')
    return f'対戦相手 {len(h2h)}人  {wins}勝{losses}敗(十両を含み、不戦は除く)'


def h2h_bouts(world, r, o, h):
    """相手 o との取組の (見出し, 行)。h は h2h[o.id]"""
    w = world
    labels = [{e['b']: e['label'] for e in x.career} for x in (r, o)]
    rows = [(str(i), (w.basho_name(b), f'{d}日目', mark, kim,
                      *(ls.get(b, x.label()) for ls, x in zip(labels, (r, o)))), ())
            for i, (b, d, mark, kim) in enumerate(h['bouts'])]
    missing = h['w'] + h['l'] - sum(b[2] in '○●' for b in h['bouts'])
    head = (f'{o.shikona} との取組  {h["w"]}勝{h["l"]}敗'
            + (f'(ほかに、取組の記録を始める前の対戦が{missing}番)' if missing else ''))
    return head, rows[::-1]


def career_bouts(world, r, key):
    """経歴の行 key の場所の (場所名, 15日間の行)。記録がなければ行は None"""
    w = world
    if key == 'now':
        name, rows = w.basho_name(), bout_rows(w, r.stars, engine.bout_log(w, r))
    else:
        e = r.career[int(key)]
        name = w.basho_name(e['b'])
        rows = bout_rows(w, e['stars'], e['bouts'], e['b']) if 'bouts' in e else None
    return name, rows
