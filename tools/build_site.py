"""ブラウザ版のページを組み立てる(GitHub Pages に置くもの。共通ファイル)

使い方: python tools/build_site.py [出力先のフォルダ] [--serve]
--serve を付けると、できたページを手元で開けるようにする
"""
import functools
import hashlib
import http.server
import importlib
import json
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import project  # noqa: E402

SRC = os.path.join(ROOT, project.PACKAGE)
WEB = os.path.join(SRC, 'web')
SKIP = {'server.py'}        # ブラウザ版では使わない


def sources():
    """app.zip に入れる Python のファイル(パッケージの中の相対パス)"""
    out = []
    for d, dirs, files in os.walk(SRC):
        dirs[:] = [x for x in dirs if x not in ('__pycache__', 'web')]
        out += [os.path.relpath(os.path.join(d, f), SRC) for f in files if f.endswith('.py') and f not in SKIP]
    return sorted(out)


def build(out):
    if os.path.exists(out):
        if not os.path.exists(os.path.join(out, 'app.zip')) and os.listdir(out):
            sys.exit(f'{out} は、このスクリプトで作ったフォルダではないので上書きしません')
        shutil.rmtree(out)
    shutil.copytree(WEB, out)
    with zipfile.ZipFile(os.path.join(out, 'app.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sources():
            z.write(os.path.join(SRC, f), f'{project.PACKAGE}/{f}'.replace(os.sep, '/'))
    info = importlib.import_module(f'{project.PACKAGE}.info')
    with open(os.path.join(out, 'boot.json'), 'w', encoding='utf-8') as fp:
        json.dump(dict(package=project.PACKAGE, slug=info.SLUG), fp)
    # 更新の直後に新旧のファイルが混ざらないよう、中身から決まる印を URL に付ける
    h = hashlib.sha256()
    for path in [os.path.join(SRC, f) for f in sources()] + [os.path.join(WEB, f) for f in sorted(os.listdir(WEB))]:
        with open(path, 'rb') as fp:
            h.update(fp.read())
    v = '?v=' + h.hexdigest()[:10]
    page = os.path.join(out, 'index.html')
    with open(page, encoding='utf-8') as fp:
        s = fp.read()
    first = '<script src="chart.js">'
    assert first in s
    s = s.replace(first, '<script src="browser.js"></script>\n' + first)
    s = re.sub(r'((?:src|href)="[\w.-]+\.(?:js|css))"', rf'\1{v}"', s)
    with open(page, 'w', encoding='utf-8', newline='\n') as fp:
        fp.write(s)


def main():
    args = [a for a in sys.argv[1:] if a != '--serve']
    out = os.path.abspath(args[0] if args else os.path.join(ROOT, '_site'))
    build(out)
    print('できました:', out)
    if '--serve' in sys.argv:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=out)
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)       # 空いている番号を使う
        print(f'http://127.0.0.1:{srv.server_port}/  (終了は Ctrl+C)', flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
