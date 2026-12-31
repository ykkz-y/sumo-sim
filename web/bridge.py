"""ブラウザ版の画面(app.js)とシミュレーション本体をつなぐ。

表の列と行は PC 版と同じもの(sumo/view.py)を使う。戻り値はすべて JSON 文字列。
"""
import json

from sumo import engine, view
from sumo.model import ABIL_JP, ABILS, STYLES, World

world = None
_pending = None  # 諮問で中断している番付編成 (ジェネレーター, 終わった後に続ける操作)
_new = None  # 追加の入力中の力士


def _json(value):
    return json.dumps(value, ensure_ascii=False)


def _rows(rows, open_id=None):
    """表の行を画面用の形にする。open_id(iid) は、行を選んだときに詳細を開く力士の id(なければ None)"""
    def default(iid):
        return int(iid) if iid and iid.isdigit() else None
    open_id = open_id or default
    return [{'id': iid, 'cells': values, 'cls': ' '.join(tags), 'open': open_id(iid)} for iid, values, tags in rows]


def meta():
    """画面を組み立てるのに必要な、変わらない情報"""
    names = ['banzuke', 'bouts', 'bout', 'yusho', 'yokozuna', 'era', 'ozeki', 'annual', 'ranking', 'past', 'meikan',
             'abil', 'career', 'h2h', 'h2h_bout']
    mobile = {'banzuke': view.M_BANZUKE, 'bouts': view.M_BOUTS, 'bout': view.M_RIK_BOUTS, 'yusho': view.M_YUSHO,
              'yokozuna': view.M_YOKOZUNA, 'era': view.M_ERA, 'ozeki': view.M_OZEKI, 'career': view.M_CAREER,
              'h2h': view.M_H2H, 'meikan': view.M_MEIKAN}
    return _json({'columns': {n: getattr(view, f'{n.upper()}_COLS') for n in names}, 'mobile': mobile,
                  'eras': list(view.ERAS), 'rankings': list(view.RANKINGS), 'editFields': view.EDIT_FIELDS,
                  'styles': STYLES, 'abils': [[k, ABIL_JP[k]] for k in ABILS]})


def new_world():
    global world
    world = engine.new_world()


def save(path):
    world.save(path)


def load(path):
    """セーブデータを読み込む。失敗したときは、今の世界のまま例外になる"""
    global world
    world = World.load(path)


def save_info():
    """自動保存の要否と、見出しに使う情報"""
    return _json({'finished': world.finished, 'basho': world.basho_index, 'name': world.basho_name()})


def step_day():
    engine.advance_day(world)


def finish_basho():
    engine.finish_current_basho(world)


def start(action):
    """action ('step_day' か 'finish_basho') を、昇進を諮問しながら行う。
    諮問があれば中断して質問を返し、answer で答えると続ける。終わったら None"""
    global _pending
    if not world.finished:  # 番付発表を伴わないので、諮問はない
        globals()[action]()
        return None
    _pending = engine.next_basho_steps(world, True), action
    return answer(None)


def answer(ok):
    global _pending
    steps, action = _pending
    try:
        kind, r, recommended = steps.send(ok)
    except StopIteration:
        _pending = None
        if action == 'finish_basho':  # 番付発表の後、新しい場所を千秋楽まで
            engine.finish_current_basho(world)
        return None
    title, message = view.promotion_question(world, kind, r, recommended)
    return _json({'title': title, 'message': message, 'recommended': recommended})


def _form(r, title):
    return _json({'title': title, 'values': view.edit_values(r)})


def _apply(r, values_json):
    """入力を力士に反映する。不正なら {'error': ...}"""
    try:
        view.apply_edit(r, json.loads(values_json))
    except ValueError as e:
        return _json({'error': str(e)})


def edit_form(rid):
    r = world.rikishi[rid]
    return _form(r, f'{r.shikona} を編集')


def edit_apply(rid, values_json):
    return _apply(world.rikishi[rid], values_json)


def add_form():
    """追加する力士を作り、入力欄の内容を返す。場所前でなければ {'error': ...}"""
    global _new
    if world.day != 0 or world.finished:
        return _json({'error': '力士の追加は場所前(番付発表後、初日の前)にだけ行えます。'})
    _new = engine.gen_rikishi(world, 22.0)
    last = world.active('十両')[-1]
    return _form(_new, f'力士を追加({last.label()} {last.shikona} と入れ替わります)')


def add_apply(values_json):
    global _new
    error = _apply(_new, values_json)
    if not error:
        engine.add_rikishi(world, _new)
        _new = None
    return error


def add_cancel():
    """追加をやめる。仮に取った四股名は空ける"""
    global _new
    world.used_names.discard(_new.shikona)
    _new = None


def _status():
    w = world
    if w.finished:
        h = w.history[-1]
        return (f'{w.basho_name()} 終了 ― 優勝 {w.rikishi[h["yusho"]].shikona}({h["label"]}) {h["w"]}勝{h["l"]}敗',
                '番付発表へ')
    status = f'{w.basho_name()} ' + (f'{w.day}日目終了' if w.day else '初日前')
    return status, '千秋楽へ' if w.day == 14 else f'{w.day + 1}日目へ'


def _banzuke(division):
    rs = world.active(division)
    top = max(r.wins for r in rs) if division == '幕内' else -1
    return _rows([view.current_row(world, r, top) for r in rs])


def _bouts(ui):
    """取組結果タブ。ui['boutMode'] が day なら ui['day'] 日目、rikishi なら ui['rikishi'] の15日間"""
    w = world
    rs = w.active('幕内') + w.active('十両')
    rid = ui.get('rikishi')
    if rid not in [r.id for r in rs]:
        rid = rs[0].id
    out = {'rikishi': rid, 'choices': [[r.id, f'{r.label()} {r.shikona}'] for r in rs], 'days': w.day,
           'day': min(ui.get('day') or w.day, w.day)}
    if ui['boutMode'] == 'rikishi':
        r = w.rikishi[rid]
        out['rows'] = _rows(view.bout_rows(w, r.stars, engine.bout_log(w, r)))
    else:
        rows = view.day_bout_rows(w, out['day']) if out['day'] else []
        out['rows'] = _rows(rows, lambda iid: None)
    return out


def _records(ui):
    w = world
    sub = ui['sub']
    if sub == 'yusho':
        return {'rows': _rows(view.yusho_rows(w), lambda iid: w.history[int(iid[1:])]['yusho'])}
    if sub == 'yokozuna':
        return {'rows': _rows(view.yokozuna_rows(w))}
    if sub == 'era':
        text, rows = view.era_view(w, ui['era'])
        # done は終わった場所の数。今の場所から始まる期間は、番付がまだ「過去の番付」に無い
        return {'text': text, 'rows': _rows(rows), 'done': len(w.history)}
    if sub == 'ozeki':
        return {'rows': _rows(view.ozeki_rows(w), lambda iid: int(iid.split(':')[0]))}
    if sub == 'annual':
        return {'rows': _rows(view.annual_rows(w), lambda iid: int(iid.split(':')[1]))}
    if sub == 'ranking':
        return {'rows': _rows(view.ranking_rows(w, ui['ranking']))}
    # 過去の番付
    choices = [[h['b'], w.basho_name(h['b'])] for h in w.history][::-1]
    b = ui.get('past')
    if b not in [c[0] for c in choices]:
        b = choices[0][0] if choices else None
    return {'past': b, 'choices': choices, 'rows': [] if b is None else _rows(view.past_rows(w, b))}


def screen(ui_json):
    """今の画面に出す内容"""
    ui = json.loads(ui_json)
    status, next_label = _status()
    out = {'status': status, 'next': next_label}
    tab = ui['tab']
    if tab in ('makuuchi', 'juryo'):
        out['rows'] = _banzuke('幕内' if tab == 'makuuchi' else '十両')
    elif tab == 'bouts':
        out.update(_bouts(ui))
    elif tab == 'news':
        out['news'] = world.news
    elif tab == 'records':
        out.update(_records(ui))
    else:
        out['rows'] = _rows(view.meikan_rows(world, ui['filter'].strip(), ui['retired']))
    return _json(out)


def detail(rid):
    """力士の詳細"""
    r = world.rikishi[rid]
    h2h = engine.head_to_heads(world, r)
    return _json({'name': r.shikona, 'head': view.detail_head(world, r), 'abil': _rows(view.abil_rows(r)),
                  'career': _rows(view.career_rows(world, r)[::-1], lambda iid: None),
                  'h2hHead': view.h2h_summary(h2h)})


def career_bouts(rid, key):
    name, rows = view.career_bouts(world, world.rikishi[rid], key)
    if rows is None:
        return _json({'head': f'{name} の取組: 記録がありません(取組の記録を始める前の場所です)', 'rows': []})
    return _json({'head': f'{name} の取組(行を選ぶと相手の詳細)', 'rows': _rows(rows)})


def h2h(rid, col, desc):
    table = engine.head_to_heads(world, world.rikishi[rid])
    return _json(_rows(view.h2h_rows(world, table, col, desc)))


def h2h_bouts(rid, oid):
    r = world.rikishi[rid]
    head, rows = view.h2h_bouts(world, r, world.rikishi[oid], engine.head_to_heads(world, r)[oid])
    return _json({'head': head, 'rows': _rows(rows, lambda iid: None)})
