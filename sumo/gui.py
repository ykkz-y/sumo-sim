"""tkinter による画面"""
import os
import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime
from tkinter import filedialog, ttk

from . import engine
from .mobile import (ANDROID, MOBILE, OPEN, ChoicePage, Combo, PickPage, TouchScroll, Window, ask_ok, ask_yes_no,
                     go_back, mobile_scale, setup_style, show_message, touch_tree, wrap_label)
from .model import ABIL_JP, ABILS, STYLES, World, auto_yomi
from .view import (ABIL_COLS, ANNUAL_COLS, BANZUKE_COLS, BOUTS_COLS, BOUT_COLS, CAREER_COLS, ERAS, ERA_COLS,
                   H2H_BOUT_COLS, H2H_COLS, MEIKAN_COLS, M_BANZUKE, M_BOUTS, M_CAREER, M_ERA, M_H2H, M_MEIKAN,
                   M_OZEKI, M_RIK_BOUTS, M_YOKOZUNA, M_YUSHO, OZEKI_COLS, PAST_COLS, RANKINGS, RANKING_COLS,
                   YOKOZUNA_COLS, YUSHO_COLS, abil_rows, annual_rows, bout_rows, career_bouts, career_rows,
                   current_row, day_bout_rows, detail_head, era_view, h2h_bouts, h2h_rows, h2h_summary, jun_text,
                   meikan_rows, ozeki_rows, past_rows, ranking_rows, record_text, yokozuna_rows, yusho_rows)

FONT = ('Yu Gothic UI', 10)
# 日本語のフォントの候補(上から順に、見つかったものを使う)。
# 中国語用の字形で表示されるのを避けるため、日本語用であることが明らかな名前を並べる
FONT_CANDIDATES = ['Yu Gothic UI', 'Meiryo UI', 'Meiryo', 'Noto Sans CJK JP', 'Noto Sans JP',
                   'Source Han Sans JP', 'Source Han Sans', 'Droid Sans Japanese', 'IPAexGothic', 'IPAGothic',
                   'TakaoGothic', 'VL Gothic', 'Hiragino Sans', 'MS Gothic']
# 場所が終わるたびに自動保存するファイル
AUTOSAVE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'save', 'autosave.json')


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

        f, self.t_makuuchi = self.tree(self.nb, BANZUKE_COLS, self.open_selected, M_BANZUKE)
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
        self.bouts_day_frame, self.t_bouts = self.tree(f, BOUTS_COLS, self.bout_to_rikishi, M_BOUTS)
        self.bouts_rik_frame, self.t_rik_bouts = self.tree(f, BOUT_COLS, self.open_selected, M_RIK_BOUTS)
        self.nb.add(f, text='取組' if MOBILE else '取組結果')

        f, self.t_juryo = self.tree(self.nb, BANZUKE_COLS, self.open_selected, M_BANZUKE)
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
        f, self.t_yusho = self.tree(rec, YUSHO_COLS, self.open_champion, M_YUSHO)
        rec.add(f, text='優勝' if MOBILE else '歴代優勝')
        f, self.t_yokozuna = self.tree(rec, YOKOZUNA_COLS, self.open_selected, M_YOKOZUNA)
        rec.add(f, text='横綱' if MOBILE else '歴代横綱')
        f = ttk.Frame(rec)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        self.era_var = tk.StringVar(value='すべて')
        box = Combo(top, textvariable=self.era_var, values=list(ERAS), state='readonly', width=12)
        box.pack(side='left')
        box.bind('<<ComboboxSelected>>', lambda e: self.refresh())
        if not MOBILE:
            ttk.Label(top, text=' (行をダブルクリックで、その期間の最初の場所の番付へ)').pack(side='left')
        self.era_text = tk.StringVar()
        wrap_label(ttk.Label(f, textvariable=self.era_text, padding=(8, 2, 8, 6))).pack(fill='x')
        tf, self.t_era = self.tree(f, ERA_COLS, self.open_era, M_ERA)
        tf.pack(fill='both', expand=True)
        rec.add(f, text='時代' if MOBILE else '横綱の時代')
        f, self.t_ozeki = self.tree(rec, OZEKI_COLS, self.open_ozeki, M_OZEKI)
        rec.add(f, text='大関' if MOBILE else '歴代大関')
        f, self.t_annual = self.tree(rec, ANNUAL_COLS, self.open_annual)
        rec.add(f, text='年間' if MOBILE else '年間最多勝')
        f = ttk.Frame(rec)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        self.rank_var = tk.StringVar(value='優勝回数')
        box = Combo(top, textvariable=self.rank_var, values=list(RANKINGS), state='readonly', width=16)
        box.pack(side='left')
        box.bind('<<ComboboxSelected>>', lambda e: self.refresh())
        tf, self.t_ranking = self.tree(f, RANKING_COLS, self.open_selected)
        tf.pack(fill='both', expand=True)
        rec.add(f, text='順位' if MOBILE else 'ランキング')
        f = ttk.Frame(rec)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        self.past_var = tk.StringVar()
        self.past_box = Combo(top, textvariable=self.past_var, state='readonly', width=24)
        self.past_box.pack(side='left')
        self.past_box.bind('<<ComboboxSelected>>', lambda e: self.refresh())
        tf, self.t_past = self.tree(f, PAST_COLS, self.open_selected)
        tf.pack(fill='both', expand=True)
        rec.add(f, text='番付' if MOBILE else '過去の番付')

        f = ttk.Frame(self.nb)
        top = ttk.Frame(f, padding=4)
        top.pack(fill='x')
        ttk.Label(top, text='絞り込み ' if MOBILE else '四股名・よみで絞り込み: ').pack(side='left')
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add('write', lambda *a: self.refresh())
        ttk.Entry(top, textvariable=self.filter_var, width=10 if MOBILE else 16).pack(side='left')
        self.retired_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text='引退力士も表示', variable=self.retired_var,
                        command=self.refresh).pack(side='left', padx=12)
        ttk.Label(top, text='' if MOBILE else '(行をダブルクリックで詳細・編集)').pack(side='left')
        tf, self.t_meikan = self.tree(f, MEIKAN_COLS, self.open_selected, M_MEIKAN)
        if MOBILE:  # 画面が狭いので、よみは詳細の画面だけに出す
            self.t_meikan.configure(displaycolumns=[c for c in self.t_meikan['displaycolumns'] if c != 'yomi'])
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
            self.fill(self.t_makuuchi, [current_row(w, r, top, MOBILE) for r in mk])
        elif tab == 1:
            self.refresh_bouts()
        elif tab == 2:
            self.fill(self.t_juryo, [current_row(w, r, -1, MOBILE) for r in w.active('十両')])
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

        self.fill(self.t_bouts, day_bout_rows(w, day))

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
            self.refresh_era()
            return
        if sub == 3:
            self.refresh_ozeki()
            return
        if sub == 4:
            self.refresh_annual()
            return
        sub = {0: 0, 5: 1, 6: 2}[sub]
        if sub == 0:
            self.fill(self.t_yusho, yusho_rows(w))
        elif sub == 1:
            self.fill(self.t_ranking, ranking_rows(w, self.rank_var.get()))
        else:
            names = [w.basho_name(h['b']) for h in w.history][::-1]
            self.past_box.config(values=names)
            if self.past_var.get() not in names:
                self.past_var.set(names[0] if names else '')
            rows = []
            if names:
                rows = past_rows(w, len(names) - 1 - names.index(self.past_var.get()))
            self.fill(self.t_past, rows)

    def refresh_yokozuna(self):
        self.fill(self.t_yokozuna, yokozuna_rows(self.world))

    def refresh_era(self):
        """横綱の時代: 横綱の人数の内訳と、顔ぶれの移り変わり"""
        text, rows = era_view(self.world, self.era_var.get())
        self.era_text.set(text)
        self.fill(self.t_era, rows)

    def open_era(self, tree):
        """選んだ期間の最初の場所を「過去の番付」で開く"""
        sel = tree.selection()
        if sel and int(sel[0][1:]) < len(self.world.history):  # 終わっていない今場所はまだ載っていない
            self.past_var.set(self.world.basho_name(int(sel[0][1:])))
            self.rec_nb.select(6)

    def refresh_ozeki(self):
        self.fill(self.t_ozeki, ozeki_rows(self.world))

    def open_ozeki(self, tree):
        sel = tree.selection()
        if sel:
            DetailWindow(self, self.world.rikishi[int(sel[0].split(':')[0])])

    def refresh_annual(self):
        self.fill(self.t_annual, annual_rows(self.world))

    def open_annual(self, tree):
        sel = tree.selection()
        if sel:
            DetailWindow(self, self.world.rikishi[int(sel[0].split(':')[1])])

    def refresh_meikan(self):
        self.fill(self.t_meikan, meikan_rows(
            self.world, self.filter_var.get().strip(), self.retired_var.get()))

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
        f, self.t_abil = app.tree(left, ABIL_COLS)
        f.pack(fill='both', expand=True)
        ttk.Button(left, text='編集…', command=self.edit).pack(fill='x', pady=(6, 0))
        right = ttk.Frame(nb, padding=4)
        nb.add(right, text='場所別成績')
        f, self.t_career = app.tree(right, CAREER_COLS, mobile=M_CAREER)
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
        self.head.set(detail_head(w, r))
        App.fill(self.t_abil, abil_rows(r))
        rows = career_rows(w, r, MOBILE)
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
        col, desc = self.h2h_sort
        rows = h2h_rows(w, self.h2h, col, desc)
        App.fill(self.t_h2h, rows)
        for cid, title, *_ in H2H_COLS:
            self.t_h2h.heading(cid, text=title + (('▼' if desc else '▲') if cid == col else ''))
        self.h2h_head.set(h2h_summary(self.h2h)
                          + ('  見出しで並べ替え、選んだ行をもう一度タップで相手の詳細' if MOBILE else
                               '  見出しのクリックで並べ替え、行をダブルクリックで相手の詳細'))
        if sel and self.t_h2h.exists(sel[0]):
            self.t_h2h.selection_set(sel[0])
            self.t_h2h.see(sel[0])
        elif rows:
            self.t_h2h.selection_set(rows[0][0])
        self.show_h2h_bouts()

    def show_h2h_bouts(self):
        """選んだ相手との取組を新しい順に下の表に出す"""
        r, w = self.r, self.app.world
        sel = self.t_h2h.selection()
        if not sel:
            self.h2h_bouts_head.set('相手を選ぶと、その相手との取組を表示します')
            App.fill(self.t_h2h_bouts, [])
            return
        head, rows = h2h_bouts(w, r, w.rikishi[int(sel[0])], self.h2h[int(sel[0])])
        App.fill(self.t_h2h_bouts, rows)
        self.h2h_bouts_head.set(head)

    def show_bouts(self):
        """経歴で選んだ場所の15日間の取組を下の表に出す"""
        r, w = self.r, self.app.world
        sel = self.t_career.selection()
        if not sel:
            self.bouts_head.set('場所を選ぶと、その場所の15日間の取組を表示します')
            App.fill(self.t_bouts, [])
            return
        name, rows = career_bouts(w, r, sel[0])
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
        fields = [('shikona', '四股名', r.shikona), ('yomi', 'よみ (空欄=自動)', r.yomi_text()),
                  ('shusshin', '出身', r.shusshin), ('age', '年齢', round(r.age, 1)),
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
        btns = ttk.Frame(frm)
        btns.grid(row=top + len(ABILS) + 2 if MOBILE else row + 1, column=0, columnspan=5, sticky='e', pady=(12, 0))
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
        self.ok = True
        self.destroy()


def main():
    try:  # 高DPI画面で文字がぼやけないようにする
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()
