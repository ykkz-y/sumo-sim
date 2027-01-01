"""スマホ(Android の Pydroid 3)向けの画面部品。

MOBILE が False(PC)のときは、どの部品も普通の tkinter のものになる。
PC でスマホ表示を試すには、環境変数 SUMO_MOBILE に倍率(1 など)を入れて起動する。
"""
import os
import sys
import time
import tkinter as tk
import tkinter.font  # noqa: F401
from tkinter import messagebox, simpledialog, ttk

# Android(Pydroid 3)で動いているか
ANDROID = hasattr(sys, 'getandroidapilevel') or 'ANDROID_ROOT' in os.environ
MOBILE = ANDROID or bool(os.environ.get('SUMO_MOBILE'))
# スマホの画面の短い辺を、この幅とみなして表示する。小さくすると文字やボタンが大きくなる
MOBILE_WIDTH = 420
ROW_HEIGHT = 36      # 表の1行の高さ
DRAG_START = 8       # 指がこれ以上動いたら、タップではなくスクロールとみなす
OPEN = 'タップ' if MOBILE else 'ダブルクリック'


def mobile_scale(root):
    """画面の倍率(1 = 96dpi)"""
    if ANDROID:
        return min(root.winfo_screenwidth(), root.winfo_screenheight()) / MOBILE_WIDTH
    return float(os.environ['SUMO_MOBILE'])


def setup_style(root, font, scale):
    """指で押しやすい大きさにする"""
    def px(n):
        return int(n * scale)
    for name in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont', 'TkCaptionFont'):
        tk.font.nametofont(name, root).configure(family=font[0], size=font[1])
    style = ttk.Style(root)
    style.theme_use('clam')  # 部品の大きさを変えられるテーマ
    style.configure('.', font=font)
    root.configure(background=style.lookup('TFrame', 'background'))
    style.configure('Treeview', rowheight=px(ROW_HEIGHT))
    style.configure('Treeview.Heading', padding=(px(2), px(6)))
    style.configure('TButton', padding=(px(4), px(8)), width=0)
    style.configure('TNotebook.Tab', padding=(px(9), px(8)))
    style.map('TNotebook.Tab', padding=[('selected', (px(9), px(8)))], expand=[('selected', (0, 0, 0, 0))])
    for name in ('TCheckbutton', 'TRadiobutton'):
        style.configure(name, padding=(px(2), px(8)), indicatorsize=px(16))
    style.configure('TEntry', padding=px(5))
    style.configure('TSpinbox', padding=px(5), arrowsize=px(16))
    for name in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
        style.configure(name, arrowsize=px(8), gripcount=0)


class TouchScroll:
    """指でなぞるスクロール(はじくと少し流れる)と、タップの判定。対象は Treeview か Text"""

    def __init__(self, widget, scale, on_tap=None):
        self.w, self.scale, self.on_tap = widget, scale, on_tap
        self.is_tree = isinstance(widget, ttk.Treeview)
        self.axis = self.job = self.start = None
        # 'break' で元の動作(押した瞬間の選択や、なぞっての文字選択)を止める
        for seq, fn in (('<ButtonPress-1>', self.press), ('<B1-Motion>', self.move),
                        ('<ButtonRelease-1>', self.release)):
            widget.bind(seq, fn)
        for seq in ('<Double-1>', '<Triple-1>'):
            widget.bind(seq, self.press)
        widget.bind('<Destroy>', lambda e: self.stop())

    def stop(self):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
            return True
        return False

    def press(self, e):
        self.caught = self.stop()  # 流れている途中で触れたら止めるだけにする
        self.start = self.last = (e.x, e.y)
        self.axis, self.speed, self.time = None, 0.0, time.time()
        if self.is_tree:
            self.pos = {'x': self.w.xview()[0], 'y': self.w.yview()[0]}
        return 'break'

    def move(self, e):
        if self.start is None:
            return 'break'
        if self.axis is None:
            dx, dy = abs(e.x - self.start[0]), abs(e.y - self.start[1])
            if max(dx, dy) < DRAG_START * self.scale:
                return 'break'
            self.axis = 'x' if dx > dy and self.is_tree else 'y'
            self.last = (e.x, e.y)
        d = self.last[0] - e.x if self.axis == 'x' else self.last[1] - e.y
        now = time.time()
        self.speed = 0.6 * self.speed + 0.4 * d / max(now - self.time, 0.005)
        self.last, self.time = (e.x, e.y), now
        self.scroll(d)
        return 'break'

    def release(self, e):
        if self.start is None:
            return 'break'
        self.start = None
        if self.axis:
            if time.time() - self.time < 0.1:
                self.glide()
        elif self.on_tap and not self.caught:
            self.on_tap(e)
        return 'break'

    def glide(self):
        self.job = None
        if abs(self.speed) < 40 * self.scale:
            return
        self.scroll(self.speed * 0.016)
        self.speed *= 0.94
        self.job = self.w.after(16, self.glide)

    def scroll(self, d):
        """d ピクセル動かす"""
        if not self.is_tree:
            if round(d):
                self.w.yview_scroll(round(d), 'pixels')
            return
        w = self.w
        if self.axis == 'x':
            cols = w['displaycolumns']
            cols = w['columns'] if cols[0] == '#all' else cols
            total, view, go = sum(w.column(c, 'width') for c in cols), w.xview(), w.xview_moveto
        else:
            total, view, go = len(w.get_children()) * ROW_HEIGHT * self.scale, w.yview(), w.yview_moveto
        if total:
            limit = max(0.0, 1 - (view[1] - view[0]))
            self.pos[self.axis] = min(limit, max(0.0, self.pos[self.axis] + d / total))
            go(self.pos[self.axis])


def touch_tree(tree, scale, on_open, select_first=False):
    """表をタップで操作できるようにする。
    タップで行を開く。select_first なら1回目で選び、選んだ行をもう一度タップすると開く"""
    def tap(e):
        region = tree.identify_region(e.x, e.y)
        if region in ('heading', 'separator'):
            cmd = str(tree.heading(tree.identify_column(e.x), 'command'))
            if cmd:
                tree.tk.call(cmd)
            return
        row = tree.identify_row(e.y)
        if not row:
            return
        tree.tap_x = e.x  # どの列を押したかを on_open で使う
        again = row in tree.selection()
        tree.selection_set(row)
        if on_open and (again or not select_first):
            on_open(tree)
    TouchScroll(tree, scale, tap)


class Window(tk.Frame if MOBILE else tk.Toplevel):
    """子画面。PC では別ウィンドウ、スマホでは画面全体をおおうページ(「戻る」で閉じる)"""

    def __init__(self, parent, back=True):
        if not MOBILE:
            super().__init__(parent)
            return
        root = parent.winfo_toplevel()
        super().__init__(root, background=ttk.Style(root).lookup('TFrame', 'background'))
        self.back = back
        bar = ttk.Frame(self, padding=4)
        bar.pack(fill='x')
        if back:
            ttk.Button(bar, text='← 戻る', command=self.destroy).pack(side='left')
        self._title = tk.StringVar(self)
        family = tk.font.nametofont('TkDefaultFont', root).actual('family')
        ttk.Label(bar, textvariable=self._title, font=(family, 12, 'bold'), padding=8).pack(side='left')
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.focus_set()

    if MOBILE:
        def title(self, text):
            self._title.set(text)

        def _ignore(self, *args):
            """ウィンドウ用の指定は、全画面のページでは意味がないので無視する"""
        geometry = resizable = transient = grab_set = _ignore


def go_back(root):
    """一番手前のページを閉じる(端末の戻るキー用)"""
    pages = [w for w in root.winfo_children() if isinstance(w, Window)]
    if pages and pages[-1].back:
        pages[-1].destroy()


def wrap_label(label):
    """幅に合わせて折り返す"""
    label.bind('<Configure>', lambda e: label.configure(wraplength=max(50, e.width - 16)))
    return label


class ChoicePage(Window):
    """大きなボタンを縦に並べた画面。choices は [(表示, 値)]。選んだ値が self.result に入る"""

    def __init__(self, parent, title, message, choices, back=True):
        super().__init__(parent, back)
        self.title(title)
        self.result = None
        if message:
            wrap_label(ttk.Label(self, text=message, padding=12, justify='left')).pack(fill='x')
        for text, value in choices:
            ttk.Button(self, text=text, command=lambda v=value: self.choose(v)).pack(fill='x', padx=16, pady=6)
        self.wait_window()

    def choose(self, value):
        self.result = value
        self.destroy()


class PickPage(Window):
    """一覧から1つ選ぶ画面"""

    def __init__(self, parent, title, values, current=None):
        super().__init__(parent)
        self.title(title)
        self.result = None
        scale = self.winfo_fpixels('1i') / 96
        sb = ttk.Scrollbar(self, orient='vertical')
        tree = ttk.Treeview(self, columns=('v',), show='', selectmode='browse', yscrollcommand=sb.set)
        sb.configure(command=tree.yview)
        sb.pack(side='right', fill='y')
        tree.pack(side='left', fill='both', expand=True)
        for i, v in enumerate(values):
            tree.insert('', 'end', iid=str(i), values=(v,))
        if not MOBILE:
            tree.column('v', width=int(460 * scale))
            self.transient(parent)
            self.grab_set()
        if current in values:
            row = str(values.index(current))
            tree.selection_set(row)
            self.update_idletasks()
            tree.see(row)

        def choose(_tree):
            self.result = values[int(tree.selection()[0])]
            self.destroy()
        touch_tree(tree, scale, choose)
        self.wait_window()


class Picker(ttk.Button):
    """スマホ用のコンボボックス。押すと一覧の画面が開く"""

    def __init__(self, parent, textvariable, values=(), state=None, width=None, height=None):
        super().__init__(parent, textvariable=textvariable, command=self.pick)
        self.var, self.values = textvariable, list(values)

    def config(self, values):
        self.values = list(values)

    def pick(self):
        if self.values:
            value = PickPage(self, '選んでください', self.values, self.var.get()).result
            if value is not None:
                self.var.set(value)
                self.event_generate('<<ComboboxSelected>>')


Combo = Picker if MOBILE else ttk.Combobox


def show_message(parent, title, message, error=False):
    if not MOBILE:
        (messagebox.showerror if error else messagebox.showinfo)(title, message, parent=parent)
        return
    ChoicePage(parent, title, message, [('OK', True)])


class TextPage(Window):
    """1行の文字を入れる画面。OK なら self.result に入る"""

    def __init__(self, parent, title, message, value=''):
        super().__init__(parent)
        self.title(title)
        self.result = None
        wrap_label(ttk.Label(self, text=message, padding=12, justify='left')).pack(fill='x')
        var = tk.StringVar(self, value)
        entry = ttk.Entry(self, textvariable=var)
        entry.pack(fill='x', padx=16)

        def ok(_event=None):
            self.result = var.get()
            self.destroy()
        entry.bind('<Return>', ok)
        ttk.Button(self, text='OK', command=ok).pack(fill='x', padx=16, pady=12)
        entry.focus_set()
        self.wait_window()


def ask_text(parent, title, message, value=''):
    """文字を入れてもらう。やめたら None"""
    if not MOBILE:
        return simpledialog.askstring(title, message, initialvalue=value, parent=parent)
    return TextPage(parent, title, message, value).result
