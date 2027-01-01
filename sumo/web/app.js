'use strict';
// 画面の土台(共通ファイル)。#/ で始まるハッシュで画面を切り替える。題材の画面は pages.js に書く。

const $ = (s) => document.querySelector(s);
const main = $('#main');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const local = typeof backend === 'undefined' ? null : backend;     // ブラウザ版なら browser.js の部品
async function api(ep, params, body) {
  if (local) return local.call(ep, params, body);
  const url = `/api/${ep}` + (params ? '?' + new URLSearchParams(params) : '');
  const r = await fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (j.error) throw new Error(j.error);
  return j;
}
const post = (ep, body = {}) => api(ep, null, body);
function toast(text) {
  $('#toast')?.remove();
  const d = document.createElement('div');
  d.id = 'toast'; d.setAttribute('role', 'alert'); d.textContent = text;
  document.body.append(d);
  setTimeout(() => d.remove(), 5000);
}

// 題材側(pages.js)が埋めるもの
const UI = {
  date: (st) => esc(st.label),          // 見出しの日付の欄の HTML
  buttons: () => {},                    // 時間を進めるボタンの文字を状況に合わせて変える
  newForm: () => '',                    // 世界を作るときの題材の入力欄の HTML(name が指定の名前になる)
  newNote: () => '',                    // その下の説明
};
const routes = [];                      // [正規表現, 画面の関数]。関数は HTML を返す
const parents = {};                     // メニューに無い画面 → 目印を付けるメニュー
let st = {};                            // status の結果。世界がなければ { no_world: true }
let info = {};                          // 題材の名前
// 画面の好みを覚える。同じ公開元のほかのアプリと混ざらないよう、題材の名前を付ける
const store = {
  get: (key) => sessionStorage.getItem(`${info.slug}:${key}`),
  set: (key, value) => sessionStorage.setItem(`${info.slug}:${key}`, value),
};

// ---- 表 ----
// cols は [見出し, 値の関数, {l: 左寄せ, h: HTML の関数, s: 並べ替えの初期の向き(1 昇順 / -1 降順)}]
let tables = [];
function table(cols, rows, opt = {}) {
  const id = tables.length;
  tables.push({ cols, rows, opt, by: opt.by ?? null, dir: opt.by != null ? (cols[opt.by][2]?.s ?? -1) : 0 });
  return `<div class="scroll" data-table="${id}">${drawTable(id)}</div>`;
}
function drawTable(id) {
  const { cols, rows, opt, by, dir } = tables[id];
  let rs = rows;
  if (by != null) {
    const val = cols[by][1];
    rs = [...rows].sort((a, b) => {
      const x = val(a), y = val(b);
      if (x == null || y == null) return (x == null) - (y == null);
      return (typeof x === 'string' ? x.localeCompare(y, 'ja') : x - y) * dir;
    });
  }
  const cls = (o) => (o?.l ? ' class="l"' : '');
  const head = cols.map(([name, , o], i) => {
    const sort = by === i ? ` aria-sort="${dir > 0 ? 'ascending' : 'descending'}"` : '';
    return `<th scope="col"${cls(o)}${sort}>${opt.sort ? `<button data-col="${i}">${name}</button>` : name}</th>`;
  }).join('');
  const body = rs.slice(0, opt.limit || 999).map((r, n) => `<tr${opt.hl?.(r) ? ' class="hl"' : ''}>${cols.map(([, val, o]) => `<td${cls(o)}>${o?.h ? o.h(r, n) : esc(val(r) ?? '-')}</td>`).join('')}</tr>`).join('');
  return `<table><thead><tr>${head}</tr></thead><tbody>${body || `<tr><td class="l muted" colspan="${cols.length}">まだ記録がありません</td></tr>`}</tbody></table>`;
}
main.addEventListener('click', (e) => {
  const b = e.target.closest('th button');
  if (!b) return;
  const box = b.closest('[data-table]'), t = tables[box.dataset.table], i = +b.dataset.col;
  t.dir = t.by === i ? -t.dir : (t.cols[i][2]?.s ?? -1);
  t.by = i;
  box.innerHTML = drawTable(box.dataset.table);
  box.querySelector(`[data-col="${i}"]`).focus();
});
const num = (name, key, o) => [name, (r) => r[key], o];
const tabLink = (href, text, on) => `<a href="${href}"${on ? ' aria-current="true"' : ''}>${text}</a>`;

// ---- セーブの画面 ----
async function pageSaves() {
  const d = await api('saves');
  const free = (base) => { let n = 1; while (d.files.some((f) => f.file === `${base}${n}.db`)) n++; return `${base}${n}`; };
  const stem = (f) => f.replace(/\.db$/, '');
  const rows = d.files.map((f) => `<tr${f.file === d.current ? ' class="hl"' : ''}><td class="l" title="${esc(f.file)}">${esc(f.file)}</td><td class="l" title="${esc(f.label)}">${f.broken ? '<span class="bad">読めません</span>' : esc(f.label)}</td><td class="l">${f.modified}</td><td>${(f.size / 1e6).toFixed(1)}MB</td>
    <td class="l"><span class="open-slot">${f.file === d.current ? '開いています' : f.broken ? '' : `<button data-load="${esc(f.file)}">開く</button>`}</span> <button data-rename="${esc(f.file)}">名前を変える</button>${local ? ` <button data-export="${esc(f.file)}">書き出す</button> <button data-remove="${esc(f.file)}">消す</button>` : ''}
    <form class="form" data-post="rename" hidden><input type="hidden" name="file" value="${esc(f.file)}"><input name="name" required value="${esc(stem(f.file))}" aria-label="新しい名前"><button class="go">変える</button></form></td></tr>`).join('');
  return `<h1>セーブ</h1>${d.files.length ? `<div class="scroll"><table class="fixed" style="width:75em"><colgroup>${[14, 19, 10, 6, 26].map((w) => `<col style="width:${w}em">`).join('')}</colgroup><thead><tr><th class="l">名前</th><th class="l">世界の日付</th><th class="l">更新</th><th>大きさ</th><th></th></tr></thead><tbody>${rows}</tbody></table></div><p class="small muted">進めるたびに自動で保存します。${local ? '保存先はこのブラウザの中だけです。閲覧データを消すと世界も消えるので、残したいものは「書き出す」でファイルにしてください。' : ''}</p>` : '<p>まだ世界がありません。下から新しい世界を作ってください。</p>'}
    ${d.current ? `<h2>いまの状態を別名で残す</h2><form class="form" data-post="copy"><label>名前 <input name="name" required value="${esc(stem(d.current))}_控え"></label><button class="go">残す</button></form>` : ''}
    ${local ? '<h2>ファイルから読み込む</h2><form class="form" data-post="import"><label>書き出したファイル <input type="file" name="file" accept=".db" required></label><button class="go">読み込む</button></form>' : ''}
    <h2>新しい世界を作る</h2><form class="form" data-post="new"><label>名前 <input name="name" required value="${free('world')}"></label><label>シード <input name="seed" inputmode="numeric" placeholder="空ならランダム"></label>${UI.newForm()}<button class="go">作る</button></form>
    <p class="small muted">${UI.newNote()}</p>`;
}
routes.push([/^#\/saves$/, pageSaves]);

async function goHome() {
  st = await api('status');     // 先に読まないと、世界がないものとしてセーブ画面に戻される
  location.hash = '#/';
  await refresh();
}
main.addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = e.target, v = Object.fromEntries(new FormData(f)), ep = f.dataset.post;
  if (!ep) return;
  const b = f.querySelector('button');
  b.disabled = true;
  try {
    if (ep === 'import') await local.upload(v.file); else await post(ep, v);
    if (ep === 'new' || ep === 'import') local?.keep();
    if (ep === 'new') await watch(); else await refresh();
  } catch (err) { toast(err.message); b.disabled = false; }
});
main.addEventListener('click', async (e) => {
  const { load, rename, export: out, remove } = e.target.dataset;
  try {
    if (load) { await post('load', { file: load }); await goHome(); }
    if (rename) { const f = e.target.parentNode.querySelector('form'); f.hidden = !f.hidden; if (!f.hidden) f.elements.name.select(); }
    if (out) await local.download(out);
    if (remove && confirm(`${remove} を消します。元には戻せません。`)) { await local.remove(remove); await refresh(); }
  } catch (err) { toast(err.message); }
});

// ---- 画面の切り替え ----
let seq = 0, shown = '';
async function route() {
  const me = ++seq;
  const h = location.hash || '#/';
  if (st.no_world && h !== '#/saves') { location.hash = '#/saves'; return; }
  const m = routes.map(([re, fn]) => [h.match(re), fn]).find((x) => x[0]);
  const key = h.split(/[/?]/)[1] || '', nav = parents[key] || key;
  document.querySelectorAll('nav a').forEach((a) => a.toggleAttribute('aria-current', a.getAttribute('href').split('/')[1] === nav));
  tables = [];
  charts = [];
  let html;
  try { html = m ? await m[1](...m[0].slice(1)) : '<p>ページが見つかりません。</p>'; } catch (e) { html = `<p class="bad">${esc(e.message)}</p>`; }
  if (me !== seq) return;       // 読んでいる間に別の画面へ移った
  main.innerHTML = html;
  drawCharts();
  if (shown !== h) scrollTo(0, 0);
  shown = h;
}

// ---- 時間を進める ----
const advButtons = document.querySelectorAll('.adv [data-until]');
let running = false;
const lockButtons = () => advButtons.forEach((b) => (b.disabled = running || !!st.no_world));
async function refresh() {
  st = await api('status');
  $('#date').innerHTML = st.no_world ? '' : UI.date(st);
  lockButtons();
  if (!st.no_world) UI.buttons(st);
  await route();
}

// 画面全体を覆う表示。世界を作っている間と、質問に答えるまでの間は、ほかの操作をさせない
function cover(html) {
  let d = $('#cover');
  if (!d) {
    d = document.createElement('dialog');
    d.id = 'cover';
    d.addEventListener('cancel', (e) => e.preventDefault());       // Esc では閉じない
    document.body.append(d);
    d.showModal();
  }
  d.innerHTML = html;
  return d;
}
const uncover = () => { $('#cover')?.close(); $('#cover')?.remove(); };
function showCreating(job) {
  if (!$('#cover.creating')) {
    const d = cover('<h2>新しい世界を作っています</h2><progress max="1" value="0"></progress><p class="muted" role="status">準備中…</p><p><button data-stop>中止する</button></p>');
    d.className = 'creating';
    d.querySelector('[data-stop]').onclick = () => post('stop');
  }
  $('#cover progress').value = job.done / Math.max(1, job.total);
  $('#cover [role=status]').textContent = job.label || '準備中…';
}
function ask(q) {
  // 選択肢の並びは変えない。勧める答え(default。なければ最初)は、初めの選択で示す
  const first = Math.max(0, q.options.findIndex(([v]) => v === q.default));
  const d = cover(`<h2>${esc(q.text)}</h2>${q.detail ? `<p class="muted">${esc(q.detail)}</p>` : ''}
    <p class="form">${q.options.map(([, text], i) => `<button class="go" data-answer="${i}">${esc(text)}</button>`).join('')}</p>
    <p><button data-stop>答えずにやめる</button> <span class="small muted">この区切りの進行は取り消します</span></p>`);
  d.className = 'question';
  d.querySelector(`[data-answer="${first}"]`).focus();
  const send = async (ep, body) => {
    uncover();
    try { await post(ep, body); } catch (e) { toast(e.message); }
    await watch();
  };
  d.querySelectorAll('[data-answer]').forEach((b) => (b.onclick = () => send('answer', { id: q.id, value: q.options[b.dataset.answer][0] })));
  d.querySelector('[data-stop]').onclick = () => send('stop', {});
}

// 進み具合を、終わるか質問が出るまで追う
async function watch() {
  running = true;
  lockButtons();
  let job;
  for (;;) {
    ({ job } = await api('job'));
    if (!job || job.finished || job.question) break;
    if (job.kind === 'create') showCreating(job);
    else if (job.total > 1) {
      $('#progress').hidden = $('#stop').hidden = false;
      $('#progress div').style.width = `${Math.min(100, (job.done / job.total) * 100)}%`;
      $('#progress span').textContent = job.label;
    }
    await new Promise((r) => setTimeout(r, job.kind === 'create' || job.total > 1 ? 200 : 40));
  }
  $('#progress').hidden = $('#stop').hidden = true;
  uncover();
  if (job?.question) {
    await refresh();        // 答える前に、ここまでの結果を見せる
    ask(job.question);
    return;
  }
  running = false;
  if (job?.error) toast('計算中にエラーが起きました: ' + job.error);
  if (job?.kind === 'create' && !job.error && !job.stopped) await goHome(); else await refresh();
}
async function advance(button) {
  if (running || st.no_world) return;
  running = true;
  const { until, years } = button.dataset;
  try {
    await post('advance', years ? { until, years: +$(years).value } : { until });
    await watch();
  } catch (e) { running = false; toast(e.message); await refresh(); }
}
advButtons.forEach((b) => b.addEventListener('click', () => advance(b)));
$('#stop').addEventListener('click', () => post('stop'));
document.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || e.target.closest('input, select') || $('#cover')) return;
  const b = document.querySelector(`.adv [data-key="${CSS.escape(e.key.toLowerCase())}"]`);
  if (b) advance(b);
});
// 狭い画面のメニュー。中の項目か、メニューの外を押すと閉じる
function openMenu(open) {
  $('nav').classList.toggle('open', open);
  $('#menu-button').setAttribute('aria-expanded', open);
}
$('#menu-button').addEventListener('click', () => openMenu(!$('nav').classList.contains('open')));
document.addEventListener('click', (e) => { if (e.target.closest('nav a') || !e.target.closest('nav, #menu-button')) openMenu(false); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') openMenu(false); });
addEventListener('hashchange', route);
// pages.js が読み込まれてから始める
addEventListener('DOMContentLoaded', async () => {
  info = await api('info');
  await refresh();
  const { job } = await api('job');
  if (job && !job.finished) await watch();
});
