"""app.py から呼ばれる題材側の窓口(題材ファイル)

PC 版(gui.py)もブラウザで開く版(web/)も、ここの GET と POST を使う。表の列と行は view.py が作る。
GET の引数は、手元のサーバーでは文字列になるので、数値は int() で読み、真偽は '1' で表す。

必要なもの:
  UNTIL                        進める単位の名前の並び
  options(body)                世界作成の指定を確かめて返す(だめなら UserError)
  create(path, seed, options)  Progress を返しながら世界を作り、最後に return で世界を返す手順
  load(path)                   セーブを開いて世界を返す。世界には path・con・flush() が要る
  label(w)                     いまの日付などの短い文字
  status(w)                    画面が最初に読むもの
  advance(w, until, years)     区切りごとに Progress を返し、尋ねるときは Ask を返す手順
  GET, POST                    題材の画面の読み出しと操作
"""
from . import db, engine, model, view
from .core import Ask, Progress, UserError
from .model import ABIL_JP, ABILS, STYLES

# 1日 / 場所の終わりまで / 1年 / 指定した年数
UNTIL = ('day', 'basho', 'year', 'years')
BASHO_PER_YEAR = 6
NEW_AGE = 22.0      # 追加する力士の年齢の初期値
load = model.load


def options(body):
    return {}


def create(path, seed, options):
    yield Progress(0, 1, '力士を作っています')
    w = engine.new_world(seed)
    w.path, w.con = path, db.create(path)
    return w


def label(w):
    if w.finished:
        return f'{w.basho_name()} 千秋楽まで終了'
    return f'{w.basho_name()} ' + (f'{w.day}日目終了' if w.day else '初日前')


def status(w):
    if w.finished:
        h = w.history[-1]
        headline = (f'{w.basho_name()} 終了 ― 優勝 {w.rikishi[h["yusho"]].shikona}({h["label"]}) '
                    f'{h["w"]}勝{h["l"]}敗')
        button = '番付発表へ'
    else:
        headline = label(w)
        button = '千秋楽へ' if w.day == 14 else f'{w.day + 1}日目へ'
    return dict(headline=headline, next=button, finished=w.finished, day=w.day, basho=w.basho_index)


# ---- 時間を進める ----

def _next_basho(w):
    """番付発表。昇進の候補が出るたびに尋ねる"""
    steps = engine.next_basho_steps(w, True)
    answer = None
    while True:
        try:
            kind, r, recommended = steps.send(answer)
        except StopIteration:
            return
        title, message = view.promotion_question(w, kind, r, recommended)
        choices = [(True, '昇進させる'), (False, '見送る')]
        # 最初の選択肢が選ばれた状態になるので、目安に合う方を先にする
        answer = yield Ask(title, choices if recommended else choices[::-1], message)


def advance(w, until, years):
    # 昇進を尋ねるのは、1場所ぶんまで進めるときだけ。まとめて進めるときは目安どおりに決める
    if until == 'day':
        if w.finished:
            yield from _next_basho(w)
        else:
            engine.advance_day(w)
        yield Progress(1, 1, label(w))
    elif until == 'basho':
        if w.finished:
            yield from _next_basho(w)
            yield Progress(0, 15, label(w))
        while not w.finished:
            engine.advance_day(w)
            yield Progress(w.day, 15, label(w))
    else:
        total = BASHO_PER_YEAR * (years if until == 'years' else 1)
        for done in range(1, total + 1):
            engine.finish_current_basho(w)
            yield Progress(done, total, label(w))


# ---- 画面の読み出し ----

def _rows(rows, open_id=None):
    """表の行を画面用の形にする。open_id(iid) は、行を選んだときに詳細を開く力士の id(なければ None)"""
    def default(iid):
        return int(iid) if iid and iid.isdigit() else None
    open_id = open_id or default
    return [{'id': iid, 'cells': values, 'cls': ' '.join(tags), 'open': open_id(iid)} for iid, values, tags in rows]


def columns(w, q):
    """画面を組み立てるのに必要な、変わらない情報"""
    names = ['banzuke', 'bouts', 'bout', 'yusho', 'yokozuna', 'era', 'ozeki', 'annual', 'ranking', 'past', 'meikan',
             'abil', 'career', 'h2h', 'h2h_bout']
    mobile = {'banzuke': view.M_BANZUKE, 'bouts': view.M_BOUTS, 'bout': view.M_RIK_BOUTS, 'yusho': view.M_YUSHO,
              'yokozuna': view.M_YOKOZUNA, 'era': view.M_ERA, 'ozeki': view.M_OZEKI, 'career': view.M_CAREER,
              'h2h': view.M_H2H, 'meikan': view.M_MEIKAN}
    return dict(columns={n: getattr(view, f'{n.upper()}_COLS') for n in names}, mobile=mobile,
                eras=list(view.ERAS), rankings=list(view.RANKINGS), editFields=view.EDIT_FIELDS,
                styles=STYLES, abils=[[k, ABIL_JP[k]] for k in ABILS])


def banzuke(w, q):
    division = '十両' if q.get('div') == '十両' else '幕内'
    rs = w.active(division)
    top = max(r.wins for r in rs) if division == '幕内' else -1
    return dict(rows=_rows([view.current_row(w, r, top, q.get('mobile') == '1') for r in rs]))


def bouts(w, q):
    """取組結果。mode が rikishi なら選んだ力士の15日間、ほかは day 日目の全取組"""
    rs = w.active('幕内') + w.active('十両')
    rid = int(q.get('rikishi') or 0)
    if rid not in [r.id for r in rs]:
        rid = rs[0].id
    day = int(q.get('day') or 0)
    if not 0 < day <= w.day:
        day = w.day
    out = dict(rikishi=rid, choices=[[r.id, f'{r.label()} {r.shikona}'] for r in rs], days=w.day, day=day)
    if q.get('mode') == 'rikishi':
        r = w.rikishi[rid]
        out['rows'] = _rows(view.bout_rows(w, r.stars, engine.bout_log(w, r)))
    else:
        out['rows'] = _rows(view.day_bout_rows(w, day) if day else [], lambda iid: None)
    return out


def news(w, q):
    return dict(news=w.news)


def records(w, q):
    sub = q.get('sub')
    if sub == 'yusho':
        return dict(rows=_rows(view.yusho_rows(w), lambda iid: w.history[int(iid[1:])]['yusho']))
    if sub == 'yokozuna':
        return dict(rows=_rows(view.yokozuna_rows(w)))
    if sub == 'era':
        name = q.get('era') if q.get('era') in view.ERAS else 'すべて'
        text, rows = view.era_view(w, name)
        # done は終わった場所の数。今の場所から始まる期間は、番付がまだ「過去の番付」に無い
        return dict(era=name, text=text, rows=_rows(rows, lambda iid: None), done=len(w.history))
    if sub == 'ozeki':
        return dict(rows=_rows(view.ozeki_rows(w), lambda iid: int(iid.split(':')[0])))
    if sub == 'annual':
        return dict(rows=_rows(view.annual_rows(w), lambda iid: int(iid.split(':')[1])))
    if sub == 'ranking':
        name = q.get('ranking') if q.get('ranking') in view.RANKINGS else '優勝回数'
        return dict(ranking=name, rows=_rows(view.ranking_rows(w, name)))
    if sub != 'past':
        raise UserError('見つかりません')
    choices = [[h['b'], w.basho_name(h['b'])] for h in w.history][::-1]
    b = int(q.get('past') or -1)
    if b not in [c[0] for c in choices]:
        b = choices[0][0] if choices else None
    return dict(past=b, choices=choices, rows=[] if b is None else _rows(view.past_rows(w, b)))


def meikan(w, q):
    return dict(rows=_rows(view.meikan_rows(w, q.get('filter', '').strip(), q.get('retired') == '1')))


def rikishi(w, q):
    """力士の詳細"""
    r = w.rikishi[int(q['id'])]
    mobile = q.get('mobile') == '1'
    return dict(name=r.shikona, head=view.detail_head(w, r), abil=_rows(view.abil_rows(r), lambda iid: None),
                career=_rows(view.career_rows(w, r, mobile)[::-1], lambda iid: None),
                h2hHead=view.h2h_summary(engine.head_to_heads(w, r)))


def career_bouts(w, q):
    name, rows = view.career_bouts(w, w.rikishi[int(q['id'])], q['key'])
    if rows is None:
        return dict(head=f'{name} の取組: 記録がありません(取組の記録を始める前の場所です)', rows=[])
    return dict(head=f'{name} の取組', rows=_rows(rows))


def h2h(w, q):
    table = engine.head_to_heads(w, w.rikishi[int(q['id'])])
    return dict(rows=_rows(view.h2h_rows(w, table, q.get('col') or 'n', q.get('desc', '1') == '1')))


def h2h_bouts(w, q):
    r, o = w.rikishi[int(q['id'])], w.rikishi[int(q['oid'])]
    head, rows = view.h2h_bouts(w, r, o, engine.head_to_heads(w, r)[o.id])
    return dict(head=head, rows=_rows(rows, lambda iid: None))


# ---- 力士の編集と追加 ----

def _check_can_add(w):
    if w.day != 0 or w.finished:
        raise UserError('力士の追加は場所前(番付発表後、初日の前)にだけ行えます。')


def _draft(w):
    """追加する力士の入力欄の初期値を作る。世界は変えない。
    乱数と番号を戻すので、追加するときに同じ力士がもう一度作られる"""
    state, next_id, used = w.rng.getstate(), w.next_id, set(w.used_names)
    try:
        return engine.gen_rikishi(w, NEW_AGE)
    finally:
        w.rng.setstate(state)
        w.next_id, w.used_names = next_id, used


def _apply(r, values):
    """入力を力士に反映する。不正なら UserError"""
    if values.get('style') not in STYLES:
        raise UserError('型を選んでください')
    try:
        view.apply_edit(r, values)
    except ValueError as e:
        raise UserError(str(e)) from None


def edit_form(w, q):
    r = w.rikishi[int(q['id'])]
    return dict(title=f'{r.shikona} を編集', values=view.edit_values(r))


def add_form(w, q):
    _check_can_add(w)
    last = w.active('十両')[-1]
    return dict(title=f'力士を追加({last.label()} {last.shikona} と入れ替わります)',
                values=view.edit_values(_draft(w)))


def edit(w, b):
    r = w.rikishi[int(b['id'])]
    _apply(r, b['values'])
    w.touch(r.id)


def add(w, b):
    _check_can_add(w)
    r = engine.gen_rikishi(w, NEW_AGE)
    _apply(r, b['values'])
    engine.add_rikishi(w, r)


GET = {'columns': columns, 'banzuke': banzuke, 'bouts': bouts, 'news': news, 'records': records, 'meikan': meikan,
       'rikishi': rikishi, 'career_bouts': career_bouts, 'h2h': h2h, 'h2h_bouts': h2h_bouts,
       'edit_form': edit_form, 'add_form': add_form}
POST = {'edit': edit, 'add': add}
