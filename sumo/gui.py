"""tkinter による画面(PC 版と Android 版)

世界の読み書きと時間を進める処理は、ブラウザで開く版と同じ app.py を通して行う。
時間を進める手順は after で1区切りずつ動かすので、そのあいだも画面は固まらない。
"""
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk

from .app import App
from .core import UserError
from .mobile import (ANDROID, MOBILE, OPEN, ChoicePage, Combo, PickPage, TouchScroll, Window, ask_text, go_back,
                     mobile_scale, setup_style, show_message, touch_tree, wrap_label)
from .model import ABIL_JP, ABILS, STYLES
from .server import SAVE_DIR
from .view import (ABIL_COLS, ANNUAL_COLS, BANZUKE_COLS, BOUTS_COLS, BOUT_COLS, CAREER_COLS, EDIT_FIELDS, ERAS,
                   ERA_COLS, H2H_BOUT_COLS, H2H_COLS, MEIKAN_COLS, M_BANZUKE, M_BOUTS, M_CAREER, M_ERA, M_H2H,
                   M_MEIKAN, M_OZEKI, M_RIK_BOUTS, M_YOKOZUNA, M_YUSHO, OZEKI_COLS, PAST_COLS, RANKINGS, RANKING_COLS,
                   YOKOZUNA_COLS, YUSHO_COLS)

FONT = ('Yu Gothic UI', 10)
# 日本語のフォントの候補(上から順に、見つかったものを使う)。
# 中国語用の字形で表示されるのを避けるため、日本語用であることが明らかな名前を並べる
FONT_CANDIDATES = ['Yu Gothic UI', 'Meiryo UI', 'Meiryo', 'Noto Sans CJK JP', 'Noto Sans JP',
                   'Source Han Sans JP', 'Source Han Sans', 'Droid Sans Japanese', 'IPAexGothic', 'IPAGothic',
                   'TakaoGothic', 'VL Gothic', 'Hiragino Sans', 'MS Gothic']
# 記録のタブの並び(subject.records の sub)
RECORDS = ['yusho', 'yokozuna', 'era', 'ozeki', 'annual', 'ranking', 'past']


def choose_font(root):
    """使える日本語フォントを探して FONT に設定する"""
    global FONT
    families = set(tkfont.families(root))
    for name in FONT_CANDIDATES:
        if name in families:
            FONT = (name, FONT[1])
            return


class Gui(tk.Tk):
    def __init__(self, save_dir=SAVE_DIR):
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
        self.app = App(save_dir, self.start)
        self.info = {}          # いまの世界の status。世界がなければ {'no_world': True}
        self.rik_id = 0         # 取組結果の「力士別」で選んでいる力士
        self.past = -1          # 「過去の番付」で選んでいる場所
        self.era_done = 0       # 終わった場所の数
        self.busy = False
        self.tick_id = None     # 次の区切りの予約
        self.closed = False
        self._build()
        self.protocol('WM_DELETE_WINDOW', self.on_close)
        self.resume()

    # ------------------------------------------------------------ app.py とのやりとり

    def get(self, ep, **q):
        return self.app.get(ep, {k: str(v) for k, v in q.items()})

    def post(self, ep, **body):
        """世界やセーブを操作する。断られたら理由を出して False"""
        try:
            self.app.post(ep, body)
        except UserError as e:
            show_message(self, '大相撲シミュレーター', str(e), error=True)
            return False
        return True

    def resume(self):
        """前に開いていた(いちばん新しい)世界を開く。なければ作る"""
        for f in self.app.saves()['files']:
            if not f.get('broken'):
                try:
                    self.app.post('load', dict(file=f['file']))
                    break
                except UserError:
                    continue
        self.refresh()
        if self.info.get('no_world'):
            self.create(self.free_name())

    def free_name(self):
        used = {f['file'] for f in self.app.saves()['files']}
        n = 1
        while f'world{n}.db' in used:
            n += 1
        return f'world{n}'

    def start(self, work):
        """手順を1区切りずつ動かす(app.py から呼ばれる)"""
        self.set_busy(True)

        def tick():
            try:
                next(work)
            except StopIteration:
                self.job_paused()
                return
            self.show_progress()
            self.tick_id = self.after(1, tick)
        self.tick_id = self.after(1, tick)

    def show_progress(self):
        job = self.app.job
        if job['kind'] == 'advance' and job['total'] > 1:
            unit = '日' if job['total'] == 15 else '場所'
            self.status.set(f'進行中… {job["done"]}/{job["total"]}{unit} ({job["label"]})')
            self.stop_button.pack(**self.stop_pack)

    def job_paused(self):
        """手順が終わったか、質問が出て止まった"""
        job = self.app.job
        if job['question']:
            self.ask(job['question'])
            return
        self.set_busy(False)
        before = self.info
        if job['kind'] == 'create' and not job['error']:
            self.opened()
        else:
            self.refresh()
        now = self.info
        if before.get('finished') and now.get('day') == 0 and now.get('basho') == before.get('basho', -2) + 1:
            self.nb.select(3)  # 番付発表のニュースを見せる
        if job['error']:
            show_message(self, '計算中にエラーが起きました', job['error'], error=True)

    def ask(self, q):
        """大関・横綱の昇進の諮問。答えずにやめると、この区切りの進行を取り消す"""
        if MOBILE:
            choices = [(text, value) for value, text in q['options']] + [('答えずにやめる(進行を取り消す)', None)]
            value = ChoicePage(self, q['text'], q['detail'], choices, back=False).result
        else:
            value = messagebox.askyesnocancel(
                q['text'], q['detail'] + '\n\n(キャンセル: 答えずにやめて、この区切りの進行を取り消す)',
                default='yes' if q['options'][0][0] else 'no', parent=self)
        if self.closed:         # 質問を出したまま閉じられた(確定していない分は on_close で捨てた)
            return
        if value is None:
            self.post('stop')
            self.set_busy(False)
            self.refresh()
        else:
            self.post('answer', id=q['id'], value=value)

    def set_busy(self, busy):
        self.busy = busy
        for b in self.buttons:
            b.config(state='disabled' if busy else 'normal')
        if not busy:
            self.stop_button.pack_forget()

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
        tree.opens = {}
        return frame, tree

    @staticmethod
    def fill(tree, rows):
        """rows は subject.py の表の行。行を開くときの力士は tree.opens に覚えておく"""
        tree.delete(*tree.get_children())
        tree.opens = {}
        for row in rows:
            iid = tree.insert('', 'end', iid=row['id'], values=row['cells'], tags=row['cls'].split())
            tree.opens[iid] = row['open']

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
        self.rik_choices = {}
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
        f, self.t_yusho = self.tree(rec, YUSHO_COLS, self.open_selected, M_YUSHO)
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
        f, self.t_ozeki = self.tree(rec, OZEKI_COLS, self.open_selected, M_OZEKI)
        rec.add(f, text='大関' if MOBILE else '歴代大関')
        f, self.t_annual = self.tree(rec, ANNUAL_COLS, self.open_selected)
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
        self.past_choices = {}
        self.past_box = Combo(top, textvariable=self.past_var, state='readonly', width=24)
        self.past_box.pack(side='left')
        self.past_box.bind('<<ComboboxSelected>>', self.select_past)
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
        m_file.add_command(label='新しい世界を作る…', command=self.new_world)
        m_file.add_command(label='セーブを開く…', command=self.open_save, accelerator='Ctrl+O')
        m_file.add_command(label='いまの状態を別名で残す…', command=self.copy_save, accelerator='Ctrl+S')
        m_file.add_command(label='名前を変える…', command=self.rename_save)
        m_file.add_separator()
        m_file.add_command(label='終了', command=self.on_close)
        menu.add_cascade(label='ファイル', menu=m_file)
        m_rik = tk.Menu(menu, tearoff=0)
        m_rik.add_command(label='力士を追加…', command=self.add_rikishi)
        menu.add_cascade(label='力士', menu=m_rik)
        self.config(menu=menu)
        self.bind('<Control-s>', lambda e: self.copy_save())
        self.bind('<Control-o>', lambda e: self.open_save())

        bar = ttk.Frame(self, padding=6)
        bar.pack(fill='x')
        ttk.Label(bar, textvariable=self.status, font=(FONT[0], 13, 'bold')).pack(side='left')
        self.years = tk.IntVar(value=10)
        b = ttk.Button(bar, text='年進める', command=self.run_years)
        b.pack(side='right')
        self.buttons.append(b)
        ttk.Spinbox(bar, from_=1, to=100, width=4, textvariable=self.years).pack(side='right', padx=(12, 2))
        for text, until in (('1年進める', 'year'), ('場所終了まで', 'basho')):
            b = ttk.Button(bar, text=text, command=lambda u=until: self.advance(u))
            b.pack(side='right', padx=2)
            self.buttons.append(b)
        self.day_button = ttk.Button(bar, command=lambda: self.advance('day'), width=14)
        self.day_button.pack(side='right', padx=2)
        self.buttons.append(self.day_button)
        # まとめて進めている間だけ出す
        self.stop_button = ttk.Button(bar, text='停止', command=lambda: self.post('stop'))
        self.stop_pack = dict(side='right', padx=(2, 12))

    def _build_bar_mobile(self):
        """スマホの上の操作部: 1行目に状況、2行目に進めるボタンとメニュー"""
        label = ttk.Label(self, textvariable=self.status, font=(FONT[0], 12, 'bold'), padding=(8, 6))
        wrap_label(label).pack(fill='x')
        bar = ttk.Frame(self, padding=(4, 0, 4, 6))
        bar.pack(fill='x')
        self.day_button = ttk.Button(bar, command=lambda: self.advance('day'))
        for i, (b, weight) in enumerate((
                (self.day_button, 4), (ttk.Button(bar, text='場所終了まで', command=lambda: self.advance('basho')), 4),
                (ttk.Button(bar, text='1年', command=lambda: self.advance('year')), 2),
                (ttk.Button(bar, text='メニュー', command=self.mobile_menu), 3))):
            b.grid(row=0, column=i, sticky='nsew', padx=2)
            bar.columnconfigure(i, weight=weight, uniform='bar')
            self.buttons.append(b)
        self.stop_button = ttk.Button(self, text='停止', command=lambda: self.post('stop'))
        self.stop_pack = dict(fill='x', padx=6, pady=(0, 6), after=bar)

    def mobile_menu(self):
        cmd = ChoicePage(self, 'メニュー', '', [
            ('何年か進める', self.choose_years), ('セーブを開く', self.open_save),
            ('いまの状態を別名で残す', self.copy_save), ('セーブの名前を変える', self.rename_save),
            ('力士を追加', self.add_rikishi), ('新しい世界を作る', self.new_world), ('終了', self.on_close)]).result
        if cmd:
            cmd()

    def choose_years(self):
        years = ChoicePage(self, '何年進めますか?', '昇進は目安どおり自動で決まります。',
                           [(f'{n}年', n) for n in (3, 5, 10, 20, 50, 100)]).result
        if years:
            self.advance('years', years)

    # ------------------------------------------------------------ 表示更新

    def refresh(self):
        self.info = info = self.get('status')
        name = self.app.saves()['current'] or ''
        self.title('大相撲シミュレーター' + (f' - {name[:-3]}' if name else ''))
        if info.get('no_world'):
            self.status.set('世界がありません')
            return
        self.status.set(info['headline'])
        self.day_button.config(text=info['next'])
        tab = self.nb.index('current')
        if tab in (0, 2):
            tree, div = (self.t_makuuchi, '幕内') if tab == 0 else (self.t_juryo, '十両')
            self.fill(tree, self.get('banzuke', div=div, mobile=int(MOBILE))['rows'])
        elif tab == 1:
            self.refresh_bouts()
        elif tab == 3:
            self.news.config(state='normal')
            self.news.delete('1.0', 'end')
            self.news.insert('1.0', '\n'.join(self.get('news')['news']))
            self.news.config(state='disabled')
        elif tab == 4:
            self.refresh_records()
        else:
            self.refresh_meikan()

    def refresh_bouts(self):
        by_rikishi = self.bout_mode.get() == 'rikishi'
        picked = self.day_var.get()
        d = self.get('bouts', mode=self.bout_mode.get(), rikishi=self.rik_id,
                     day=picked[:-2] if picked.endswith('日目') else 0)
        self.rik_id = d['rikishi']
        self.day_box.config(values=[f'{n}日目' for n in range(1, d['days'] + 1)])
        self.day_var.set(f'{d["day"]}日目' if d['day'] else '')
        self.rik_choices = {text: rid for rid, text in d['choices']}
        self.rik_box.config(values=list(self.rik_choices))
        self.rik_var.set(next(text for rid, text in d['choices'] if rid == self.rik_id))
        self.bouts_day_frame.pack_forget()
        self.bouts_rik_frame.pack_forget()
        (self.bouts_rik_frame if by_rikishi else self.bouts_day_frame).pack(fill='both', expand=True)
        self.fill(self.t_rik_bouts if by_rikishi else self.t_bouts, d['rows'])

    def select_rikishi_bouts(self, _event=None):
        self.rik_id = self.rik_choices.get(self.rik_var.get(), 0)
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
        sub = RECORDS[self.rec_nb.index('current')]
        d = self.get('records', sub=sub, era=self.era_var.get(), ranking=self.rank_var.get(), past=self.past)
        if sub == 'era':
            self.era_text.set(d['text'])
            self.era_done = d['done']
        elif sub == 'past':
            self.past_choices = {text: b for b, text in d['choices']}
            self.past_box.config(values=list(self.past_choices))
            self.past_var.set(next((text for b, text in d['choices'] if b == d['past']), ''))
        self.fill(getattr(self, f't_{sub}'), d['rows'])

    def select_past(self, _event=None):
        self.past = self.past_choices.get(self.past_var.get(), -1)
        self.refresh()

    def open_era(self, tree):
        """選んだ期間の最初の場所を「過去の番付」で開く"""
        sel = tree.selection()
        if sel and int(sel[0][1:]) < self.era_done:  # 終わっていない今場所はまだ載っていない
            self.past = int(sel[0][1:])
            self.rec_nb.select(RECORDS.index('past'))

    def refresh_meikan(self):
        self.fill(self.t_meikan, self.get('meikan', filter=self.filter_var.get(),
                                          retired=int(self.retired_var.get()))['rows'])

    # ------------------------------------------------------------ 進行

    def advance(self, until, years=1):
        if not self.busy:
            self.post('advance', until=until, years=years)

    def run_years(self):
        try:
            years = self.years.get()
        except tk.TclError:
            return
        self.advance('years', max(1, min(100, years)))

    # ------------------------------------------------------------ 力士の詳細・追加

    def open_selected(self, tree):
        sel = tree.selection()
        if sel and tree.opens.get(sel[0]) is not None:
            DetailWindow(self, tree.opens[sel[0]])

    def add_rikishi(self):
        try:
            form = self.get('add_form')
        except UserError as e:
            show_message(self, '力士を追加', str(e))
            return
        if EditDialog(self, form, lambda values: self.app.post('add', dict(values=values))).ok:
            self.refresh()

    # ------------------------------------------------------------ セーブ

    def new_world(self):
        name = ask_text(self, '新しい世界を作る', 'セーブの名前', self.free_name())
        if name is not None:
            self.create(name)

    def create(self, name):
        if self.post('new', name=name, seed=''):
            self.status.set('力士を作っています…')

    def opened(self):
        """開くセーブが替わった後の画面の更新"""
        for w in self.winfo_children():
            if isinstance(w, DetailWindow):
                w.destroy()
        self.info, self.rik_id, self.past = {}, 0, -1
        self.day_var.set('')
        self.refresh()

    def open_save(self):
        files = {f'{f["file"][:-3]}  {f["label"]}': f['file']
                 for f in self.app.saves()['files'] if not f.get('broken')}
        if not files:
            show_message(self, 'セーブを開く', 'セーブがまだありません。')
            return
        picked = PickPage(self, 'セーブを開く', list(files)).result
        if picked and self.post('load', file=files[picked]):
            self.opened()

    def copy_save(self):
        current = self.app.saves()['current']
        if not current:
            return
        name = ask_text(self, 'いまの状態を別名で残す', '残すセーブの名前', f'{current[:-3]}_控え')
        if name is not None and self.post('copy', name=name):
            show_message(self, '残しました', f'save フォルダの {name.strip()} に残しました。')

    def rename_save(self):
        current = self.app.saves()['current']
        if not current:
            return
        name = ask_text(self, 'セーブの名前を変える', '新しい名前', current[:-3])
        if name is not None and name.strip() != current[:-3] and self.post('rename', file=current, name=name):
            self.refresh()

    def on_close(self):
        if self.busy:
            self.post('stop')
            self.after_cancel(self.tick_id)
        self.app.close()        # 確定していない分は捨てる
        self.closed = True
        self.destroy()


class DetailWindow(Window):
    def __init__(self, app, rid):
        super().__init__(app)
        self.app, self.rid = app, rid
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
        app = self.app
        d = app.get('rikishi', id=self.rid, mobile=int(MOBILE))
        self.title(d['name'])
        self.head.set(d['head'])
        self.h2h_note = d['h2hHead']
        app.fill(self.t_abil, d['abil'])
        app.fill(self.t_career, d['career'])
        if d['career']:  # 最新の場所の取組を表示しておく
            self.t_career.selection_set(d['career'][0]['id'])
        self.show_bouts()
        self.show_h2h()

    def sort_h2h(self, col):
        """見出しのクリックで並べ替える。同じ列をもう一度押すと逆順"""
        cur, desc = self.h2h_sort
        self.h2h_sort = (col, not desc if col == cur else col not in ('name', 'rank', 'best'))
        self.show_h2h()

    def show_h2h(self):
        """力士ごとの対戦成績の表。選択中の相手は並べ替えても保つ"""
        sel = self.t_h2h.selection()
        col, desc = self.h2h_sort
        rows = self.app.get('h2h', id=self.rid, col=col, desc=int(desc))['rows']
        self.app.fill(self.t_h2h, rows)
        for cid, title, *_ in H2H_COLS:
            self.t_h2h.heading(cid, text=title + (('▼' if desc else '▲') if cid == col else ''))
        self.h2h_head.set(self.h2h_note
                          + ('  見出しで並べ替え、選んだ行をもう一度タップで相手の詳細' if MOBILE else
                             '  見出しのクリックで並べ替え、行をダブルクリックで相手の詳細'))
        if sel and self.t_h2h.exists(sel[0]):
            self.t_h2h.selection_set(sel[0])
            self.t_h2h.see(sel[0])
        elif rows:
            self.t_h2h.selection_set(rows[0]['id'])
        self.show_h2h_bouts()

    def show_h2h_bouts(self):
        """選んだ相手との取組を新しい順に下の表に出す"""
        sel = self.t_h2h.selection()
        if not sel:
            self.h2h_bouts_head.set('相手を選ぶと、その相手との取組を表示します')
            self.app.fill(self.t_h2h_bouts, [])
            return
        d = self.app.get('h2h_bouts', id=self.rid, oid=sel[0])
        self.app.fill(self.t_h2h_bouts, d['rows'])
        self.h2h_bouts_head.set(d['head'])

    def show_bouts(self):
        """経歴で選んだ場所の15日間の取組を下の表に出す"""
        sel = self.t_career.selection()
        if not sel:
            self.bouts_head.set('場所を選ぶと、その場所の15日間の取組を表示します')
            self.app.fill(self.t_bouts, [])
            return
        d = self.app.get('career_bouts', id=self.rid, key=sel[0])
        self.bouts_head.set(d['head'] + (f'(行を{OPEN}で相手の詳細)' if d['rows'] else ''))
        self.app.fill(self.t_bouts, d['rows'])

    def edit(self):
        def submit(values):
            self.app.app.post('edit', dict(id=self.rid, values=values))
        if EditDialog(self, self.app.get('edit_form', id=self.rid), submit).ok:
            self.show()
            self.app.refresh()


class EditDialog(Window):
    """力士の編集と追加。OK で submit(入力した値) を呼び、断られなければ self.ok が True になる。"""

    def __init__(self, parent, form, submit):
        super().__init__(parent)
        self.submit, self.ok = submit, False
        self.title(form['title'])
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=12)
        frm.pack()
        self.vars = {}
        values = form['values']
        fields = [(key, label, values[key]) for key, label in EDIT_FIELDS]
        for i, (key, label, value) in enumerate(fields):
            ttk.Label(frm, text=label).grid(row=i, column=0, sticky='w', pady=2)
            self.vars[key] = tk.StringVar(value=value)
            ttk.Entry(frm, textvariable=self.vars[key], width=14).grid(row=i, column=1, sticky='w', padx=6)
        row = len(fields)
        ttk.Label(frm, text='型').grid(row=row, column=0, sticky='w', pady=2)
        self.vars['style'] = tk.StringVar(value=values['style'])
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
            for col in (3, 4):
                v = self.vars[f'{col}{k}'] = tk.StringVar(value=values[f'{col}{k}'])
                ttk.Spinbox(frm, from_=1, to=100, textvariable=v, width=5).grid(
                    row=i, column=left + col - 2, padx=3, pady=1 if MOBILE else 0)
        ttk.Label(frm, text='※「現在」は場所ごとに「素質」へ向かって成長し、\n   全盛期の3年後から衰えます。',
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
        try:
            self.submit({k: var.get() for k, var in self.vars.items()})
        except UserError as e:
            show_message(self, '入力エラー', str(e), error=True)
            return
        self.ok = True
        self.destroy()


def main():
    try:  # 高DPI画面で文字がぼやけないようにする
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    Gui().mainloop()
