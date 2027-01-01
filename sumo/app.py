"""画面からの要求を受けて、世界を開き、時間を進め、セーブを扱う(共通ファイル)

手元用のサーバー(server.py)、ブラウザ版(browser.py)、そのほかの画面から使う。HTTP や画面の部品には依存しない。
世界作成と進行は区切りごとに分けた手順(ジェネレーター)で、進め方は呼ぶ側が start で決める。
保存の確定(commit)はここで行う。題材の手順は、進行の中では commit しない。
"""
import itertools
import os
import shutil
import sqlite3
import threading
import time
import traceback

from . import db, info, subject
from .core import Ask, UserError

EXTS = ('', '-wal', '-shm')
NEW = '.new'            # 作っている途中の世界のファイル名の末尾。できあがってから名前を変える


def remove_db(path):
    for ext in EXTS + ('-journal',):
        if os.path.exists(path + ext):
            os.remove(path + ext)


class App:
    def __init__(self, save_dir, start):
        """start には、手順(ジェネレーター)を受け取る関数を入れる。区切りごとに止まるので、最後まで next を呼ぶ"""
        self.start = start
        self.lock = threading.RLock()
        self.dir = save_dir
        self.w = None
        self.job = None
        self.pending = None     # 答えを待っている手順
        self.asked = itertools.count(1)
        os.makedirs(save_dir, exist_ok=True)

    # ---- セーブ ----
    def path(self, name, new=False):
        name = (name or '').strip()
        if not name or name.startswith('.') or any(c in name for c in '\\/:*?"<>|'):
            raise UserError('セーブの名前が正しくありません(\\ / : * ? " < > | は使えません)')
        path = os.path.join(self.dir, name if name.endswith('.db') else name + '.db')
        if new == os.path.exists(path):
            raise UserError(f'{os.path.basename(path)} は{"すでにあります。別の名前にしてください" if new else "ありません"}')
        return path

    def idle(self):
        if self.job and not self.job['finished']:
            raise UserError('時間を進めています。終わるか、停止してからにしてください')

    def open(self, path):
        w = subject.load(path)      # 読めないセーブなら、いま開いているものはそのまま
        self.close()
        self.w = w

    def close(self):
        if self.w is not None:
            self.w.con.rollback()       # 確定していない分は捨てる
            self.w.con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
            self.w.con.close()
            self.w = None

    def commit(self, w):
        w.flush()
        db.set_meta(w.con, label=subject.label(w))     # セーブの一覧に出す
        w.con.commit()

    def revert(self):
        """確定していない分を捨てて、最後に保存したところに戻す"""
        path = self.w.path
        self.w.con.rollback()
        self.open(path)

    def saves(self):
        cur = os.path.basename(self.w.path) if self.w else None
        out = []
        for f in os.listdir(self.dir):
            if not f.endswith('.db'):
                continue
            path = os.path.join(self.dir, f)
            mtime = max(os.path.getmtime(path + e) for e in EXTS if os.path.exists(path + e))
            row = dict(file=f, size=os.path.getsize(path), mtime=mtime)
            try:
                con = sqlite3.connect(path, timeout=2)
                try:
                    meta = db.get_meta(con, 'app', 'label')
                finally:
                    con.close()
                if meta.get('app') != info.SLUG:
                    raise ValueError
                row['label'] = meta.get('label')
            except (sqlite3.Error, ValueError):
                row['broken'] = True
            row['modified'] = time.strftime('%Y/%m/%d %H:%M', time.localtime(mtime))
            out.append(row)
        return dict(files=sorted(out, key=lambda x: -x['mtime']), current=cur)

    # ---- 世界を作る・時間を進める ----
    def new_job(self, kind):
        self.job = dict(kind=kind, done=0, total=1, label='', stop=False, finished=False, stopped=False,
                        error=None, question=None)
        return self.job

    def create(self, body):
        path = self.path(body.get('name'), new=True)
        try:
            seed = int(body.get('seed') or time.time_ns() // 1000 % 1000000)
        except ValueError:
            raise UserError('シードは整数で入れてください') from None
        options = subject.options(body)
        job = self.new_job('create')

        def run():
            tmp = path + NEW
            try:
                remove_db(tmp)
                steps = subject.create(tmp, seed, options)
                while True:
                    if job['stop']:
                        steps.close()
                        job['stopped'] = True
                        return
                    try:
                        p = next(steps)
                    except StopIteration as e:
                        w = e.value
                        break
                    job.update(done=p.done, total=p.total, label=p.label)
                    yield
                with self.lock:
                    self.commit(w)
                    w.con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
                    w.con.close()
                    os.replace(tmp, path)
                    self.open(path)
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                job['error'] = f'{type(e).__name__}: {e}'
            finally:
                remove_db(tmp)
                job['finished'] = True
        self.start(run())

    def advance(self, body):
        until, years = body.get('until'), body.get('years', 1)
        if until not in subject.UNTIL:
            raise UserError('進める長さが正しくありません')
        if type(years) is not int or not 1 <= years <= 100:
            raise UserError('年数は1〜100で入れてください')
        self.new_job('advance')
        self.start(self.run(subject.advance(self.w, until, years)))

    def run(self, steps, answer=None):
        """進行の手順を、終わるか質問が出るまで動かす"""
        job = self.job
        waiting = False
        try:
            while not job['stop']:
                with self.lock:
                    try:
                        out = steps.send(answer)
                    except StopIteration:
                        self.commit(self.w)
                        return
                    answer = None
                    if isinstance(out, Ask):    # 確定せずに、答えを待つ
                        waiting = True
                        self.pending = steps
                        job['question'] = dict(id=next(self.asked), text=out.text, detail=out.detail,
                                               options=[list(o) for o in out.options],
                                               default=out.default)
                        if job['stop']:
                            self.cancel()
                        return
                    self.commit(self.w)
                    job.update(done=out.done, total=out.total, label=out.label)
                yield
            job['stopped'] = True
            steps.close()
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            job['error'] = f'{type(e).__name__}: {e}'
            with self.lock:
                self.revert()
        finally:
            if not waiting:
                job['finished'] = True

    def cancel(self):
        """質問に答えずにやめる。前の区切りまで戻す"""
        self.pending.close()
        self.pending = None
        self.job.update(question=None, stopped=True)
        self.revert()
        self.job['finished'] = True

    def answer(self, body):
        q = self.job and self.job['question']
        if not q or body.get('id') != q['id']:
            raise UserError('この質問には、もう答えられません')
        value = body.get('value')
        if value not in [v for v, _ in q['options']]:
            raise UserError('選べない答えです')
        steps, self.pending = self.pending, None
        self.job['question'] = None
        self.start(self.run(steps, value))

    # ---- 画面からの要求 ----
    def get(self, ep, q):
        if ep == 'job':
            return dict(job=self.job and dict(self.job))
        if ep == 'info':
            return dict(slug=info.SLUG, title=info.TITLE)
        with self.lock:
            if ep == 'saves':
                return self.saves()
            if self.w is None:
                return dict(no_world=True)
            if ep == 'status':
                return dict(subject.status(self.w), label=subject.label(self.w))
            if ep in subject.GET:
                try:
                    return subject.GET[ep](self.w, q)
                except (KeyError, IndexError, ValueError):
                    raise UserError('見つかりません') from None
        raise UserError('見つかりません')

    def post(self, ep, b):
        if ep == 'stop':
            job = self.job
            if job and not job['finished']:
                job['stop'] = True
                with self.lock:
                    if self.pending:
                        self.cancel()
            return dict(ok=True)
        with self.lock:
            if ep == 'answer':
                self.answer(b)
                return dict(ok=True)
            self.idle()
            if ep == 'new':
                self.create(b)
            elif ep == 'load':
                try:
                    self.open(self.path(b.get('file')))
                except (sqlite3.Error, ValueError, KeyError):
                    raise UserError('このセーブは開けません') from None
            elif ep == 'rename':
                src, dst = self.path(b.get('file')), self.path(b.get('name'), new=True)
                current = self.w is not None and self.w.path == src
                if current:
                    self.close()
                for ext in EXTS:
                    if os.path.exists(src + ext):
                        os.rename(src + ext, dst + ext)
                if current:
                    self.open(dst)
            elif self.w is None:
                raise UserError('セーブが開かれていません')
            elif ep == 'advance':
                self.advance(b)
            elif ep == 'copy':
                dst = self.path(b.get('name'), new=True)
                self.w.con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
                shutil.copy(self.w.path, dst)
            elif ep in subject.POST:
                try:
                    subject.POST[ep](self.w, b)
                    self.commit(self.w)
                except (KeyError, IndexError, ValueError, TypeError, AttributeError):
                    self.revert()
                    raise UserError('入力が正しくありません') from None
                except BaseException:
                    self.revert()
                    raise
            else:
                raise UserError('見つかりません')
        return dict(ok=True)
