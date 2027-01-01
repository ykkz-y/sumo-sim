"""同じシードなら同じ結果になり、途中でセーブを開き直しても変わらないことを確かめる(共通ファイル)

使い方: python tools/replay_check.py [シード]
比べる内容は checks.py に書く
"""
import os
import sys
import tempfile

import harness

import checks


def run(folder, seed, reopen):
    app = harness.new_world(folder, seed, checks.OPTIONS)
    answer = checks.answerer()
    for until, years in checks.STEPS:
        if reopen:
            app.close()
            app = harness.App(folder, harness.drain)
            app.post('load', dict(file='world.db'))
        harness.advance(app, until, years, answer)
    names = [r[0] for r in app.w.con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    rows = {t: sorted((tuple(r) for r in app.w.con.execute(f'SELECT * FROM {t}')), key=repr)
            for t in names if t not in checks.SKIP_TABLES}
    app.close()
    return rows


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    with tempfile.TemporaryDirectory() as d:
        a = run(os.path.join(d, 'a'), seed, False)
        b = run(os.path.join(d, 'b'), seed, True)
    different = [t for t in a if a[t] != b[t]]
    assert not different, f'結果が一致しない: {different}'
    print('OK 開き直しても同じ結果')


if __name__ == '__main__':
    main()
