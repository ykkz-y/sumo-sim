"""app.py と題材側の間でやり取りするもの(共通ファイル)"""
import collections


class UserError(Exception):
    """画面にそのまま見せるエラー"""


# 進み具合。create と advance の手順は、区切りごとにこれを返す
Progress = collections.namedtuple('Progress', 'done total label')

# 利用者への質問。advance の手順が `answer = yield Ask(...)` の形で返す。
# options は (答えの値, ボタンの文字) の並び。値は JSON にできるもの
Ask = collections.namedtuple('Ask', 'text options detail default', defaults=('', None))
