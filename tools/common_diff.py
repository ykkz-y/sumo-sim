"""共通ファイル(複製先で手を入れないファイル)が、ひな形と違っていないかを調べる(共通ファイル)

使い方: python tools/common_diff.py [ひな形のフォルダ(既定は ../sim-template)] [--list]
違いがあれば表示して、終了コード 1 で終わる。パッケージ名の違いは読み替える
"""
import difflib
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# {pkg} はパッケージ名
COMMON = [
    'main.py', '.flake8', '.github/workflows/pages.yml',
    '{pkg}/__init__.py', '{pkg}/app.py', '{pkg}/core.py', '{pkg}/db.py', '{pkg}/server.py', '{pkg}/browser.py',
    '{pkg}/web/app.js', '{pkg}/web/browser.js', '{pkg}/web/worker.js', '{pkg}/web/chart.js', '{pkg}/web/style.css',
    'tools/build_site.py', 'tools/harness.py', 'tools/replay_check.py', 'tools/simtest.py', 'tools/longtest.py',
    'tools/common_diff.py', 'tools/check.py',
]


def package(root):
    spec = importlib.util.spec_from_file_location('project_of', os.path.join(root, 'project.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PACKAGE


def read(root, name, pkg):
    path = os.path.join(root, name.format(pkg=pkg))
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as fp:       # 改行の違い(CRLF)はここでそろう
        return fp.read().splitlines()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    args = [a for a in sys.argv[1:] if a != '--list']
    mine = package(ROOT)
    if '--list' in sys.argv:
        print('\n'.join(f.format(pkg=mine) for f in COMMON))
        return 0
    base = os.path.abspath(args[0] if args else os.path.join(ROOT, '..', 'sim-template'))
    theirs = package(base)
    count = 0
    for name in COMMON:
        a, b = read(base, name, theirs), read(ROOT, name, mine)
        if a == b:
            continue
        count += 1
        if a is None or b is None:
            print(f'{name.format(pkg=mine)}: {"ひな形" if a is None else "こちら"}にありません')
            continue
        print('\n'.join(difflib.unified_diff(a, b, 'ひな形/' + name.format(pkg=theirs), name.format(pkg=mine),
                                             lineterm='')))
    print(f'違いのある共通ファイル: {count}' if count else 'OK 共通ファイルはひな形と同じ')
    return 1 if count else 0


if __name__ == '__main__':
    sys.exit(main())
