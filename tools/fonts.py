"""使えるフォントを一覧表示する(スマホで日本語の字形になるフォントを探すため)。

それぞれのフォントで「骨 直 角 海 写 遊 歩」を表示する。
これらは日本と中国で字形が違う字なので、日本語らしく見えるフォントの名前を確かめられる。
Pydroid 3 ではこのファイルを開いて実行する。
"""
import tkinter as tk
import tkinter.font as tkfont

SAMPLE = '骨 直 角 海 写 遊 歩 横綱'


def main():
    root = tk.Tk()
    root.title('フォント一覧')
    text = tk.Text(root, wrap='none')
    bar = tk.Scrollbar(root, command=text.yview)
    text.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    text.pack(fill='both', expand=True)
    families = sorted(set(tkfont.families(root)))
    text.insert('end', f'既定のフォント: {tkfont.nametofont("TkDefaultFont").actual()}\n')
    text.insert('end', f'フォント数: {len(families)}\n\n')
    for i, name in enumerate(families):
        tag = f'f{i}'
        text.tag_configure(tag, font=(name, 14))
        text.insert('end', f'{name}\n')
        text.insert('end', f'    {SAMPLE}\n', tag)
    text.configure(state='disabled')
    root.mainloop()


if __name__ == '__main__':
    main()
