"""全部の検証を1回で行う(共通ファイル)。1つでも失敗したら、終了コード 1 で終わる

使い方: python tools/check.py
flake8(pip install flake8)と Node.js 22 以降が要る
checks.py で次を指定できる(省略できる)
  LINT_IGNORE  flake8 で見逃す指摘の種類(.flake8 の指定は、これで置き換わる)
  QUICK        simtest.py で回す (世界の数, 年数)。既定は (2, 2)
"""
import glob
import subprocess
import sys

import harness
import project

import checks

sys.stdout.reconfigure(encoding='utf-8')


def commands():
    py = sys.executable
    ignore = getattr(checks, 'LINT_IGNORE', None)
    yield [py, '-m', 'flake8', '.', *([f'--extend-ignore={ignore}'] if ignore else [])]
    for path in sorted(glob.glob(f'{project.PACKAGE}/web/*.js', root_dir=harness.ROOT)):
        yield ['node', '--check', path]
    yield [py, 'tools/replay_check.py']
    worlds, years = getattr(checks, 'QUICK', (2, 2))
    yield [py, 'tools/simtest.py', str(worlds), str(years), '1']


def main():
    failed = []
    for cmd in commands():
        name = ' '.join(['python' if cmd[0] == sys.executable else cmd[0], *cmd[1:]])
        print(f'== {name}', flush=True)
        if subprocess.run(cmd, cwd=harness.ROOT).returncode:
            failed.append(name)
    print('失敗: ' + ', '.join(failed) if failed else 'OK すべて通りました')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
