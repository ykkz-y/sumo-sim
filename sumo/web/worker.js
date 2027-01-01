// ブラウザ版の計算(共通ファイル)。画面が固まらないよう、Web Worker の中の Pyodide で動かす
import { loadPyodide } from 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs';

const SYNC_EVERY = 60000;       // 進めている途中に、ブラウザへ保存する間隔(ミリ秒)
let py, app, SAVE;

const sync = (load) => new Promise((ok, ng) => py.FS.syncfs(load, (e) => (e ? ng(e) : ok())));
const tell = (state) => postMessage({ state });

async function save() {
  try { await sync(false); } catch (e) { postMessage({ warn: `ブラウザに保存できませんでした。空き容量を確かめてください(${e})` }); }
}

async function get(name) {
  const res = await fetch(`${name}${self.location.search}`);
  if (!res.ok) throw new Error(`プログラムを読み込めません(${res.status})`);
  return res;
}

async function load() {
  // boot.json は組み立てのときに作る。パッケージ名と題材の名前が入っている
  const { package: pkg, slug } = await (await get('boot.json')).json();
  // 2つのタブで同じセーブを書き換えないように、開いているあいだ鍵を持ち続ける
  const free = await new Promise((ok) => {
    navigator.locks.request(slug, { ifAvailable: true }, (lock) => { ok(!!lock); return lock && new Promise(() => {}); });
  });
  if (!free) throw Object.assign(new Error('別のタブで開いています。そちらを閉じてから、読み込み直してください'), { retry: false });
  const min = new Date().getTimezoneOffset(), sign = min < 0 ? '-' : '+', abs = Math.abs(min);
  py = await loadPyodide({ env: { HOME: '/', TZ: `LCL${sign}${Math.floor(abs / 60)}:${String(abs % 60).padStart(2, '0')}` } });      // セーブの更新時刻を手元の時刻で出す
  py.unpackArchive(await (await get('app.zip')).arrayBuffer(), 'zip', { extractDir: '/app' });
  SAVE = `/save-${slug}`;      // この名前がそのまま IndexedDB の名前になる。browser.py の SAVE_DIR と同じ
  py.FS.mkdirTree(SAVE);
  py.FS.mount(py.FS.filesystems.IDBFS, {}, SAVE);
  await sync(true);
  py.runPython("import sys; sys.path.insert(0, '/app')");
  app = py.pyimport(`${pkg}.browser`);
  app.resume();
}
const ready = load();
ready.then(() => tell('ready'), (e) => postMessage({ failed: e.message || String(e), retry: e.retry !== false }));

// 要求は届いた順に1つずつ処理する。時間を進める計算は、その合間に1区切りずつ進める
const queue = [];
let busy = false;
const pause = () => new Promise((r) => { const c = new MessageChannel(); c.port1.onmessage = r; c.port2.postMessage(0); });

async function handle({ id, ep, params, body, bytes }) {
  let out, data;
  if (ep === 'export') {
    out = '{"ok": true}';
    data = py.FS.readFile(`${SAVE}/${params.file}`);
  } else {
    if (bytes) py.FS.writeFile(`${SAVE}/${body.tmp}`, new Uint8Array(bytes));
    out = app.call(ep, params ? JSON.stringify(params) : undefined, body ? JSON.stringify(body) : undefined);
  }
  postMessage({ id, out, data }, data ? [data.buffer] : []);
  return !!body;       // 操作(POST)の後は、ブラウザへの保存が要る
}

async function pump() {
  if (busy) return;
  busy = true;
  await ready;
  let dirty = false, last = performance.now();
  for (;;) {
    while (queue.length) {
      const m = queue.shift();
      let changed = false;
      try { changed = await handle(m); } catch (e) { postMessage({ id: m.id, out: JSON.stringify({ error: String(e) }) }); }
      if (changed && !dirty) { dirty = true; tell('unsaved'); }
    }
    const more = app.step();        // 答えを待つ間は False になり、進めない
    if (dirty && (!more || performance.now() - last > SYNC_EVERY)) {
      await save();
      last = performance.now();
      if (!more) { dirty = false; tell('saved'); }
    }
    await pause();
    if (!more && !queue.length) break;
  }
  busy = false;
}
onmessage = ({ data }) => { queue.push(data); pump().catch(() => {}); };
