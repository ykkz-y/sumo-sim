"""tkinter による画面"""
import os
import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime
from tkinter import filedialog, ttk

from . import engine, heya
from .mobile import (ANDROID, MOBILE, OPEN, ChoicePage, Combo, PickPage, TouchScroll, Window, ask_ok, ask_yes_no,
                     go_back, mobile_scale, setup_style, show_message, touch_tree, wrap_label)
from .model import ABIL_JP, ABILS, SANSHO, STYLES, World

FONT = ('Yu Gothic UI', 10)
# 日本語のフォントの候補(上から順に、見つかったものを使う)。
# 中国語用の字形で表示されるのを避けるため、日本語用であることが明らかな名前を並べる
FONT_CANDIDATES = ['Yu Gothic UI', 'Meiryo UI', 'Meiryo', 'Noto Sans CJK JP', 'Noto Sans JP',
                   'Source Han Sans JP', 'Source Han Sans', 'Droid Sans Japanese', 'IPAexGothic', 'IPAGothic',
                   'TakaoGothic', 'VL Gothic', 'Hiragino Sans', 'MS Gothic']
# 場所が終わるたびに自動保存するファイル
AUTOSAVE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'save', 'autosave.json')
# スマホで表の左に寄せて並べる列と幅(ここにない列は、横にスクロールした先に元の順で並ぶ)
M_BANZUKE = {'rank': 72, 'name': 74, 'w': 26, 'l': 26, 'stars': 206, 'a': 26}
M_BOUTS = {'en': 74, 'ew': 46, 'em': 26, 'k': 92, 'wm': 26, 'ww': 46, 'wn': 74, 'er': 80, 'wr': 80}
M_RIK_BOUTS = {'d': 54, 'm': 26, 'k': 92, 'on': 74, 'or': 78, 'orec': 80}
M_YUSHO = {'b': 146, 'name': 74, 'rank': 78, 'rec': 80}
M_YOKOZUNA = {'n': 36, 'name': 74, 'promo': 200, 'yusho': 64}
M_OZEKI = {'n': 36, 'name': 74, 'promo': 200, 'sum': 60}
M_CAREER = {'b': 146, 'rank': 78, 'rec': 80, 'note': 100, 'stars': 206}
M_H2H = {'name': 78, 'n': 46, 'w': 40, 'l': 40, 'rate': 52, 'rank': 110}
M_MEIKAN = {'name': 78, 'state': 100, 'best': 80, 'yusho': 44, 'heya': 74, 'age': 44}
M_HEYA = {'name': 74, 'yusho': 44, 'mk': 44, 'jr': 44, 'master': 150}
RANKINGS = {
    '優勝回数': lambda r: r.yusho,
    '幕内勝利数': lambda r: r.makuuchi_total()[1],
    '幕内在位場所数': lambda r: r.makuuchi_total()[0],
    '横綱在位場所数': lambda r: sum(1 for e in r.career if e['rank'] == '横綱'),
    '最多連勝': lambda r: r.best_streak,
    '金星': lambda r: r.kinboshi,
    '三賞': lambda r: sum(r.sansho.values()),
}


def cond_text(r):
    return '好調' if r.condition >= 2 else '不調' if r.condition <= -2 else '普通'


def injury_text(r):
    if r.kyujo:
        return '休場'
    if r.injury <= 0.5:
        return ''
    return '軽傷' if r.injury < 5 else '負傷' if r.injury < engine.KYUJO_MID else '重傷'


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


def choose_font(root):
    """使える日本語フォントを探して FONT に設定する"""
    global FONT
    families = set(tkfont.families(root))
    for name in FONT_CANDIDATES:
        if name in families:
            FONT = (name, FONT[1])
            return


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        if MOBILE:  # 画面の幅に合わせた倍率にする
            self.tk.call('tk', 'scaling', mobile_scale(self) * 96 / 72)
        self.scale = self.winfo_fpixels('1i') / 96
        choose_font(self)
        if ANDROID:
            self.geometry(f'{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0')
        else:
            width, height = (420, 880) if MOBILE else (1240, 800)
            self.geometry(f'{int(width * self.scale)}x{int(height * self.scale)}')
        style = ttk.Style(self)
        style.configure('Treeview', font=FONT, rowheight=int(24 * self.scale))
        style.configure('Treeview.Heading', font=FONT)
        self.option_add('*Font', FONT)
        if MOBILE:
            setup_style(self, FONT, self.scale)
            self.bind_all('<Escape>', lambda e: go_back(self))
            try:
                self.bind_all('<XF86Back>', lambda e: go_back(self))
            except tk.TclError:  # このキーの名前を知らない環境
                pass
        self.world = engine.new_world()
        self.path = None
        self.dirty = False
        self.busy = False
        self.autosaved = None  # 最後に自動保存した場所の番号
        self._build()
        self.protocol('WM_DELETE_WINDOW', self.on_close)
        self.resume_autosave()
        self.refresh()

    # ------------------------------------------------------------ 画面構築

    def tree(self, parent, cols, on_open=None, mobile=None, select_first=False):
        """表を作る。スマホでは mobile({列: 幅})の列を先頭に並べ、タップで on_open を呼ぶ
        (select_first なら、選んである行をもう一度タップしたとき)"""
        if MOBILE and mobile:
            cols = [(c[0], c[1], mobile.get(c[0], c[2]), c[3]) for c in cols]
        frame = ttk.Frame(parent)
        tree = ttk.Treeview(frame, columns=[c[0] for c in cols], show='headings', selectmode='browse')
        for cid, title, width, anchor in cols:
            tree.heading(cid, text=title)
            tree.column(cid, width=int(width * self.scale), anchor=anchor, stretch=False)
        sb = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        if MOBILE:  # スマホは画面が狭いので横スクロールも付ける
            xsb = ttk.Scrollbar(frame, orient='horizontal', command=tree.xview)
            tree.configure(xscrollcommand=xsb.set)
            xsb.pack(side='bottom', fill='x')
        tree.pack(side='left', fill='both', expand=True)
        tree.tag_configure('lead', background='#fff3c4')
        tree.tag_configure('kyujo', foreground='#999999')
        tree.tag_configure('sep', background='#dddddd')
        if MOBILE:
            if mobile:
                tree.configure(displaycolumns=[*mobile, *(c[0] for c in cols if c[0] not in mobile)])
            touch_tree(tree, self.scale, on_open, select_first)
        elif on_open:
            tree.bind('<Double-1>', lambda e: on_open(tree))
        return frame, tree

    @staticmethod
    def fill(tree, rows):
        tree.delete(*tree.get_children())
        for iid, values, tags in rows:
            tree.insert('', 'end', iid=iid, values=values, tags=tags)

    def _build(self):
        self.status = tk.StringVar()
        self.buttons = []
        if MOBILE:
            self._build_bar_mobile()
        else:
            self._build_bar()

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill='both', expand=True, padx=0 if MOBILE else 6, pady=(0, 0 if MOBILE else 6))
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.refresh())

        banzuke_cols = [
            ('rank', '番付', 110, 'w'), ('name', '四股名', 100, 'w'), ('heya', '部屋', 80, 'w'),
            ('w', '勝', 34, 'e'), ('l', '敗', 34, 'e'),
            ('a', '休', 34, 'e'), ('stars', '星取表', 270, 'w'), ('style', '型', 44, 'center'),
            ('age', '年齢', 44, 'e'), ('ovr', '実力', 44, 'e'), ('cond', '調子', 50, 'center'),
            ('inj', '怪我', 50, 'center'), ('from', '出身', 90, 'w'), ('yusho', '優勝', 44, 'e'),
        ]
        f, self.t_makuuchi = self.tree(self.nb, banzuke_cols, self.open_selected, M_BANZUKE)
        self.nb.add(f, text='幕内' if MOBILE else '幕内 番付・星取表')

        f = ttk.Frame(self.nb)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        self.bout_mode = tk.StringVar(value='day')
        ttk.Radiobutton(top, text='日別', value='day', variable=self.bout_mode,
                        command=self.refresh).pack(side='left')
        self.day_var = tk.StringVar()
        self.day_box = Combo(top, textvariable=self.day_var, state='readonly', width=6)
        self.day_box.pack(side='left', padx=(2, 0))
        self.day_box.bind('<<ComboboxSelected>>', lambda e: (self.bout_mode.set('day'), self.refresh()))
        if not MOBILE:
            ttk.Label(top, text=' の取組(下ほど後半、最後が結びの一番)').pack(side='left')
        ttk.Radiobutton(top, text='力士別', value='rikishi', variable=self.bout_mode,
                        command=self.refresh).pack(side='left', padx=(8 if MOBILE else 24, 0))
        self.rik_var = tk.StringVar()
        self.rik_box = Combo(top, textvariable=self.rik_var, state='readonly', width=20, height=30)
        self.rik_box.pack(side='left', padx=(2, 0))
        self.rik_box.bind('<<ComboboxSelected>>', self.select_rikishi_bouts)
        if not MOBILE:
            ttk.Label(top, text=' の15日間').pack(side='left')
        self.bouts_day_frame, self.t_bouts = self.tree(f, [
            ('er', '東', 100, 'w'), ('en', '', 100, 'w'), ('ew', '成績', 70, 'center'), ('em', '', 30, 'center'),
            ('k', '決まり手', 110, 'center'), ('wm', '', 30, 'center'), ('ww', '成績', 70, 'center'),
            ('wn', '', 100, 'w'), ('wr', '西', 100, 'w'),
        ], self.bout_to_rikishi, M_BOUTS)
        self.bouts_rik_frame, self.t_rik_bouts = self.tree(f, BOUT_COLS, self.open_selected, M_RIK_BOUTS)
        self.nb.add(f, text='取組' if MOBILE else '取組結果')

        f, self.t_juryo = self.tree(self.nb, banzuke_cols, self.open_selected, M_BANZUKE)
        self.nb.add(f, text='十両')

        f = ttk.Frame(self.nb)
        self.news = tk.Text(f, font=(FONT[0], 11), wrap='word', state='disabled', padx=10, pady=8)
        self.news.pack(fill='both', expand=True)
        if MOBILE:
            TouchScroll(self.news, self.scale)
        self.nb.add(f, text='ニュース')

        rec = ttk.Notebook(self.nb)
        rec.bind('<<NotebookTabChanged>>', lambda e: self.refresh())
        self.nb.add(rec, text='記録')
        self.rec_nb = rec
        f, self.t_yusho = self.tree(rec, [
            ('b', '場所', 150, 'w'), ('name', '優勝', 100, 'w'), ('heya', '部屋', 80, 'w'),
            ('rank', '番付', 90, 'w'),
            ('rec', '成績', 80, 'center'), ('n', '回数', 44, 'e'), ('po', '決定戦', 200, 'w'),
            ('s1', '殊勲賞', 150, 'w'), ('s2', '敢闘賞', 150, 'w'), ('s3', '技能賞', 100, 'w'),
        ], self.open_champion, M_YUSHO)
        rec.add(f, text='優勝' if MOBILE else '歴代優勝')
        f, self.t_yokozuna = self.tree(rec, [
            ('n', '代', 44, 'e'), ('name', '四股名', 100, 'w'), ('heya', '部屋', 80, 'w'),
            ('from', '出身', 90, 'w'), ('promo', '昇進場所', 200, 'w'), ('p2', '2場所前', 110, 'w'),
            ('p1', '直前場所', 110, 'w'), ('age', '昇進年齢', 64, 'e'),
            ('nb', '在位', 50, 'e'), ('rec', '横綱での成績', 130, 'center'), ('pct', '勝率', 60, 'e'), ('yy', '横綱で優勝', 74, 'e'),
            ('yusho', '通算優勝', 64, 'e'), ('end', '引退', 150, 'w'),
        ], self.open_selected, M_YOKOZUNA)
        rec.add(f, text='横綱' if MOBILE else '歴代横綱')
        f, self.t_ozeki = self.tree(rec, [
            ('n', '代', 44, 'e'), ('name', '四股名', 100, 'w'), ('heya', '部屋', 80, 'w'),
            ('from', '出身', 90, 'w'), ('promo', '昇進場所', 200, 'w'), ('p3', '3場所前', 150, 'w'), ('p2', '2場所前', 150, 'w'),
            ('p1', '直前場所', 150, 'w'), ('sum', '3場所計', 60, 'e'),
            ('age', '昇進年齢', 64, 'e'), ('nb', '大関在位', 64, 'e'), ('best', '最高位', 80, 'w'),
            ('end', '引退', 150, 'w'),
        ], self.open_ozeki, M_OZEKI)
        rec.add(f, text='大関' if MOBILE else '歴代大関')
        f, self.t_annual = self.tree(rec, [
            ('y', '年', 70, 'w'), ('name', '年間最多勝', 160, 'w'), ('rec', '成績', 110, 'center'),
            ('second', '次点', 260, 'w'),
        ], self.open_annual)
        rec.add(f, text='年間' if MOBILE else '年間最多勝')
        f = ttk.Frame(rec)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        self.rank_var = tk.StringVar(value='優勝回数')
        box = Combo(top, textvariable=self.rank_var, values=list(RANKINGS), state='readonly', width=16)
        box.pack(side='left')
        box.bind('<<ComboboxSelected>>', lambda e: self.refresh())
        tf, self.t_ranking = self.tree(f, [
            ('n', '順位', 50, 'e'), ('name', '四股名', 110, 'w'), ('v', '記録', 70, 'e'),
            ('best', '最高位', 100, 'w'), ('state', '現在', 110, 'w'),
        ], self.open_selected)
        tf.pack(fill='both', expand=True)
        rec.add(f, text='順位' if MOBILE else 'ランキング')
        f = ttk.Frame(rec)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        self.past_var = tk.StringVar()
        self.past_box = Combo(top, textvariable=self.past_var, state='readonly', width=24)
        self.past_box.pack(side='left')
        self.past_box.bind('<<ComboboxSelected>>', lambda e: self.refresh())
        tf, self.t_past = self.tree(f, [
            ('rank', '番付', 110, 'w'), ('name', '四股名', 110, 'w'), ('rec', '成績', 90, 'center'),
            ('stars', '星取表', 270, 'w'), ('note', '備考', 220, 'w'),
        ], self.open_selected)
        tf.pack(fill='both', expand=True)
        rec.add(f, text='番付' if MOBILE else '過去の番付')
        f = ttk.Frame(rec)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        self.closed_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text='閉鎖した部屋も表示', variable=self.closed_var,
                        command=self.refresh).pack(side='left')
        ttk.Label(top, text='' if MOBILE else '(行をダブルクリックで師匠の系譜と所属力士)').pack(side='left', padx=12)
        tf, self.t_heya = self.tree(f, [
            ('name', '部屋', 90, 'w'), ('kan', '冠', 44, 'center'), ('master', '師匠', 150, 'w'),
            ('n', '代', 36, 'e'), ('mk', '幕内', 44, 'e'), ('jr', '十両', 44, 'e'), ('yusho', '優勝', 44, 'e'),
            ('yoko', '横綱', 44, 'e'), ('ozeki', '大関', 44, 'e'), ('san', '三役', 44, 'e'),
            ('maku', '幕内力士', 64, 'e'), ('top', '代表的な力士', 200, 'w'), ('from', '創設', 220, 'w'),
            ('state', '状態', 150, 'w'),
        ], self.open_heya, M_HEYA)
        tf.pack(fill='both', expand=True)
        rec.add(f, text='部屋')

        f = ttk.Frame(self.nb)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        ttk.Label(top, text='絞り込み ' if MOBILE else '四股名・部屋で絞り込み: ').pack(side='left')
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add('write', lambda *a: self.refresh())
        ttk.Entry(top, textvariable=self.filter_var, width=10 if MOBILE else 16).pack(side='left')
        self.retired_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text='引退力士も表示', variable=self.retired_var,
                        command=self.refresh).pack(side='left', padx=12)
        ttk.Label(top, text='' if MOBILE else '(行をダブルクリックで詳細・編集)').pack(side='left')
        tf, self.t_meikan = self.tree(f, [
            ('name', '四股名', 110, 'w'), ('heya', '部屋', 80, 'w'), ('state', '現在', 110, 'w'),
            ('best', '最高位', 100, 'w'), ('age', '年齢', 44, 'e'), ('from', '出身', 100, 'w'), ('style', '型', 44, 'center'),
            ('nb', '幕内場所', 70, 'e'), ('w', '幕内勝', 60, 'e'), ('l', '幕内敗', 60, 'e'),
            ('yusho', '優勝', 44, 'e'), ('sansho', '三賞', 44, 'e'), ('kin', '金星', 44, 'e'),
        ], self.open_selected, M_MEIKAN)
        tf.pack(fill='both', expand=True)
        self.nb.add(f, text='名鑑' if MOBILE else '力士名鑑')

    def _build_bar(self):
        menu = tk.Menu(self)
        m_file = tk.Menu(menu, tearoff=0)
        m_file.add_command(label='新しい世界を作る', command=self.new_world)
        m_file.add_command(label='開く…', command=self.open_file, accelerator='Ctrl+O')
        m_file.add_command(label='上書き保存', command=self.save_file, accelerator='Ctrl+S')
        m_file.add_command(label='名前を付けて保存…', command=lambda: self.save_file(True))
        m_file.add_separator()
        m_file.add_command(label='終了', command=self.on_close)
        menu.add_cascade(label='ファイル', menu=m_file)
        m_rik = tk.Menu(menu, tearoff=0)
        m_rik.add_command(label='力士を追加…', command=self.add_rikishi)
        menu.add_cascade(label='力士', menu=m_rik)
        self.config(menu=menu)
        self.bind('<Control-s>', lambda e: self.save_file())
        self.bind('<Control-o>', lambda e: self.open_file())

        bar = ttk.Frame(self, padding=6)
        bar.pack(fill='x')
        ttk.Label(bar, textvariable=self.status, font=(FONT[0], 13, 'bold')).pack(side='left')
        self.years = tk.IntVar(value=10)
        b = ttk.Button(bar, text='年進める', command=self.run_years)
        b.pack(side='right')
        self.buttons.append(b)
        ttk.Spinbox(bar, from_=1, to=100, width=4, textvariable=self.years).pack(side='right', padx=(12, 2))
        for text, cmd in (('1年進める', lambda: self.run_basho(6)), ('場所終了まで', lambda: self.run_basho(1))):
            b = ttk.Button(bar, text=text, command=cmd)
            b.pack(side='right', padx=2)
            self.buttons.append(b)
        self.day_button = ttk.Button(bar, command=self.step_day, width=14)
        self.day_button.pack(side='right', padx=2)
        self.buttons.append(self.day_button)

    def _build_bar_mobile(self):
        """スマホの上の操作部: 1行目に状況、2行目に進めるボタンとメニュー"""
        label = ttk.Label(self, textvariable=self.status, font=(FONT[0], 12, 'bold'), padding=(8, 6))
        wrap_label(label).pack(fill='x')
        bar = ttk.Frame(self, padding=(4, 0, 4, 6))
        bar.pack(fill='x')
        self.day_button = ttk.Button(bar, command=self.step_day)
        for i, (b, weight) in enumerate((
                (self.day_button, 4), (ttk.Button(bar, text='場所終了まで', command=lambda: self.run_basho(1)), 4),
                (ttk.Button(bar, text='1年', command=lambda: self.run_basho(6)), 2),
                (ttk.Button(bar, text='メニュー', command=self.mobile_menu), 3))):
            b.grid(row=0, column=i, sticky='nsew', padx=2)
            bar.columnconfigure(i, weight=weight, uniform='bar')
            self.buttons.append(b)

    def mobile_menu(self):
        cmd = ChoicePage(self, 'メニュー', '', [
            ('何年か進める', self.choose_years), ('保存する', self.save_file),
            ('別名で保存する', lambda: self.save_file(True)), ('セーブデータを開く', self.open_file),
            ('力士を追加', self.add_rikishi), ('新しい世界を作る', self.new_world), ('終了', self.on_close)]).result
        if cmd:
            cmd()

    def choose_years(self):
        years = ChoicePage(self, '何年進めますか?', '昇進は目安どおり自動で決まります。',
                           [(f'{n}年', n) for n in (3, 5, 10, 20, 50, 100)]).result
        if years:
            self.run_basho(years * 6)

    # ------------------------------------------------------------ 表示更新

    def current_row(self, r, top):
        tags = ('kyujo',) if r.kyujo else ('lead',) if r.division == '幕内' and r.wins == top and self.world.day else ()
        return (str(r.id), (
            r.label() + ((' カド' if MOBILE else ' (カド番)') if r.kadoban else ''), r.shikona, heya.heya_name(self.world, r),
            r.wins, r.losses, r.absences or '',
            r.stars, r.style, int(r.age), round(engine.overall(r)), cond_text(r), injury_text(r),
            r.shusshin, r.yusho or '',
        ), tags)

    def state_text(self, r):
        if r.active:
            return r.label()
        return f'{r.retire_reason}({self.world.start_year + r.retired_at // 6}年)'

    def refresh(self):
        w = self.world
        if w.finished:
            h = w.history[-1]
            c = w.rikishi[h['yusho']]
            self.status.set(f'{w.basho_name()} 終了 ― 優勝 {c.shikona}({h["label"]}) {h["w"]}勝{h["l"]}敗'
                            + (' [自動保存済]' if self.autosaved == w.basho_index else ''))
            self.day_button.config(text='番付発表へ')
        else:
            self.status.set(f'{w.basho_name()} ' + (f'{w.day}日目終了' if w.day else '初日前'))
            self.day_button.config(text='千秋楽へ' if w.day == 14 else f'{w.day + 1}日目へ')
        name = os.path.basename(self.path) if self.path else '未保存'
        self.title(f'大相撲シミュレーター - {name}{" *" if self.dirty else ""}')

        tab = self.nb.index('current')
        if tab == 0:
            mk = w.active('幕内')
            top = max(r.wins for r in mk)
            self.fill(self.t_makuuchi, [self.current_row(r, top) for r in mk])
        elif tab == 1:
            self.refresh_bouts()
        elif tab == 2:
            self.fill(self.t_juryo, [self.current_row(r, -1) for r in w.active('十両')])
        elif tab == 3:
            self.news.config(state='normal')
            self.news.delete('1.0', 'end')
            self.news.insert('1.0', '\n'.join(w.news))
            self.news.config(state='disabled')
        elif tab == 4:
            self.refresh_records()
        else:
            self.refresh_meikan()

    def refresh_bouts(self):
        w = self.world
        days = [f'{d}日目' for d in range(1, w.day + 1)]
        self.day_box.config(values=days)
        if self.day_var.get() not in days:
            self.day_var.set(days[-1] if days else '')
        rs = w.active('幕内') + w.active('十両')
        self.rik_choices = {f'{r.label()} {r.shikona}': r.id for r in rs}
        self.rik_box.config(values=list(self.rik_choices))
        sel = getattr(self, 'rik_id', None)
        if sel not in self.rik_choices.values():
            sel = self.rik_id = rs[0].id
        r = w.rikishi[sel]
        self.rik_var.set(f'{r.label()} {r.shikona}')
        by_rikishi = self.bout_mode.get() == 'rikishi'
        self.bouts_day_frame.pack_forget()
        self.bouts_rik_frame.pack_forget()
        (self.bouts_rik_frame if by_rikishi else self.bouts_day_frame).pack(fill='both', expand=True)
        if by_rikishi:
            self.refresh_rikishi_bouts(r)
            return
        if not days:
            self.fill(self.t_bouts, [])
            return
        day = days.index(self.day_var.get()) + 1

        def rec(r):
            return stars_record(r.stars[:day])
        rows = []
        bouts = w.days[day - 1]
        for div in ('十両', '幕内'):
            rows.append((None, ('', f'― {div} ―') + ('',) * 7, ('sep',)))
            for b in reversed([b for b in bouts if b['div'] == div]):
                e, x = w.rikishi[b['a']], w.rikishi[b['b']]
                e_won = b['w'] == e.id
                fusen = b['k'] == '不戦'
                rows.append((None, (
                    e.label(), e.shikona, rec(e), ('□' if fusen else '○') if e_won else ('■' if fusen else '●'),
                    b['k'], ('■' if fusen else '●') if e_won else ('□' if fusen else '○'), rec(x),
                    x.shikona, x.label(),
                ), (), f'{e.id}-{x.id}'))
        self.fill(self.t_bouts, [(f'r{i}-{row[3]}' if len(row) > 3 else f'r{i}', row[1], row[2])
                                 for i, row in enumerate(rows)])

    def refresh_rikishi_bouts(self, r):
        """選んだ力士の今場所15日間の取組"""
        self.fill(self.t_rik_bouts, bout_rows(self.world, r.stars, engine.bout_log(self.world, r)))

    def select_rikishi_bouts(self, _event=None):
        self.rik_id = self.rik_choices.get(self.rik_var.get())
        self.bout_mode.set('rikishi')
        self.refresh()

    def bout_to_rikishi(self, tree):
        """日別の取組をダブルクリックすると、その力士の15日間を表示する"""
        sel = tree.selection()
        if not sel or sel[0].count('-') < 2:
            return
        east, west = sel[0].split('-')[1:]
        x = tree.tap_x if MOBILE else tree.winfo_pointerx() - tree.winfo_rootx()
        col = tree.column(tree.identify_column(x), 'id')
        self.rik_id = int(west if col in ('wm', 'ww', 'wn', 'wr') else east)
        self.bout_mode.set('rikishi')
        self.refresh()

    def refresh_records(self):
        w = self.world
        sub = self.rec_nb.index('current')
        if sub == 1:
            self.refresh_yokozuna()
            return
        if sub == 2:
            self.refresh_ozeki()
            return
        if sub == 3:
            self.refresh_annual()
            return
        if sub == 6:
            self.refresh_heya()
            return
        sub = {0: 0, 4: 1, 5: 2}[sub]
        if sub == 0:
            rows, count = [], {}
            for h in w.history:
                c = w.rikishi[h['yusho']]
                count[c.id] = count.get(c.id, 0) + 1
                names = [', '.join(w.rikishi[i].shikona for i in h['sansho'][s]) or '―' for s in SANSHO]
                rows.append((f'h{h["b"]}', (w.basho_name(h['b']), c.shikona, heya.heya_name(w, c), h['label'],
                                            f'{h["w"]}勝{h["l"]}敗', count[c.id], h['playoff'], *names), ()))
            self.fill(self.t_yusho, rows[::-1])
        elif sub == 1:
            fn = RANKINGS[self.rank_var.get()]
            scored = sorted(((fn(r), r) for r in w.rikishi.values()), key=lambda x: (-x[0], x[1].id))
            rows = [(str(r.id), (i + 1, r.shikona, v, r.best_label, self.state_text(r)), ())
                    for i, (v, r) in enumerate(scored[:50]) if v > 0]
            self.fill(self.t_ranking, rows)
        else:
            names = [w.basho_name(h['b']) for h in w.history][::-1]
            self.past_box.config(values=names)
            if self.past_var.get() not in names:
                self.past_var.set(names[0] if names else '')
            rows = []
            if names:
                b = len(names) - 1 - names.index(self.past_var.get())
                es = []
                for r in w.rikishi.values():
                    if r.debut > b or (0 <= r.retired_at < b):
                        continue
                    for e in r.career:
                        if e['b'] == b and e['div'] == '幕内':
                            es.append((e['k'], r, e))
                for _, r, e in sorted(es, key=lambda x: x[0]):
                    rows.append((str(r.id), (e['label'], r.shikona, record_text(e['w'], e['l'], e['a']),
                                             e['stars'], entry_note(self.world, e)), ('lead',) if e['yusho'] else ()))
            self.fill(self.t_past, rows)

    def refresh_yokozuna(self):
        w = self.world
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
                n, r.shikona, heya.heya_name(w, r), r.shusshin, promo, *pre, int(r.age - (last - first) / 6), len(es),
                record_text(wins, losses, absences) if es else '',
                f'{wins / (wins + losses):.3f}' if wins + losses else '',
                sum(e['yusho'] for e in es), r.yusho, end,
            ), ('lead',) if r.active else ()))
        self.fill(self.t_yokozuna, rows[::-1])

    def refresh_ozeki(self):
        """歴代大関。再昇進は代を空けて載せる。陥落翌場所の10勝による特例復帰は昇進に数えない"""
        w = self.world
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
        rows, num = [], 0
        for b, _, r, start, pre, n, again in sorted(items, key=lambda x: x[:2]):
            if not again:
                num += 1
            last = w.basho_index if r.active else r.retired_at
            rows.append((f'{r.id}:{b}', (
                '' if again else num, r.shikona, heya.heya_name(w, r), r.shusshin,
                w.basho_name(b) + ('(開始時)' if start else '(再昇進)' if again else ''),
                *pre_promotion(w, [] if start else pre, 3, with_rank=True),
                '' if start else f'{sum(e["w"] for e in pre)}勝',
                int(r.age - (last - b) / 6), n, r.best_label,
                '現役' if r.active else w.basho_name(r.retired_at),
            ), ('lead',) if r.active and r.rank == '大関' else ()))
        self.fill(self.t_ozeki, rows[::-1])

    def open_ozeki(self, tree):
        sel = tree.selection()
        if sel:
            DetailWindow(self, self.world.rikishi[int(sel[0].split(':')[0])])

    def refresh_annual(self):
        w = self.world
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
        self.fill(self.t_annual, rows)

    def open_annual(self, tree):
        sel = tree.selection()
        if sel:
            DetailWindow(self, self.world.rikishi[int(sel[0].split(':')[1])])

    def heya_stats(self):
        """部屋ごとの所属力士の集計。{部屋id: 集計の辞書}
        best は最高位が [横綱, 大関, 関脇・小結] だった力士の数"""
        w = self.world
        st = {h['id']: {'mk': 0, 'jr': 0, 'yusho': 0, 'best': [0, 0, 0], 'maku': 0, 'rs': []} for h in w.heya}
        for r in w.rikishi.values():
            if r.heya < 0:
                continue
            x = st[r.heya]
            x['rs'].append(r)
            if r.active:
                x['mk' if r.division == '幕内' else 'jr'] += 1
            x['yusho'] += r.yusho
            if r.best_key[0] <= 3:
                x['best'][min(r.best_key[0], 2)] += 1
            x['maku'] += r.best_key[0] <= 4
        return st

    def refresh_heya(self):
        w = self.world
        st = self.heya_stats()
        rows = []
        for h in w.heya:
            if not heya.is_open(h) and not self.closed_var.get():
                continue
            x = st[h['id']]
            stars = sorted((r for r in x['rs'] if r.best_key[0] <= 4), key=lambda r: (r.best_key, -r.yusho))[:2]
            parent = f'({w.heya[h["parent"]]["name"]}から独立)' if h['parent'] >= 0 else ''
            rows.append((x['yusho'], x['mk'] + x['jr'], h['id'], (str(h['id']), (
                h['name'], h['kan'], heya.master_text(w, h) if heya.is_open(h) else '', len(h['masters']),
                x['mk'] or '', x['jr'] or '', x['yusho'] or '', x['best'][0] or '', x['best'][1] or '',
                x['best'][2] or '', x['maku'] or '',
                '、'.join(f'{r.shikona}({r.best_label[1:]})' for r in stars),
                ('開始時から' if h['founded'] < 0 else w.basho_name(h['founded'])) + parent,
                '存続' if heya.is_open(h) else f'{w.basho_name(h["closed"])}に閉鎖',
            ), () if heya.is_open(h) else ('kyujo',))))
        rows.sort(key=lambda t: (-t[0], -t[1], t[2]))
        self.fill(self.t_heya, [t[3] for t in rows])

    def open_heya(self, tree):
        sel = tree.selection()
        if sel:
            HeyaWindow(self, self.world.heya[int(sel[0])])

    def refresh_meikan(self):
        w = self.world
        text = self.filter_var.get().strip()
        rs = [r for r in w.rikishi.values() if (r.active or self.retired_var.get())
              and (text in r.shikona or (text and text in heya.heya_name(w, r)))]
        rs.sort(key=lambda r: (not r.active, r.key() if r.active else tuple(r.best_key), -r.yusho))
        rows = []
        for r in rs:
            n, wins, losses, _ = r.makuuchi_total()
            rows.append((str(r.id), (r.shikona, heya.heya_name(w, r), self.state_text(r), r.best_label,
                                     int(r.age), r.shusshin, r.style,
                                     n or '', wins or '', losses or '', r.yusho or '',
                                     sum(r.sansho.values()) or '', r.kinboshi or ''),
                         () if r.active else ('kyujo',)))
        self.fill(self.t_meikan, rows)

    # ------------------------------------------------------------ 進行

    def changed(self):
        self.dirty = True
        self.day_var.set('')
        if self.world.finished and self.autosaved != self.world.basho_index:
            self.autosave()
        self.refresh()

    def autosave(self):
        """場所終了時の自動保存。途中で落ちても壊れないよう、一時ファイルに書いてから置き換える。"""
        try:
            os.makedirs(os.path.dirname(AUTOSAVE), exist_ok=True)
            self.world.save(AUTOSAVE + '.tmp')
            os.replace(AUTOSAVE + '.tmp', AUTOSAVE)
            self.autosaved = self.world.basho_index
        except OSError as e:
            show_message(self, '自動保存失敗', f'自動保存できませんでした。\n{e}', error=True)

    def resume_autosave(self):
        """起動時、自動保存があればそこから再開するか尋ねる"""
        if not os.path.exists(AUTOSAVE):
            return
        try:
            world = World.load(AUTOSAVE)
        except Exception:
            return
        when = datetime.fromtimestamp(os.path.getmtime(AUTOSAVE))
        if ask_yes_no(self, '自動保存から再開', f'{world.basho_name()} 終了時点の自動保存があります'
                      f'({when:%m/%d %H:%M}保存)。\n\n続きから遊びますか?\n'
                      '(「いいえ」で新しい世界を始めます)'):
            self.world, self.autosaved = world, world.basho_index

    def step_day(self):
        if self.world.finished:
            engine.next_basho(self.world, self.ask_promotion)
            self.nb.select(3)  # 番付発表のニュースを見せる
        else:
            engine.advance_day(self.world)
        self.changed()

    def ask_promotion(self, kind, r, recommended):
        """大関・横綱の昇進候補についてユーザーに諮る"""
        n = 2 if kind == '横綱' else 3
        es = r.career[-n:]
        lines = [f'  {self.world.basho_name(e["b"])}  {e["label"]}  {record_text(e["w"], e["l"], e["a"])}'
                 + (' 優勝' if e['yusho'] else f' {jun_text(self.world, e)}' if e['jun'] else '') for e in es]
        guide = '2場所連続優勝またはそれに準ずる成績' if kind == '横綱' else '三役で直近3場所33勝(直近10勝以上)'
        msg = (f'{r.shikona}の{kind}昇進について諮問します。\n\n' + '\n'.join(lines)
               + f'\n\n直近{n}場所 計{sum(e["w"] for e in es)}勝\n目安: {guide}\n'
               + ('→ 目安を満たしています' if recommended else '→ 目安にわずかに届きません')
               + f'\n\n{kind}に昇進させますか?')
        title = '横綱審議委員会' if kind == '横綱' else '大関昇進の諮問'
        return ask_yes_no(self, title, msg, 'yes' if recommended else 'no')

    def run_years(self):
        try:
            years = self.years.get()
        except tk.TclError:
            return
        self.run_basho(max(1, min(100, years)) * 6)

    def run_basho(self, n):
        self.busy = True
        for b in self.buttons:
            b.config(state='disabled')
        for i in range(n):  # 1場所ずつ進めるときだけ昇進を諮問する
            engine.finish_current_basho(self.world, self.ask_promotion if n == 1 else None)
            if n > 1:
                self.status.set(f'進行中… {i + 1}/{n}場所 ({self.world.basho_name()})')
                self.update()
        for b in self.buttons:
            b.config(state='normal')
        self.busy = False
        self.changed()

    # ------------------------------------------------------------ 力士の詳細・編集

    def open_selected(self, tree):
        sel = tree.selection()
        if sel and sel[0].isdigit():
            DetailWindow(self, self.world.rikishi[int(sel[0])])

    def open_champion(self, tree):
        sel = tree.selection()
        if sel:
            DetailWindow(self, self.world.rikishi[self.world.history[int(sel[0][1:])]['yusho']])

    def add_rikishi(self):
        w = self.world
        if w.day != 0 or w.finished:
            show_message(self, '力士を追加', '力士の追加は場所前(番付発表後、初日の前)にだけ行えます。')
            return
        r = engine.gen_rikishi(w, 22.0)
        last = w.active('十両')[-1]
        dlg = EditDialog(self, r, f'力士を追加({last.label()} {last.shikona} と入れ替わります)')
        if dlg.ok:
            engine.add_rikishi(w, r)
            self.changed()
        else:
            w.used_names.discard(r.shikona)

    # ------------------------------------------------------------ ファイル

    def confirm_discard(self):
        return not self.dirty or ask_ok(
            self, '確認', '保存していない変更があります。破棄してよろしいですか?')

    def new_world(self):
        if self.confirm_discard():
            self.world, self.path, self.dirty, self.autosaved = engine.new_world(), None, False, None
            self.day_var.set('')
            self.refresh()

    def open_file(self):
        if not self.confirm_discard():
            return
        if MOBILE:  # 端末のファイル選択は使いづらいので、save フォルダの中から選ぶ
            folder = os.path.dirname(AUTOSAVE)
            names = sorted((n for n in os.listdir(folder) if n.endswith('.json')),
                           key=lambda n: -os.path.getmtime(os.path.join(folder, n))) if os.path.isdir(folder) else []
            if not names:
                show_message(self, 'セーブデータを開く', 'セーブデータがまだありません。')
                return
            name = PickPage(self, 'セーブデータを開く', names).result
            path = os.path.join(folder, name) if name else ''
        else:
            path = filedialog.askopenfilename(parent=self, filetypes=[('セーブデータ', '*.json')])
        if not path:
            return
        try:
            self.world = World.load(path)
        except Exception as e:
            show_message(self, '読み込み失敗', f'セーブデータを読み込めませんでした。\n{e}', error=True)
            return
        self.path, self.dirty = path, False
        self.autosaved = self.world.basho_index if self.world.finished else None
        self.day_var.set('')
        self.refresh()

    def save_file(self, ask=False):
        path = self.path
        if ask or not path:
            name = f'sumo_save_{datetime.now():%Y%m%d%H%M%S}.json'
            if MOBILE:
                path = os.path.join(os.path.dirname(AUTOSAVE), name)
            else:
                path = filedialog.asksaveasfilename(
                    parent=self, defaultextension='.json', filetypes=[('セーブデータ', '*.json')], initialfile=name)
            if not path:
                return
        try:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            self.world.save(path)
        except OSError as e:
            show_message(self, '保存失敗', f'保存できませんでした。\n{e}', error=True)
            return
        self.path, self.dirty = path, False
        self.refresh()
        if MOBILE:  # ウィンドウの題名が見えないので、保存できたことを知らせる
            show_message(self, '保存しました', f'save フォルダの {os.path.basename(path)} に保存しました。')

    def on_close(self):
        if not self.busy and self.confirm_discard():
            self.destroy()


class DetailWindow(Window):
    def __init__(self, app, r):
        super().__init__(app)
        self.app, self.r = app, r
        self.geometry(f'{int(1040 * app.scale)}x{int(800 * app.scale)}')
        self.head = tk.StringVar()
        label = ttk.Label(self, textvariable=self.head, font=(FONT[0], 10 if MOBILE else 12), padding=8, justify='left')
        label.pack(anchor='w', fill='x')
        body = ttk.Frame(self)
        body.pack(fill='both', expand=True, padx=8, pady=(0, 8))
        nb = ttk.Notebook(body)
        if MOBILE:  # 横に並べる幅がないので、能力はタブにする
            wrap_label(label)
            left = ttk.Frame(nb, padding=4)
            nb.pack(fill='both', expand=True)
        else:
            left = ttk.Frame(body)
            left.pack(side='left', fill='y')
            nb.pack(side='left', fill='both', expand=True, padx=(8, 0))
        f, self.t_abil = app.tree(left, [('k', '能力', 80, 'w'), ('cur', '現在', 50, 'e'), ('pot', '素質', 50, 'e')])
        f.pack(fill='both', expand=True)
        ttk.Button(left, text='編集…', command=self.edit).pack(fill='x', pady=(6, 0))
        right = ttk.Frame(nb, padding=4)
        nb.add(right, text='場所別成績')
        f, self.t_career = app.tree(right, [
            ('b', '場所', 180, 'w'), ('rank', '番付', 100, 'w'), ('rec', '成績', 90, 'center'),
            ('stars', '星取表', 270, 'w'), ('note', '備考', 150, 'w'),
        ], mobile=M_CAREER)
        f.pack(fill='both', expand=True)
        self.t_career.bind('<<TreeviewSelect>>', lambda e: self.show_bouts())
        self.bouts_head = tk.StringVar()
        ttk.Label(right, textvariable=self.bouts_head, padding=(0, 6, 0, 2)).pack(anchor='w')
        f, self.t_bouts = app.tree(right, BOUT_COLS, app.open_selected, M_RIK_BOUTS)
        self.pack_lower(f, self.t_career, self.t_bouts, 15)
        self._build_h2h(nb)
        if MOBILE:
            nb.add(left, text='能力')
        self.show()

    @staticmethod
    def pack_lower(frame, upper, lower, height):
        """下の表を置く。PC では height 行ぶん、スマホでは上の表と高さを分け合う"""
        if MOBILE:
            upper.configure(height=1)
            lower.configure(height=1)
            frame.pack(fill='both', expand=True)
        else:
            lower.configure(height=height)
            frame.pack(fill='x')

    def _build_h2h(self, nb):
        app = self.app
        page = ttk.Frame(nb, padding=4)
        nb.add(page, text='対戦成績')
        self.h2h_head = tk.StringVar()
        wrap_label(ttk.Label(page, textvariable=self.h2h_head, padding=(0, 2, 0, 4))).pack(anchor='w', fill='x')
        f, self.t_h2h = app.tree(page, H2H_COLS, app.open_selected, M_H2H, select_first=True)
        f.pack(fill='both', expand=True)
        for cid, *_ in H2H_COLS:
            self.t_h2h.heading(cid, command=lambda c=cid: self.sort_h2h(c))
        self.t_h2h.bind('<<TreeviewSelect>>', lambda e: self.show_h2h_bouts())
        self.h2h_sort = ('n', True)  # 並べ替えの列と、降順か
        self.h2h_bouts_head = tk.StringVar()
        ttk.Label(page, textvariable=self.h2h_bouts_head, padding=(0, 6, 0, 2)).pack(anchor='w')
        f, self.t_h2h_bouts = app.tree(page, H2H_BOUT_COLS)
        self.pack_lower(f, self.t_h2h, self.t_h2h_bouts, 10)

    def show(self):
        r, w = self.r, self.app.world
        self.title(r.shikona)
        n, wins, losses, absences = r.makuuchi_total()
        sansho = ' '.join(f'{s}{c}' for s, c in r.sansho.items() if c) or 'なし'
        master = [f'{h["name"]}部屋の{i + 1}代師匠' + ('(創設)' if i == 0 and h['founded'] >= 0 else '')
                  for h in w.heya for i, m in enumerate(h['masters']) if m['id'] == r.id]
        self.head.set(
            f'{r.shikona}  {heya.heya_name(w, r)}部屋  {self.app.state_text(r)}  最高位 {r.best_label}'
            + (f'  引退後 {"、".join(master)}' if master else '') + '\n'
            f'{r.shusshin}出身  {int(r.age)}歳  {r.height}cm {r.weight}kg  {r.style}相撲  '
            f'実力 {engine.overall(r):.0f}  全盛期 {r.peak_age:.0f}歳前後\n'
            f'幕内 {n}場所 {record_text(wins, losses, absences)}  優勝 {r.yusho}回  三賞 {sansho}  '
            f'金星 {r.kinboshi}  最多連勝 {r.best_streak}')
        App.fill(self.t_abil, [(k, (ABIL_JP[k], round(r.cur[k]), round(r.pot[k])), ()) for k in ABILS])
        rows = [(str(i), (w.basho_name(e['b']), e['label'], record_text(e['w'], e['l'], e['a']), e['stars'],
                          entry_note(w, e)), ('lead',) if e['yusho'] else ()) for i, e in enumerate(r.career)]
        if r.active and w.day and not w.finished:  # 場所中なら今場所も載せる
            rows.append(('now', (w.basho_name() + ('' if MOBILE else '(場所中)'), r.label(), r.record(), r.stars,
                                 '場所中' if MOBILE else ''), ()))
        App.fill(self.t_career, rows[::-1])
        if rows:  # 最新の場所の取組を表示しておく
            self.t_career.selection_set(rows[-1][0])
        self.show_bouts()
        self.h2h = engine.head_to_heads(w, r)
        self.show_h2h()

    def sort_h2h(self, col):
        """見出しのクリックで並べ替える。同じ列をもう一度押すと逆順"""
        cur, desc = self.h2h_sort
        self.h2h_sort = (col, not desc if col == cur else col not in ('name', 'rank', 'best'))
        self.show_h2h()

    def show_h2h(self):
        """力士ごとの対戦成績の表。選択中の相手は並べ替えても保つ"""
        w = self.app.world
        sel = self.t_h2h.selection()
        items = []
        for oid, h in self.h2h.items():
            o, n = w.rikishi[oid], h['w'] + h['l']
            rate = h['w'] / n if n else -1
            last = h['bouts'][-1] if h['bouts'] else (-1, 0, '', '')
            fusen = ' '.join(f'{c}{t}' for c, t in ((h['fw'], '勝'), (h['fl'], '敗')) if c)
            banzuke = (not o.active, o.key() if o.active else tuple(o.best_key))  # 現役が先、引退は最高位順
            keys = {'name': o.shikona, 'rank': banzuke, 'best': tuple(o.best_key), 'n': n, 'w': h['w'],
                    'l': h['l'], 'rate': (rate, n), 'fusen': h['fw'] + h['fl'], 'last': last[:2]}
            row = (str(oid), (o.shikona, self.app.state_text(o), o.best_label, n, h['w'], h['l'],
                              f'{rate:.0%}' if n else '', fusen,
                              f'{w.basho_name(last[0])} {last[2]}' if h['bouts'] else ''),
                   () if o.active else ('kyujo',))
            items.append((keys, banzuke, row))
        col, desc = self.h2h_sort
        items.sort(key=lambda x: x[1])
        items.sort(key=lambda x: x[0][col], reverse=desc)  # 同じ値なら番付順のまま
        App.fill(self.t_h2h, [row for _, _, row in items])
        for cid, title, *_ in H2H_COLS:
            self.t_h2h.heading(cid, text=title + (('▼' if desc else '▲') if cid == col else ''))
        wins, losses = (sum(h[k] for h in self.h2h.values()) for k in 'wl')
        self.h2h_head.set(f'対戦相手 {len(items)}人  {wins}勝{losses}敗(十両を含み、不戦は除く)'
                          + ('  見出しで並べ替え、選んだ行をもう一度タップで相手の詳細' if MOBILE else
                               '  見出しのクリックで並べ替え、行をダブルクリックで相手の詳細'))
        if sel and self.t_h2h.exists(sel[0]):
            self.t_h2h.selection_set(sel[0])
            self.t_h2h.see(sel[0])
        elif items:
            self.t_h2h.selection_set(items[0][2][0])
        self.show_h2h_bouts()

    def show_h2h_bouts(self):
        """選んだ相手との取組を新しい順に下の表に出す"""
        r, w = self.r, self.app.world
        sel = self.t_h2h.selection()
        if not sel:
            self.h2h_bouts_head.set('相手を選ぶと、その相手との取組を表示します')
            App.fill(self.t_h2h_bouts, [])
            return
        o, h = w.rikishi[int(sel[0])], self.h2h[int(sel[0])]
        labels = [{e['b']: e['label'] for e in x.career} for x in (r, o)]
        rows = [(str(i), (w.basho_name(b), f'{d}日目', mark, kim,
                          *(ls.get(b, x.label()) for ls, x in zip(labels, (r, o)))), ())
                for i, (b, d, mark, kim) in enumerate(h['bouts'])]
        App.fill(self.t_h2h_bouts, rows[::-1])
        missing = h['w'] + h['l'] - sum(b[2] in '○●' for b in h['bouts'])
        self.h2h_bouts_head.set(f'{o.shikona} との取組  {h["w"]}勝{h["l"]}敗'
                                + (f'(ほかに、取組の記録を始める前の対戦が{missing}番)' if missing else ''))

    def show_bouts(self):
        """経歴で選んだ場所の15日間の取組を下の表に出す"""
        r, w = self.r, self.app.world
        sel = self.t_career.selection()
        if not sel:
            self.bouts_head.set('場所を選ぶと、その場所の15日間の取組を表示します')
            App.fill(self.t_bouts, [])
            return
        if sel[0] == 'now':
            name, rows = w.basho_name(), bout_rows(w, r.stars, engine.bout_log(w, r))
        else:
            e = r.career[int(sel[0])]
            name = w.basho_name(e['b'])
            rows = bout_rows(w, e['stars'], e['bouts'], e['b']) if 'bouts' in e else None
        if rows is None:
            self.bouts_head.set(f'{name} の取組: 記録がありません(取組の記録を始める前の場所です)')
            App.fill(self.t_bouts, [])
        else:
            self.bouts_head.set(f'{name} の取組(行を{OPEN}で相手の詳細)')
            App.fill(self.t_bouts, rows)

    def edit(self):
        if EditDialog(self, self.r, f'{self.r.shikona} を編集').ok:
            self.show()
            self.app.changed()


class HeyaWindow(Window):
    """部屋の詳細: 創設・独立の系譜、歴代師匠、所属した力士"""

    def __init__(self, app, h):
        super().__init__(app)
        w = app.world
        self.title(f'{h["name"]}部屋')
        self.geometry(f'{int(820 * app.scale)}x{int(700 * app.scale)}')
        founded = '開始時から' if h['founded'] < 0 else f'{w.basho_name(h["founded"])}創設'
        if h['parent'] >= 0:
            founded += f'({w.heya[h["parent"]]["name"]}部屋から独立)'
        children = [x['name'] for x in w.heya if x['parent'] == h['id']]
        state = '存続' if heya.is_open(h) else f'{w.basho_name(h["closed"])}に閉鎖'
        text = (f'{h["name"]}部屋  冠「{h["kan"]}」({heya.rate_text(h)}が名乗る)  {founded}  {state}'
                + (f'\n独立した部屋: {"、".join(children)}' if children else ''))
        label = ttk.Label(self, text=text, font=(FONT[0], 10 if MOBILE else 12), padding=8, justify='left')
        label.pack(anchor='w', fill='x')
        if MOBILE:
            wrap_label(label)
        f, t = app.tree(self, [('n', '代', 40, 'e'), ('name', '師匠', 200, 'w'), ('from', '就任', 200, 'w'),
                               ('to', '退任', 200, 'w')], app.open_selected)
        t.configure(height=3 if MOBILE else 6)
        f.pack(fill='x', padx=8)
        rows = []
        for i, m in enumerate(h['masters']):
            name = f'{h["name"]}親方(記録なし)'
            if m['id'] >= 0:
                r = w.rikishi[m['id']]
                name = heya.former(r)
            start = '開始時から' if i == 0 and h['founded'] < 0 else w.basho_name(m['from'])
            if i + 1 < len(h['masters']):
                end = w.basho_name(h['masters'][i + 1]['from'])
            else:
                end = '' if heya.is_open(h) else w.basho_name(h['closed'])
            iid = str(m['id']) if m['id'] >= 0 else f'm{i}'
            rows.append((iid, (i + 1, name, start, end), ()))
        App.fill(t, rows[::-1])
        ttk.Label(self, text=f'所属した力士(最高位の順。行を{OPEN}で詳細)', padding=(8, 8, 8, 2)).pack(anchor='w')
        f, t = app.tree(self, [
            ('name', '四股名', 110, 'w'), ('state', '現在', 130, 'w'), ('best', '最高位', 100, 'w'),
            ('nb', '幕内場所', 70, 'e'), ('w', '幕内勝', 60, 'e'), ('yusho', '優勝', 44, 'e'),
            ('sansho', '三賞', 44, 'e'), ('from', '出身', 90, 'w'),
        ], app.open_selected)
        f.pack(fill='both', expand=True, padx=8, pady=(0, 8))
        rs = sorted((r for r in w.rikishi.values() if r.heya == h['id']),
                    key=lambda r: (tuple(r.best_key), -r.yusho, not r.active, r.id))
        rows = []
        for r in rs:
            n, wins, _, _ = r.makuuchi_total()
            rows.append((str(r.id), (r.shikona, app.state_text(r), r.best_label, n or '', wins or '',
                                     r.yusho or '', sum(r.sansho.values()) or '', r.shusshin),
                         () if r.active else ('kyujo',)))
        App.fill(t, rows)


class EditDialog(Window):
    """力士の編集。OK で力士オブジェクトを書き換え、self.ok が True になる。"""

    def __init__(self, parent, r, title):
        super().__init__(parent)
        self.r, self.ok = r, False
        self.title(title)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=12)
        frm.pack()
        self.vars = {}
        fields = [('shikona', '四股名', r.shikona), ('shusshin', '出身', r.shusshin), ('age', '年齢', round(r.age, 1)),
                  ('height', '身長 (cm)', r.height), ('weight', '体重 (kg)', r.weight),
                  ('peak_age', '全盛期の年齢', round(r.peak_age, 1)), ('injury', '怪我 (0=なし)', round(r.injury, 1))]
        for i, (key, label, value) in enumerate(fields):
            ttk.Label(frm, text=label).grid(row=i, column=0, sticky='w', pady=2)
            self.vars[key] = tk.StringVar(value=str(value))
            ttk.Entry(frm, textvariable=self.vars[key], width=14).grid(row=i, column=1, sticky='w', padx=6)
        row = len(fields)
        ttk.Label(frm, text='型').grid(row=row, column=0, sticky='w', pady=2)
        self.vars['style'] = tk.StringVar(value=r.style)
        Combo(frm, textvariable=self.vars['style'], values=STYLES, state='readonly',
                     width=11).grid(row=row, column=1, sticky='w', padx=6)
        # 能力は、PC では右側に、スマホでは基本情報の下に並べる
        top, left = (row + 2, 0) if MOBILE else (0, 2)
        pad = 0 if MOBILE else 24
        ttk.Label(frm, text='能力 (1〜100)').grid(row=top, column=left, sticky='w' if MOBILE else '', padx=(pad, 6),
                                               pady=(10 if MOBILE else 0, 0))
        ttk.Label(frm, text='現在').grid(row=top, column=left + 1)
        ttk.Label(frm, text='素質').grid(row=top, column=left + 2)
        for i, k in enumerate(ABILS, start=top + 1):
            ttk.Label(frm, text=ABIL_JP[k]).grid(row=i, column=left, sticky='w', padx=(pad, 6))
            for col, src in ((3, r.cur), (4, r.pot)):
                v = self.vars[f'{col}{k}'] = tk.StringVar(value=str(round(src[k])))
                ttk.Spinbox(frm, from_=1, to=100, textvariable=v, width=5).grid(
                    row=i, column=left + col - 2, padx=3, pady=1 if MOBILE else 0)
        ttk.Label(frm, text='※「現在」は場所ごとに「素質」へ向かって成長し、\n   全盛期の2年後から衰えます。',
                  foreground='#555555').grid(row=top + len(ABILS) + 1 if MOBILE else row, column=left, columnspan=3,
                                             sticky='w', padx=(pad, 0))
        # 部屋 (移籍先は存続している部屋だけ)
        self.world = getattr(parent, 'app', parent).world
        self.heya_ids = {h['name']: h['id'] for h in heya.open_heya(self.world)}
        if r.heya >= 0:
            self.heya_ids.setdefault(heya.heya_name(self.world, r), r.heya)
        ttk.Label(frm, text='部屋').grid(row=row + 1, column=0, sticky='w', pady=2)
        self.vars['heya'] = tk.StringVar(value=heya.heya_name(self.world, r))
        Combo(frm, textvariable=self.vars['heya'], values=sorted(self.heya_ids), state='readonly',
                     width=11, height=20).grid(row=row + 1, column=1, sticky='w', padx=6)
        btns = ttk.Frame(frm)
        btns.grid(row=top + len(ABILS) + 2 if MOBILE else row + 2, column=0, columnspan=5, sticky='e', pady=(12, 0))
        ttk.Button(btns, text='OK', command=self.apply).pack(side='left', padx=4)
        ttk.Button(btns, text='キャンセル', command=self.destroy).pack(side='left')
        self.bind('<Return>', lambda e: self.apply())
        self.bind('<Escape>', lambda e: self.destroy())
        self.transient(parent)
        self.grab_set()
        self.wait_window()

    def apply(self):
        v = {k: var.get().strip() for k, var in self.vars.items()}
        try:
            if not v['shikona']:
                raise ValueError('四股名を入力してください')
            nums = {
                'age': (float, 15, 45), 'height': (int, 150, 230), 'weight': (int, 70, 300),
                'peak_age': (float, 20, 40), 'injury': (float, 0, 40),
            }
            parsed = {}
            for key, (typ, lo, hi) in nums.items():
                parsed[key] = typ(float(v[key]))
                if not lo <= parsed[key] <= hi:
                    name = {'age': '年齢', 'height': '身長', 'weight': '体重', 'peak_age': '全盛期の年齢',
                            'injury': '怪我'}[key]
                    raise ValueError(f'{name}は {lo}〜{hi} の範囲で入力してください')
            abil = {}
            for key in v:
                if key[1:] in ABILS:
                    abil[key] = float(v[key])
                    if not 1 <= abil[key] <= 100:
                        raise ValueError('能力は 1〜100 の範囲で入力してください')
        except ValueError as e:
            show_message(self, '入力エラー', str(e), error=True)
            return
        r = self.r
        r.shikona, r.shusshin, r.style = v['shikona'], v['shusshin'], v['style']
        r.heya = self.heya_ids.get(v['heya'], r.heya)
        # 小数部は場所ごとの加齢で変わるため、表示値から動かしたときだけ上書きする
        for key, value in parsed.items():
            if value != round(getattr(r, key), 1):
                setattr(r, key, value)
        for key, value in abil.items():
            target = r.cur if key[0] == '3' else r.pot
            if value != round(target[key[1:]]):
                target[key[1:]] = value
        self.ok = True
        self.destroy()


def main():
    try:  # 高DPI画面で文字がぼやけないようにする
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()
