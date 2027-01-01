'use strict';
// (共通ファイル。表は app.js の table と esc を使う)
// グラフ。chart() が置き場所の HTML を返し、画面に入れた後に drawCharts() が幅に合わせて SVG を描く。
// 指定: { title, x: 横軸の値, label: 値 → 表示, tick: 位置 → 目盛りの文字(なければ間引いた label), fmt: 縦軸の値 → 表示,
//   series: [{ name, short, slot: 色の番号, v: 値の列(null は欠け) }], bar: 棒にする, flip: 小さい値を上にする, range: 縦軸の範囲, step: 目盛りの幅,
//   base: 太くする横線の値, height, table: 数値の表を付ける }
let charts = [];
function chart(spec) {
  charts.push({ on: null, ...spec });
  const { title, series, table: withTable, x, label = String, fmt = String } = spec;
  const legend = series.length > 1 ? `<div class="legend">${series.map((s, i) => `<button data-line="${i}" aria-pressed="false"><i style="background:var(--s${s.slot})"></i>${esc(s.name)}</button>`).join('')}</div>` : '';
  const rows = withTable ? `<details><summary>数値で見る</summary><div class="tall">${table([['', (r) => label(x[r]), { l: 1 }], ...series.map((s) => [esc(s.short ?? s.name), (r) => s.v[r], { h: (r) => (s.v[r] == null ? '-' : fmt(s.v[r])) }])], x.map((_, i) => i))}</div></details>` : '';
  return `<figure class="chart" data-chart="${charts.length - 1}"><figcaption>${esc(title)}</figcaption>${legend}<div class="plot" tabindex="0" role="img" aria-label="${esc(title)}のグラフ。左右の矢印キーで値を読めます"></div>${rows}</figure>`;
}

// 切りのよい目盛り
function ticks(lo, hi, step) {
  if (!step) {
    const raw = (hi - lo) / 4 || 1, p = 10 ** Math.floor(Math.log10(raw));
    step = [1, 2, 5, 10].find((m) => m * p >= raw * 0.999) * p;
  }
  const out = [];
  for (let i = Math.floor(lo / step + 1e-9); i * step < hi + step * 0.999; i++) out.push(+(i * step).toFixed(6));
  return out;
}

function drawChart(box) {
  const c = charts[box.dataset.chart], el = box.querySelector('.plot');
  const { x, series, fmt = String, label = String } = c, W = el.clientWidth, H = c.height || 220;
  const all = series.flatMap((s) => s.v).filter((v) => v != null);
  const ends = series.length > 1;
  const [lo, hi] = c.range || [c.bar ? 0 : Math.min(...all), Math.max(...all)];
  const ys = c.range ? ticks(lo, hi, c.step).filter((v) => v >= lo && v <= hi) : ticks(lo, hi, c.step);
  const y0 = c.range ? lo : ys[0], y1 = c.range ? hi : ys.at(-1);
  const L = 12 + Math.max(...ys.map((v) => fmt(v).length)) * 8, R = ends ? 40 : 14, T = 12, B = 24;
  const band = (W - L - R) / x.length;
  const X = (i) => (c.bar || x.length === 1 ? L + band * (i + 0.5) : L + 8 + ((W - L - R - 16) * i) / (x.length - 1));
  const Y = (v) => { const t = (v - y0) / (y1 - y0 || 1); return T + (H - T - B) * (c.flip ? t : 1 - t); };
  const every = Math.ceil(46 / Math.max(1, X(1) - X(0)));
  const xt = x.map((v, i) => [i, c.tick ? c.tick(i) : i % every ? '' : label(v)]).filter((t) => t[1]);
  let g = ys.map((v) => `<line class="${v === c.base ? 'base' : 'grid'}" x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${L - 6}" y="${Y(v) + 4}" text-anchor="end">${esc(fmt(v))}</text>`).join('');
  g += xt.map(([i, t]) => `<text x="${X(i)}" y="${H - 6}" text-anchor="middle">${esc(t)}</text>`).join('');
  if (c.bar) {
    const w = Math.min(24, Math.max(3, band - 2));
    series[0].v.forEach((v, i) => {
      if (!v) return;
      const h = Y(0) - Y(v), r = Math.min(4, h, w / 2), a = X(i) - w / 2;
      g += `<path class="bar" data-i="${i}" fill="var(--s${series[0].slot})" d="M${a} ${Y(0)}v${r - h}q0 ${-r} ${r} ${-r}h${w - 2 * r}q${r} 0 ${r} ${r}v${h - r}z"/>`;
    });
  } else {
    series.forEach((s, n) => {
      let d = '', pen = false;
      s.v.forEach((v, i) => { if (v == null) pen = false; else { d += `${pen ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`; pen = true; } });
      const dots = x.length <= 40 && !ends ? s.v.map((v, i) => (v == null ? '' : `<circle cx="${X(i)}" cy="${Y(v)}" r="4" fill="var(--s${s.slot})"/>`)).join('') : '';
      g += `<g class="line" data-n="${n}"><path d="${d}" stroke="var(--s${s.slot})"/>${dots}</g>`;
    });
    if (ends) {     // 線の右端に名前。重なる分は上下にずらし、細い線でつなぐ
      const last = series.map((s, n) => ({ n, s, at: Y(s.v.at(-1)) })).sort((a, b) => a.at - b.at);
      const gap = 14;
      last.forEach((e, i) => { e.y = i ? Math.max(e.at, last[i - 1].y + gap) : e.at; });
      const over = last.at(-1).y - (H - B + 4);
      if (over > 0) { last.at(-1).y -= over; for (let i = last.length - 2; i >= 0; i--) last[i].y = Math.min(last[i].y, last[i + 1].y - gap); }
      g += last.map((e) => `<g class="end" data-n="${e.n}"><path class="lead" d="M${X(x.length - 1) + 2} ${e.at}L${W - 22} ${e.y}"/><text class="name" x="${W - 18}" y="${e.y + 4}">${esc(e.s.short)}</text></g>`).join('');
    }
  }
  el.innerHTML = `<svg width="${W}" height="${H}" aria-hidden="true">${g}<g class="cursor"></g></svg><div class="tip" hidden></div>`;
  const cur = el.querySelector('.cursor'), tip = el.querySelector('.tip');
  let at = null;
  const show = (i) => {
    at = i;
    el.querySelectorAll('.bar').forEach((b) => b.classList.toggle('on', +b.dataset.i === i));
    tip.hidden = i == null;
    if (i == null) { cur.innerHTML = ''; return; }
    const rows = series.map((s) => [s, s.v[i]]).filter((r) => r[1] != null);
    if (ends) rows.sort((a, b) => (c.flip ? a[1] - b[1] : b[1] - a[1]));
    cur.innerHTML = c.bar ? '' : `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}"/>` + rows.map(([s, v]) => `<circle cx="${X(i)}" cy="${Y(v)}" r="5" fill="var(--s${s.slot})"/>`).join('');
    tip.innerHTML = `<div class="muted">${esc(label(x[i]))}</div>${rows.map(([s, v]) => `<div>${ends ? `<i style="background:var(--s${s.slot})"></i>` : ''}<b>${esc(fmt(v))}</b> ${esc(s.name)}</div>`).join('') || '<div>なし</div>'}`;
    const w = tip.offsetWidth;
    tip.style.left = `${X(i) + 12 + w > W ? Math.max(0, X(i) - 12 - w) : X(i) + 12}px`;
  };
  const near = (e) => { const p = e.clientX - el.getBoundingClientRect().left, s = X(1) - X(0) || 1; return Math.max(0, Math.min(x.length - 1, Math.round((p - X(0)) / s))); };
  el.onpointermove = el.onpointerdown = (e) => show(near(e));
  el.onpointerleave = el.onblur = () => show(null);
  el.onkeydown = (e) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step) return;
    e.preventDefault();
    show(Math.max(0, Math.min(x.length - 1, at == null ? (step > 0 ? 0 : x.length - 1) : at + step)));
  };
  focusLine(box);
}
// 凡例を押すと、その線だけを目立たせる
function focusLine(box) {
  const { on } = charts[box.dataset.chart];
  box.querySelectorAll('[data-line]').forEach((b) => b.setAttribute('aria-pressed', on === +b.dataset.line));
  box.querySelectorAll('.line, .end').forEach((g) => g.classList.toggle('dim', on != null && on !== +g.dataset.n));
}
const drawCharts = () => document.querySelectorAll('.chart').forEach(drawChart);
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-line]');
  if (!b) return;
  const box = b.closest('.chart'), c = charts[box.dataset.chart], n = +b.dataset.line;
  c.on = c.on === n ? null : n;
  focusLine(box);
});
let wide = innerWidth;
addEventListener('resize', () => { if (innerWidth !== wide) { wide = innerWidth; drawCharts(); } });
