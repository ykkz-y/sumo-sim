'use strict';
// 大相撲の画面(題材ファイル)。表の列と行は sumo/view.py が作る

const RECORDS = [['yusho', '歴代優勝'], ['yokozuna', '歴代横綱'], ['era', '横綱の時代'], ['ozeki', '歴代大関'],
  ['annual', '年間最多勝'], ['ranking', 'ランキング'], ['past', '過去の番付']];
const narrow = matchMedia('(max-width: 700px)');
// 画面をまたいで覚えておく選択
const ui = {
  boutMode: 'day', day: '', rikishi: '', era: 'すべて', ranking: '優勝回数', past: '', filter: '', retired: false,
  career: {}, opponent: {}, sort: { col: 'n', desc: true },
};
let meta = null;
const getMeta = async () => (meta ??= await api('columns'));

UI.date = (st) => esc(st.headline);
UI.newNote = () => '2027年の初場所から始まります。登場する力士はすべて架空です。';
let before = null;
UI.buttons = (s) => {
  document.querySelector('.adv [data-until="day"]').innerHTML = `${esc(s.next)} <kbd>N</kbd>`;
  // 番付発表をしたら、ニュースを見せる
  if (before?.finished && s.day === 0 && !s.finished && s.basho === before.basho + 1) location.hash = '#/news';
  before = s;
};

// 行の配列から表を作る。href(row) は移り先、pick は選ぶ操作の名前、sort は見出しで並べ替える表
function grid(name, rows, { href, pick, selected, sort, cols: withCol } = {}) {
  let columns = meta.columns[name].map(([id, title, , anchor], index) => ({ id, title, anchor, index }));
  const mobile = meta.mobile[name];
  if (narrow.matches && mobile) {
    // 狭い画面では、大事な列をその順で左に寄せる
    const first = Object.keys(mobile).map((id) => columns.find((c) => c.id === id));
    columns = [...first, ...columns.filter((c) => !(c.id in mobile))];
  }
  const cls = (c) => ({ w: ' class="l"', center: ' class="c"' }[c.anchor] ?? '');
  const head = columns.map((c) => {
    if (!sort) return `<th scope="col"${cls(c)}>${esc(c.title)}</th>`;
    const on = ui.sort.col === c.id;
    const aria = on ? ` aria-sort="${ui.sort.desc ? 'descending' : 'ascending'}"` : '';
    return `<th scope="col" tabindex="0" data-sort="${c.id}" class="click ${c.anchor === 'w' ? 'l' : c.anchor === 'center' ? 'c' : ''}"${aria}>${esc(c.title)}${on ? (ui.sort.desc ? '▼' : '▲') : ''}</th>`;
  }).join('');
  const body = rows.map((row) => {
    const to = href?.(row);
    const act = pick && row.id !== null ? ` data-pick="${pick}" data-id="${esc(row.id)}"` : to ? ` data-href="${to}"` : '';
    const marks = [row.cls, act && 'click', row.id === selected && 'selected'].filter(Boolean).join(' ');
    return `<tr${marks ? ` class="${marks}"` : ''}${act}${act ? ' tabindex="0"' : ''}>${columns.map((c) => `<td${cls(c)}${withCol ? ` data-col="${c.id}"` : ''}>${esc(row.cells[c.index])}</td>`).join('')}</tr>`;
  }).join('');
  const empty = `<tr><td class="l muted" colspan="${columns.length}">まだ記録がありません</td></tr>`;
  return `<table><thead><tr>${head}</tr></thead><tbody>${body || empty}</tbody></table>`;
}
const scroll = (html, tall) => `<div class="scroll${tall ? ' tall' : ''}">${html}</div>`;
const toRikishi = (row) => (row.open === null ? null : `#/rikishi/${row.open}`);
const select = (name, choices, value, label) => `<select data-ui="${name}" aria-label="${label}">${choices.map(([v, text]) => `<option value="${esc(v)}"${String(v) === String(value) ? ' selected' : ''}>${esc(text)}</option>`).join('')}</select>`;
const tip = (text) => `<span class="tip small muted">${text}</span>`;
const mobileFlag = () => (narrow.matches ? '1' : '0');

// ---- 番付・取組・ニュース ----
async function pageBanzuke(div) {
  await getMeta();
  const d = await api('banzuke', { div });
  return `<h1>${div} 番付・星取表</h1>${scroll(grid('banzuke', d.rows, { href: toRikishi }))}`;
}

async function pageBouts() {
  await getMeta();
  const d = await api('bouts', { mode: ui.boutMode, day: ui.day, rikishi: ui.rikishi });
  const radio = (mode, text) => `<label><input type="radio" name="boutMode" data-ui="boutMode" value="${mode}"${ui.boutMode === mode ? ' checked' : ''}> ${text}</label>`;
  const days = Array.from({ length: d.days }, (_, i) => [i + 1, `${i + 1}日目`]);
  const table = ui.boutMode === 'rikishi' ? grid('bout', d.rows, { href: toRikishi })
    : grid('bouts', d.rows.map((r) => (r.id.split('-').length === 3 ? r : { ...r, id: null })), { pick: 'bout', cols: true });
  return `<h1>取組結果</h1><div class="bar2">${radio('day', '日別')}${select('day', days, d.day, '何日目')}${tip('の取組(下ほど後半、最後が結びの一番)')}
    ${radio('rikishi', '力士別')}${select('rikishi', d.choices, d.rikishi, '力士')}${tip('の15日間')}</div>${scroll(table)}`;
}

async function pageNews() {
  const { news } = await api('news');
  return `<h1>ニュース</h1><div class="news">${news.map((n) => `<div>${esc(n)}</div>`).join('')}</div>`;
}

// ---- 記録 ----
async function pageRecords(sub = 'yusho') {
  await getMeta();
  const d = await api('records', { sub, era: ui.era, ranking: ui.ranking, past: ui.past });
  let controls = '', opts = { href: toRikishi };
  if (sub === 'era') {
    controls = `${select('era', meta.eras.map((n) => [n, n]), d.era, '絞り込み')}${tip('(行を選ぶと、その期間の最初の場所の番付へ)')}`;
    opts = { pick: 'era' };
  }
  if (sub === 'ranking') controls = select('ranking', meta.rankings.map((n) => [n, n]), d.ranking, '順位の種類');
  if (sub === 'past' && d.choices.length) controls = select('past', d.choices, d.past, '場所');
  ui.eraDone = d.done;
  return `<div class="tabs">${RECORDS.map(([key, title]) => tabLink(`#/records/${key}`, title, key === sub)).join('')}</div>
    <div class="bar2">${controls}</div>${d.text ? `<p class="pre small">${esc(d.text)}</p>` : ''}${scroll(grid(sub, d.rows, opts))}`;
}

// ---- 力士名鑑 ----
async function meikanTable() {
  const d = await api('meikan', { filter: ui.filter, retired: ui.retired ? '1' : '0' });
  return grid('meikan', d.rows, { href: toRikishi });
}
async function pageMeikan() {
  await getMeta();
  return `<h1>力士名鑑</h1><div class="bar2"><label>絞り込み <input type="search" id="filter" value="${esc(ui.filter)}" placeholder="四股名・よみ" size="12"></label>
    <label><input type="checkbox" data-ui="retired"${ui.retired ? ' checked' : ''}> 引退力士も表示</label>${tip('(行を選ぶと詳細・編集)')}</div><div class="scroll" id="list">${await meikanTable()}</div>`;
}

// ---- 力士の詳細 ----
async function pageRikishi(id, tab = 'career') {
  await getMeta();
  const d = await api('rikishi', { id, mobile: mobileFlag() });
  if (tab === 'abil' && !narrow.matches) tab = 'career';
  const abil = scroll(grid('abil', d.abil));
  let body;
  if (tab === 'abil') body = abil;
  else if (tab === 'h2h') body = await h2hTab(id, d.h2hHead);
  else body = await careerTab(id, d.career);
  const tabs = [['career', '場所別成績'], ['h2h', '対戦成績'], ...(narrow.matches ? [['abil', '能力']] : [])];
  const main_ = `<div class="tabs">${tabs.map(([key, title]) => tabLink(`#/rikishi/${id}/${key}`, title, key === tab)).join('')}
    <a href="#/rikishi/${id}/edit">編集…</a></div>${body}`;
  return `<h1>${esc(d.name)}</h1><p class="pre">${esc(d.head)}</p>${narrow.matches ? main_ : `<div class="split"><aside>${abil}</aside><div>${main_}</div></div>`}`;
}

async function careerTab(id, career) {
  if (!career.length) return '<p class="muted">まだ場所の記録がありません</p>';
  const key = career.some((r) => r.id === ui.career[id]) ? ui.career[id] : career[0].id;
  const d = await api('career_bouts', { id, key });
  return `${scroll(grid('career', career, { pick: 'career', selected: key }), true)}<h3>${esc(d.head)}</h3>
    ${d.rows.length ? scroll(grid('bout', d.rows, { href: toRikishi }), true) : ''}`;
}

async function h2hTab(id, head) {
  const { rows } = await api('h2h', { id, col: ui.sort.col, desc: ui.sort.desc ? '1' : '0' });
  const note = `<p class="small">${esc(head)} 見出しで並べ替え、選んだ行をもう一度押すと相手の詳細</p>`;
  if (!rows.length) return `${note}<p class="muted">対戦の記録はまだありません</p>`;
  const oid = rows.some((r) => r.id === ui.opponent[id]) ? ui.opponent[id] : rows[0].id;
  ui.shown = oid;
  const d = await api('h2h_bouts', { id, oid });
  return `${note}${scroll(grid('h2h', rows, { pick: 'h2h', selected: oid, sort: true }), true)}<h3>${esc(d.head)}</h3>${scroll(grid('h2h_bout', d.rows), true)}`;
}

// ---- 力士の編集と追加 ----
function editor(kind, id, { title, values }) {
  const field = (name, props = '') => `<input name="${name}" value="${esc(values[name])}" autocomplete="off"${props}>`;
  const basic = meta.editFields.map(([key, label]) => `<label for="f-${key}">${esc(label)}</label>${field(key, ` id="f-${key}" inputmode="${['shikona', 'yomi', 'shusshin'].includes(key) ? 'text' : 'decimal'}"`)}`).join('');
  const style = `<label for="f-style">型</label><select name="style" id="f-style">${meta.styles.map((s) => `<option${s === values.style ? ' selected' : ''}>${s}</option>`).join('')}</select>`;
  const abil = meta.abils.map(([key, label]) => `<span>${label}</span>${[['3', '現在'], ['4', '素質']].map(([n, name]) => field(n + key, ` type="number" min="1" max="100" aria-label="${label}の${name}"`)).join('')}`).join('');
  return `<h1>${esc(title)}</h1><form data-form="${kind}" data-id="${id}" novalidate><div class="fields"><div class="grid basic">${basic}${style}</div>
    <div class="grid abil"><span>能力 (1〜100)</span><span>現在</span><span>素質</span>${abil}</div></div>
    <p class="small muted">「現在」は場所ごとに「素質」へ向かって成長し、全盛期の3年後から衰えます。</p>
    <p class="form"><button class="go">OK</button> <a href="${kind === 'edit' ? `#/rikishi/${id}` : '#/juryo'}">キャンセル</a></p></form>`;
}
async function pageEdit(id) {
  await getMeta();
  return editor('edit', id, await api('edit_form', { id }));
}
async function pageAdd() {
  await getMeta();
  return editor('add', '', await api('add_form'));
}

main.addEventListener('submit', async (e) => {
  const f = e.target, kind = f.dataset.form;
  if (!kind) return;
  const values = Object.fromEntries(new FormData(f)), button = f.querySelector('button');
  button.disabled = true;
  try {
    await post(kind, kind === 'edit' ? { id: f.dataset.id, values } : { values });
    location.replace(kind === 'edit' ? `#/rikishi/${f.dataset.id}` : '#/juryo');
    await refresh();
  } catch (err) { toast(err.message); button.disabled = false; }
});

// ---- 表の操作 ----
// 同じ画面を描き直す。表の中のスクロール位置と、選んでいた部品を保つ
async function redraw(focus) {
  const at = [...main.querySelectorAll('.scroll')].map((n) => [n.scrollTop, n.scrollLeft]);
  await route();
  main.querySelectorAll('.scroll').forEach((n, i) => { if (at[i]) [n.scrollTop, n.scrollLeft] = at[i]; });
  if (focus) main.querySelector(focus)?.focus({ preventScroll: true });
}
const rikishiId = () => location.hash.split('/')[2];
function pickRow(tr, cell) {
  const { pick, id } = tr.dataset;
  const again = `tr[data-id="${CSS.escape(id)}"]`;
  if (pick === 'bout') {
    // 日別の行は、押した側(東西)の力士の15日間へ
    const [, east, west] = id.split('-');
    ui.rikishi = ['wm', 'ww', 'wn', 'wr'].includes(cell?.dataset.col) ? west : east;
    ui.boutMode = 'rikishi';
    redraw();
  } else if (pick === 'era') {
    const basho = +id.slice(1);
    if (basho < ui.eraDone) { ui.past = basho; location.hash = '#/records/past'; }
  } else if (pick === 'career') {
    ui.career[rikishiId()] = id;
    redraw(again);
  } else if (ui.shown === id) {       // 選んである相手をもう一度押すと、相手の詳細を開く
    location.hash = `#/rikishi/${id}`;
  } else {
    ui.opponent[rikishiId()] = id;
    redraw(again);
  }
}
function sortBy(col) {
  ui.sort = { col, desc: ui.sort.col === col ? !ui.sort.desc : !['name', 'rank', 'best'].includes(col) };
  redraw(`th[data-sort="${col}"]`);
}
main.addEventListener('click', (e) => {
  const th = e.target.closest('th[data-sort]'), tr = e.target.closest('tr[data-pick], tr[data-href]');
  if (th) sortBy(th.dataset.sort);
  else if (tr?.dataset.href) location.hash = tr.dataset.href;
  else if (tr) pickRow(tr, e.target.closest('td'));
});
main.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && e.target.matches('tr[tabindex], th[data-sort]')) e.target.click();
});
main.addEventListener('change', (e) => {
  const key = e.target.dataset.ui;
  if (!key) return;
  ui[key] = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
  if (key === 'day') ui.boutMode = 'day';
  if (key === 'rikishi') ui.boutMode = 'rikishi';
  redraw(`[data-ui="${key}"]`);
});
let typed = 0;
main.addEventListener('input', async (e) => {
  if (e.target.id !== 'filter') return;
  ui.filter = e.target.value;
  const me = ++typed, html = await meikanTable();    // 入力欄は作り直さない
  if (me === typed && $('#list')) $('#list').innerHTML = html;
});
narrow.addEventListener('change', () => redraw());

parents.rikishi = 'meikan';
routes.push(
  [/^#\/$/, () => pageBanzuke('幕内')],
  [/^#\/juryo$/, () => pageBanzuke('十両')],
  [/^#\/bouts$/, pageBouts],
  [/^#\/news$/, pageNews],
  [/^#\/records(?:\/(\w+))?$/, pageRecords],
  [/^#\/meikan$/, pageMeikan],
  [/^#\/rikishi\/(\d+)\/edit$/, pageEdit],
  [/^#\/rikishi\/(\d+)(?:\/(\w+))?$/, pageRikishi],
  [/^#\/add$/, pageAdd],
);
