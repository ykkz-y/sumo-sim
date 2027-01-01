"""長い年数を回して、指標の移り変わりを見る(共通ファイル)

使い方: python tools/longtest.py [年数] [世界の数] [最初のシード]
指標は checks.py に書く
"""
import statistics
import sys

import simtest


def main():
    years, n, first = (int(a) for a in sys.argv[1:] + ['40', '4', '1'][len(sys.argv) - 1:])
    res = simtest.worlds(n, years, first)
    print(f'{years}年 × {n}  1世界 {statistics.fmean(r["sec"] for r in res):.1f}秒  {res[0]["mb"]:.1f}MB')
    keys = list(res[0]['rows'][0])
    print('年   ' + ''.join(f'{k:>10}' for k in keys))
    step = max(1, years // 8)
    for i in range(0, years, step):
        rows = [r['rows'][j] for r in res for j in range(i, min(years, i + step))]
        print(f'{i + 1:3}〜' + ''.join(f'{statistics.fmean(row[k] for row in rows):10.3f}' for k in keys))


if __name__ == '__main__':
    main()
