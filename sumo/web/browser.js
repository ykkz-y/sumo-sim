'use strict';
// ブラウザ版だけの部品(共通ファイル)。手元のサーバーの代わりに worker.js へ要求を渡し、セーブの出し入れをする
const backend = (() => {
  const TRIES = 3;      // 通信の一時的な失敗に備え、Worker ごと作り直す回数
  const src = `worker.js${new URL(document.currentScript.src).search}`;
  const wait = new Map();
  let worker, ready = false, n = 0, unsaved = false, failed = null, state = null;
  const show = () => { if (state) document.getElementById('main').innerHTML = state; };
  const say = (text) => {
    const p = document.createElement('p');
    p.textContent = text;
    state = p.outerHTML;
    show();
  };
  function fail(text) {
    failed = new Error(text);
    say(text);
    state += '<p><button onclick="location.reload()">読み込み直す</button></p>';
    show();
    wait.forEach(({ ng }) => ng(failed));
    wait.clear();
  }
  function boot(tries) {
    const retry = (text) => {
      worker.terminate();
      if (tries >= TRIES) { fail(`${text}。通信の状態を確かめて、読み込み直してください(Chrome・Edge・Firefox・Safari の新しい版が必要です)`); return; }
      say(`読み込みをやり直しています…(${tries + 1}回目)`);
      setTimeout(() => boot(tries + 1), 1000 * tries);
    };
    worker = new Worker(src, { type: 'module' });
    worker.onerror = () => { if (ready) fail('計算の処理で問題が起きました。読み込み直してください'); else retry('読み込めませんでした'); };
    worker.onmessage = ({ data }) => {
      if (data.failed) return data.retry ? retry(`読み込めませんでした(${data.failed})`) : fail(data.failed);
      if (data.warn) return toast(data.warn);
      if (data.state === 'ready') {
        ready = true;
        state = null;
        wait.forEach(({ message }) => worker.postMessage(message, message.bytes ? [message.bytes] : []));
        return undefined;
      }
      if (data.state) { unsaved = data.state === 'unsaved'; return undefined; }
      const { ok, ng } = wait.get(data.id) ?? {};
      wait.delete(data.id);
      const out = JSON.parse(data.out);
      return out.error ? ng?.(new Error(out.error)) : ok?.(data.data ?? out);
    };
  }
  say('読み込んでいます…(初回は10MBほど取り寄せるため、少し時間がかかります)');
  document.addEventListener('DOMContentLoaded', show);
  boot(1);
  // 準備ができる前の要求はためておき、できてから渡す
  const call = (ep, params, body, bytes) => new Promise((ok, ng) => {
    if (failed) { ng(failed); return; }
    const message = { id: ++n, ep, params, body, bytes };
    wait.set(n, { ok, ng, message });
    if (ready) worker.postMessage(message, bytes ? [bytes] : []);
  });
  addEventListener('beforeunload', (e) => { if (unsaved) e.preventDefault(); });

  return {
    call,
    async download(file) {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([await call('export', { file })], { type: 'application/octet-stream' }));
      a.download = file;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    },
    async upload(file) {
      await call('accept', null, { tmp: 'upload.tmp', name: file.name.replace(/\.db$/i, '') }, await file.arrayBuffer());
    },
    remove: (file) => call('delete', null, { file }),
    // ブラウザが空き容量を作るためにセーブを消さないよう頼む(断られても動く)
    keep: () => navigator.storage?.persist?.(),
  };
})();
