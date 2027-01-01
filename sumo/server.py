"""手元で動く小さな Web サーバー(標準ライブラリのみ。共通ファイル)

時間を進める計算は別スレッドで行う。そのあいだも画面からデータを読めるよう、ロックは区切り単位で取る。
"""
import http.server
import json
import os
import threading
import time
import traceback
import urllib.parse
import webbrowser

from . import info
from .app import App, UserError

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, 'web')
SAVE_DIR = os.path.join(os.path.dirname(HERE), 'save')
# Windows とそれ以外を同じ手元から使っても番号が重ならないように分けている
PORT = info.PORT if os.name == 'nt' or not info.PORT else info.PORT + 20000
TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css'}


def in_thread(work):
    """手順を、裏のスレッドで最後まで動かす"""
    def run():
        for _ in work:
            time.sleep(.001)    # ロックを画面の読み出しに譲る
    threading.Thread(target=run, daemon=True).start()


class Handler(http.server.BaseHTTPRequestHandler):
    app = None

    def log_message(self, fmt, *args):
        pass

    def reply(self, code, body, ctype='application/json'):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)

    def allowed(self):
        """この画面からの要求だけを受け付ける(ほかのサイトのページから操作・閲覧されないように)"""
        port = self.server.server_port
        hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}
        origin = self.headers.get('Origin')
        return (self.headers.get('Host', '').lower() in hosts
                and (origin is None or origin.lower() in {f'http://{h}' for h in hosts}))

    def call(self, fn, *args):
        try:
            self.reply(200, fn(*args))
        except UserError as e:
            self.reply(400, dict(error=str(e)))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.reply(500, dict(error=f'{type(e).__name__}: {e}'))

    def do_GET(self):
        if not self.allowed():
            return self.reply(403, dict(error='この画面以外からの操作は受け付けません'))
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith('/api/'):
            return self.call(self.app.get, u.path[5:], dict(urllib.parse.parse_qsl(u.query)))
        name = u.path.lstrip('/') or 'index.html'
        if name not in os.listdir(WEB):
            return self.reply(404, b'not found', 'text/plain')
        with open(os.path.join(WEB, name), 'rb') as f:
            self.reply(200, f.read(), TYPES.get(os.path.splitext(name)[1], 'application/octet-stream'))

    def do_POST(self):
        ctype = self.headers.get('Content-Type', '').split(';')[0].strip().lower()
        if not self.allowed() or ctype != 'application/json':
            self.close_connection = True    # 本文を読まずに断る
            return self.reply(403, dict(error='この画面以外からの操作は受け付けません'))
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        self.call(lambda: self.app.post(urllib.parse.urlparse(self.path).path[5:], json.loads(body or b'{}')))


def main():
    app = Handler.app = App(SAVE_DIR, in_thread)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    url = f'http://127.0.0.1:{srv.server_port}/'
    print(f'{info.TITLE}: {url}  (終了は Ctrl+C)', flush=True)
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if app.job:
            app.job['stop'] = True
        with app.lock:
            app.close()
