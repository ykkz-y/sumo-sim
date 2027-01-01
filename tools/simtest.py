"""画面なしでいくつもの世界を回し、整合性を確かめて、指標を目安と比べる(共通ファイル)

使い方: python tools/simtest.py [世界の数] [年数] [最初のシード]
世界は CPU の数に合わせて並列に計算する。確かめる内容と指標は checks.py に書く
"""
import concurrent.futures
import os
import statistics
import sys
import tempfile
import time

import harness

import checks


def run(args):
    """1つの世界を years 年回して、年ごとの指標を返す"""
    seed, years = args
    start = time.time()
    with tempfile.TemporaryDirectory() as d:
        app = harness.new_world(d, seed, {})
        answer = checks.answerer()
        rows = []
        for _ in range(years):
            harness.advance(app, *checks.YEAR, answer)
            checks.check(app.w)
            rows.append(checks.measure(app.w))
        app.close()
        size = os.path.getsize(os.path.join(d, 'world.db')) / 1e6
    return dict(rows=rows, sec=time.time() - start, mb=size)


def worlds(n, years, first):
    """n 個の世界を並列に回す"""
    with concurrent.futures.ProcessPoolExecutor(min(n, max(1, (os.cpu_count() or 2) // 2))) as ex:
        return list(ex.map(run, [(s, years) for s in range(first, first + n)]))


def main():
    n, years, first = (int(a) for a in sys.argv[1:] + ['8', '3', '1'][len(sys.argv) - 1:])
    res = worlds(n, years, first)
    print(f'{years}年 × {n}  1世界 {statistics.fmean(r["sec"] for r in res):.1f}秒  {res[0]["mb"]:.1f}MB')
    print(f'{"指標":10}{"結果":>10}{"目安":>10}')
    for k in res[0]['rows'][0]:
        v = statistics.fmean(row[k] for r in res for row in r['rows'])
        print(f'{k:10}{v:10.3f}{checks.REAL.get(k, float("nan")):10.3f}')


if __name__ == '__main__':
    main()
