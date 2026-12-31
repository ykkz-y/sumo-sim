// 計算は画面が固まらないよう、この Web Worker の中の Pyodide で行う
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const SOURCES = ["sumo/__init__.py", "sumo/data.py", "sumo/model.py", "sumo/engine.py", "sumo/view.py", "web/bridge.py"];

async function load() {
  const pyodide = await loadPyodide();
  pyodide.FS.mkdirTree("/app/sumo");
  await Promise.all(SOURCES.map(async (path) => {
    const res = await fetch(`../${path}`, { cache: "no-cache" });
    if (!res.ok) throw new Error(`${path} を読み込めません (${res.status})`);
    pyodide.FS.writeFile(`/app/${path.replace("web/", "")}`, await res.text());
  }));
  pyodide.runPython("import sys; sys.path.insert(0, '/app')");
  pyodide.FS.mkdirTree("/tmp");
  return { pyodide, bridge: pyodide.pyimport("bridge") };
}

// ---------------------------------------------------------------- 自動保存 (IndexedDB)

const STORE = "save";

function openDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open("sumo-sim", 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

// 保存領域を1回読み書きする。request は objectStore を受け取って要求を返す
async function withStore(mode, request) {
  const db = await openDb();
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE, mode);
      const req = request(tx.objectStore(STORE));
      tx.oncomplete = () => resolve(req.result);
      tx.onerror = tx.onabort = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}

const stream = (blob, transform) => new Response(blob.stream().pipeThrough(transform));

// ---------------------------------------------------------------- セーブの操作

const TMP = "/tmp/save.json";

// 世界を PC 版と同じ形式の JSON にする
function dump(pyodide, bridge) {
  bridge.save(TMP);
  const bytes = pyodide.FS.readFile(TMP);
  pyodide.FS.unlink(TMP);
  return new Blob([bytes], { type: "application/json" });
}

async function restore(pyodide, bridge, blob) {
  pyodide.FS.writeFile(TMP, new Uint8Array(await blob.arrayBuffer()));
  try {
    bridge.load(TMP);
  } finally {
    pyodide.FS.unlink(TMP);
  }
}

const OPS = {
  // 場所が終わっていれば自動保存する。保存したら true
  async autosave(pyodide, bridge) {
    const info = JSON.parse(bridge.save_info());
    if (!info.finished) return false;
    const data = await stream(dump(pyodide, bridge), new CompressionStream("gzip")).blob();
    await withStore("readwrite", (s) => s.put({ data, name: info.name, when: Date.now() }, "auto"));
    return true;
  },
  // 自動保存があれば、その場所名と保存した時刻
  async peek() {
    const saved = await withStore("readonly", (s) => s.get("auto"));
    return saved && { name: saved.name, when: saved.when };
  },
  async resume(pyodide, bridge) {
    const saved = await withStore("readonly", (s) => s.get("auto"));
    await restore(pyodide, bridge, await stream(saved.data, new DecompressionStream("gzip")).blob());
  },
  export: (pyodide, bridge) => dump(pyodide, bridge),
  import: restore,
};

const ready = load();
ready.then(() => postMessage({ type: "ready" }), (e) => postMessage({ type: "error", message: String(e) }));

// OPS にある操作か、bridge.py の関数 fn を times 回呼ぶ。途中経過は progress、最後の戻り値は done で返す
async function handle({ id, fn, args = [], times = 1 }) {
  try {
    const { pyodide, bridge } = await ready;
    const start = performance.now();
    let result;
    if (Object.hasOwn(OPS, fn)) {
      result = await OPS[fn](pyodide, bridge, ...args);
    } else {
      for (let i = 1; i <= times; i++) {
        result = bridge[fn](...args);
        if (i < times) postMessage({ type: "progress", done: i, times, name: JSON.parse(bridge.save_info()).name });
      }
      result &&= JSON.parse(result);
    }
    postMessage({ type: "done", id, result, ms: performance.now() - start });
  } catch (e) {
    // Python の例外は長い traceback になるので、最後の行だけを返す
    postMessage({ type: "done", id, error: String(e).trim().split("\n").at(-1) });
  }
}

// 読み書きの途中に次の操作が割り込まないよう、届いた順に1つずつ処理する
let queue = Promise.resolve();
onmessage = ({ data }) => {
  queue = queue.then(() => handle(data));
};
