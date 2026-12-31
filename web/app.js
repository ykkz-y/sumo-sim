const $ = (id) => document.getElementById(id);
const narrow = matchMedia("(max-width: 700px)");

// ---------------------------------------------------------------- Worker とのやりとり

const BOOT_TRIES = 4;
const waiting = new Map();
let worker;
let lastId = 0;

function call(fn, args = [], times = 1) {
  return new Promise((resolve, reject) => {
    waiting.set(++lastId, { resolve, reject });
    worker.postMessage({ id: lastId, fn, args, times });
  });
}

function showError(message) {
  $("status").textContent = `エラー: ${message}`;
}

// 起動に失敗したまま進めないときは、再読み込みを促す
function bootFailed(message) {
  showError(message);
  $("reload").hidden = false;
}

$("reload").addEventListener("click", () => location.reload());

// 計算用の Worker を起動する。通信の一時的な失敗に備え、間をあけて Worker ごと作り直す
function boot(tries = 1) {
  let settled = false; // この Worker の起動の成否が決まったか
  const failed = (message) => {
    if (settled) return;
    settled = true;
    worker.terminate();
    if (tries >= BOOT_TRIES) {
      bootFailed(`${message} 通信環境を確認して、再読み込みしてください。`);
      return;
    }
    $("status").textContent = `読み込みをやり直しています…(${tries + 1}回目)`;
    setTimeout(() => boot(tries + 1), 1000 * tries);
  };
  worker = new Worker("worker.js", { type: "module" });
  worker.onmessage = ({ data }) => {
    if (data.type === "error") {
      failed(`読み込みに失敗しました(${data.message})。`);
    } else if (data.type === "ready") {
      settled = true;
      start(performance.now()).catch((e) => bootFailed(e.message));
    } else {
      receive(data);
    }
  };
  worker.onerror = () => {
    if (settled) showError("計算の処理で問題が起きました。再読み込みしてください。");
    else failed("読み込みに失敗しました。");
  };
}

function receive(data) {
  if (data.type === "progress") {
    $("status").textContent = `進行中… ${data.done}/${data.times}場所 (${data.name})`;
  } else {
    const { resolve, reject } = waiting.get(data.id);
    waiting.delete(data.id);
    if (data.error) reject(new Error(data.error));
    else resolve({ result: data.result, ms: data.ms });
  }
}

const query = async (fn, ...args) => (await call(fn, args)).result;

// ---------------------------------------------------------------- 部品

function el(tag, props = {}, children = []) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

// ブラウザは文字が少し大きいので、PC 版の幅では切れる列を広げる(画面が広いとき / 狭いとき)
const WIDER = { note: 250 };
const WIDER_NARROW = { rank: 108, b: 172, note: 250 };

// 表。列の幅は PC 版の指定で固定し、中身の長さで動かないようにする。
// 狭い画面では、mobile にある列をその順で左に寄せる
function makeTable(name, rows, { onRow, onHead, sort, selected } = {}) {
  let columns = meta.columns[name].map(([id, title, width, anchor], index) => ({ id, title, width, anchor, index }));
  const mobile = meta.mobile[name];
  if (narrow.matches && mobile) {
    const first = Object.keys(mobile).map((id) => columns.find((c) => c.id === id));
    first.forEach((c) => (c.width = mobile[c.id]));
    columns = [...first, ...columns.filter((c) => !(c.id in mobile))];
  }
  const wider = narrow.matches ? WIDER_NARROW : WIDER;
  const widths = columns.map((c) => Math.max(c.width, wider[c.id] ?? 0) + 14);
  const table = el("table", {}, [
    el("colgroup", {}, widths.map((w) => {
      const col = el("col");
      col.style.width = `${w}px`;
      return col;
    })),
    el("thead", {}, [el("tr", {}, columns.map((c) => {
      const mark = sort && sort.col === c.id ? (sort.desc ? "▼" : "▲") : "";
      const th = el("th", { textContent: c.title + mark, className: c.anchor });
      if (onHead) {
        th.classList.add("click");
        th.addEventListener("click", () => onHead(c.id));
      }
      return th;
    }))]),
    el("tbody", {}, rows.map((row) => {
      const tr = el("tr", { className: row.cls }, columns.map((c) =>
        el("td", { textContent: row.cells[c.index], className: c.anchor })));
      if (row.id === selected) tr.classList.add("selected");
      if (onRow) {
        tr.classList.add("click");
        tr.addEventListener("click", (e) => onRow(row, columns[e.target.cellIndex]?.id, tr));
      }
      return tr;
    })),
  ]);
  table.style.width = `${widths.reduce((a, b) => a + b, 0)}px`;
  return table;
}

function select(choices, value, onChange) {
  const box = el("select", {}, choices.map(([v, text]) => el("option", { value: v, textContent: text })));
  box.value = value ?? "";
  box.addEventListener("change", () => onChange(box.value));
  return box;
}

// ダイアログを出し、押したボタンの value を返す。Esc で閉じたら ""(required なら開き直す)。
// close イベントは次の描画まで届かないことがあるので、ボタンの結果は押した時点で返す
function runDialog(dialog, { focus, required = false } = {}) {
  const form = dialog.querySelector("form");
  return new Promise((resolve) => {
    const open = () => {
      dialog.showModal();
      focus?.focus();
    };
    const finish = (value) => {
      form.removeEventListener("submit", onSubmit);
      dialog.removeEventListener("close", onClose);
      resolve(value);
    };
    const onSubmit = (e) => {
      e.preventDefault();
      dialog.close();
      finish(e.submitter?.value ?? "");
    };
    const onClose = () => {
      if (dialog.open) return; // 前に出したときの通知が遅れて届いた
      if (required) open();
      else finish("");
    };
    form.addEventListener("submit", onSubmit);
    dialog.addEventListener("close", onClose);
    open();
  });
}

function tabButtons(items, current, onSelect) {
  return items.map(([key, title]) => {
    const b = el("button", { textContent: title });
    b.setAttribute("aria-selected", key === current);
    b.addEventListener("click", () => onSelect(key));
    return b;
  });
}

// ---------------------------------------------------------------- メイン画面

const TABS = [["makuuchi", "幕内"], ["bouts", "取組結果"], ["juryo", "十両"], ["news", "ニュース"],
  ["records", "記録"], ["meikan", "力士名鑑"]];
const RECORDS = [["yusho", "歴代優勝"], ["yokozuna", "歴代横綱"], ["era", "横綱の時代"], ["ozeki", "歴代大関"],
  ["annual", "年間最多勝"], ["ranking", "ランキング"], ["past", "過去の番付"]];

let meta = null;
const ui = {
  tab: "makuuchi", sub: "yusho", boutMode: "day", day: null, rikishi: null,
  era: "すべて", ranking: "優勝回数", past: null, filter: "", retired: false,
};
let renderCount = 0;

function setBusy(busy) {
  document.querySelectorAll("button.act").forEach((b) => (b.disabled = busy));
}

// ファイル名と、ファイルに保存していない印(*)。PC 版の題名と同じ
function showFileName() {
  const name = `${fileName ?? "未保存"}${dirty ? " *" : ""}`;
  $("file-name").textContent = name;
  document.title = `大相撲シミュレーター - ${name}`;
}

// 画面を作り直す。keepControls なら絞り込みなどの操作欄は残す(入力中の欄を作り直さないため)
async function render(keepControls = false) {
  const count = ++renderCount;
  const data = await query("screen", JSON.stringify(ui));
  if (count !== renderCount) return; // 後から頼んだ分が先
  $("status").textContent = data.status + (autosaved ? " [自動保存済]" : "");
  $("next").textContent = data.next;
  showFileName();
  $("tabs").replaceChildren(...tabButtons(TABS, ui.tab, (tab) => change({ tab })));
  $("subtabs").replaceChildren(...(ui.tab === "records"
    ? tabButtons(RECORDS, ui.sub, (sub) => change({ sub })) : []));
  if (!keepControls) $("controls").replaceChildren(...controls(data));
  $("note").textContent = data.text ?? "";
  $("content").replaceChildren(content(data));
}

function change(patch, keepControls = false) {
  Object.assign(ui, patch);
  if (!keepControls) $("content").scrollTo(0, 0);
  render(keepControls).catch((e) => showError(e.message));
}

// 操作の説明(PC 版と同じく、狭い画面では出さない)
const tip = (text) => el("span", { className: "tip", textContent: text });

function controls(data) {
  if (ui.tab === "bouts") {
    const radio = (mode, text) => {
      const input = el("input", { type: "radio", name: "boutMode", checked: ui.boutMode === mode });
      input.addEventListener("change", () => change({ boutMode: mode }));
      return el("label", {}, [input, text]);
    };
    const days = Array.from({ length: data.days }, (_, i) => [i + 1, `${i + 1}日目`]);
    ui.rikishi = data.rikishi;
    return [
      radio("day", "日別"),
      select(days, data.day || "", (v) => change({ day: Number(v), boutMode: "day" })),
      tip("の取組(下ほど後半、最後が結びの一番)"),
      radio("rikishi", "力士別"),
      select(data.choices, data.rikishi, (v) => change({ rikishi: Number(v), boutMode: "rikishi" })),
      tip("の15日間"),
    ];
  }
  if (ui.tab === "records") {
    if (ui.sub === "era") {
      return [select(meta.eras.map((n) => [n, n]), ui.era, (era) => change({ era })),
        tip("(行を選ぶと、その期間の最初の場所の番付へ)")];
    }
    if (ui.sub === "ranking") {
      return [select(meta.rankings.map((n) => [n, n]), ui.ranking, (ranking) => change({ ranking }))];
    }
    if (ui.sub === "past") return [select(data.choices, data.past, (v) => change({ past: Number(v) }))];
  }
  if (ui.tab === "meikan") {
    const input = el("input", { type: "search", value: ui.filter, placeholder: "四股名・よみ", size: 12 });
    input.addEventListener("input", () => change({ filter: input.value }, true));
    const check = el("input", { type: "checkbox", checked: ui.retired });
    check.addEventListener("change", () => change({ retired: check.checked }, true));
    return [el("label", {}, ["絞り込み ", input]), el("label", {}, [check, "引退力士も表示"]),
      tip("(行を選ぶと詳細・編集)")];
  }
  return [];
}

function content(data) {
  if (ui.tab === "news") return el("div", { id: "news", textContent: data.news.join("\n") });
  const open = (row) => row.open !== null && openDetail(row.open);
  if (ui.tab === "makuuchi" || ui.tab === "juryo") return makeTable("banzuke", data.rows, { onRow: open });
  if (ui.tab === "meikan") return makeTable("meikan", data.rows, { onRow: open });
  if (ui.tab === "bouts") {
    if (ui.boutMode === "rikishi") return makeTable("bout", data.rows, { onRow: open });
    // 日別の行は、押した側(東西)の力士の15日間へ
    return makeTable("bouts", data.rows, {
      onRow: (row, col) => {
        const [, east, west] = row.id.split("-");
        if (!west) return;
        change({ rikishi: Number(["wm", "ww", "wn", "wr"].includes(col) ? west : east), boutMode: "rikishi" });
      },
    });
  }
  if (ui.sub === "era") {
    // 期間の最初の場所を「過去の番付」で開く
    return makeTable("era", data.rows, {
      onRow: (row) => {
        const basho = Number(row.id.slice(1));
        if (basho < data.done) change({ sub: "past", past: basho });
      },
    });
  }
  return makeTable(ui.sub, data.rows, { onRow: open });
}

// ---------------------------------------------------------------- 力士の詳細

const detail = {
  stack: [], // 開いた力士の状態。「戻る」で1つ前へ
  get top() { return this.stack.at(-1); },
};

async function openDetail(id) {
  detail.stack.push({ id, tab: "career", career: null, sort: { col: "n", desc: true }, opponent: null });
  // 長い計算の途中は中身が届くまで待つので、前の力士の内容は消しておく
  ["detail-head", "detail-tabs", "detail-side", "detail-body"].forEach((n) => $(n).replaceChildren());
  $("detail-head").textContent = "読み込み中…";
  $("detail").hidden = false;
  document.querySelector("#detail .window").scrollTop = 0;
  await renderDetail();
}

function closeDetail(all) {
  detail.stack.splice(all ? 0 : -1);
  $("detail").hidden = !detail.stack.length;
  if (detail.stack.length) renderDetail();
}

// 上の表(経歴・対戦相手)と、選んだ行の取組を出す下の表
function split(upper, head, lower) {
  return [el("div", { className: "upper" }, [upper]), el("div", { className: "subhead", textContent: head }),
    el("div", { className: "lower" }, lower ? [lower] : [])];
}

async function renderDetail() {
  const state = detail.top;
  if (!state) return; // 編集の反映を待つ間に閉じた
  const data = await query("detail", state.id);
  const open = (row) => row.open !== null && openDetail(row.open);
  // 広い画面では PC 版と同じく能力を左に出し続けるので、タブにはしない
  if (!narrow.matches && state.tab === "abil") state.tab = "career";
  let body;
  if (state.tab === "abil") {
    body = [el("div", { className: "upper" }, [makeTable("abil", data.abil)])];
  } else if (state.tab === "career") {
    state.career ??= data.career[0]?.id ?? null;
    let bouts = { head: "まだ場所の記録がありません", rows: null };
    if (state.career !== null) bouts = await query("career_bouts", state.id, state.career);
    body = split(
      makeTable("career", data.career, {
        selected: state.career,
        onRow: (row) => { state.career = row.id; renderDetail(); },
      }),
      bouts.head, bouts.rows && makeTable("bout", bouts.rows, { onRow: open }));
  } else {
    const rows = await query("h2h", state.id, state.sort.col, state.sort.desc);
    state.opponent ??= rows[0]?.id ?? null;
    let bouts = { head: "対戦の記録はまだありません", rows: null };
    if (state.opponent !== null) bouts = await query("h2h_bouts", state.id, Number(state.opponent));
    body = split(
      makeTable("h2h", rows, {
        sort: state.sort,
        selected: state.opponent,
        onHead: (col) => {
          const desc = col === state.sort.col ? !state.sort.desc : !["name", "rank", "best"].includes(col);
          state.sort = { col, desc };
          renderDetail();
        },
        // 選んである相手をもう一度押すと、相手の詳細を開く
        onRow: (row) => {
          if (row.id === state.opponent) open(row);
          else { state.opponent = row.id; renderDetail(); }
        },
      }),
      bouts.head, bouts.rows && makeTable("h2h_bout", bouts.rows));
    body.unshift(el("div", { className: "subhead", textContent:
      `${data.h2hHead}  見出しで並べ替え、選んだ行をもう一度押すと相手の詳細` }));
  }
  if (state !== detail.top) return; // 読み込んでいる間に閉じた・移った
  const scroll = [...$("detail-body").querySelectorAll(".upper, .lower")].map((n) => [n.scrollTop, n.scrollLeft]);
  $("detail-head").textContent = data.head;
  const tabs = [["career", "場所別成績"], ["h2h", "対戦成績"]];
  if (narrow.matches) tabs.push(["abil", "能力"]);
  $("detail-tabs").replaceChildren(...tabButtons(tabs, state.tab, (tab) => { state.tab = tab; renderDetail(); }));
  $("detail-side").replaceChildren(...(narrow.matches ? [] : [makeTable("abil", data.abil)]));
  const same = $("detail-body").dataset.key === `${state.id}/${state.tab}`;
  $("detail-body").dataset.key = `${state.id}/${state.tab}`;
  $("detail-body").replaceChildren(...body);
  if (same) { // 行を選び直しただけなら、表の位置を保つ
    $("detail-body").querySelectorAll(".upper, .lower").forEach((n, i) => {
      if (scroll[i]) [n.scrollTop, n.scrollLeft] = scroll[i];
    });
  }
}

$("back").addEventListener("click", () => closeDetail(false));
$("close").addEventListener("click", () => closeDetail(true));
document.addEventListener("keydown", (e) => {
  // 編集の入力欄を Esc で閉じるときは、下の詳細まで閉じない
  if (e.key === "Escape" && detail.stack.length && !$("editor").open) closeDetail(false);
});

// ---------------------------------------------------------------- 力士の編集と追加

// 入力欄を出し、OK なら apply(values) で反映する。apply がエラーを返す間は閉じない。
// 反映したら true、キャンセルなら false
function editForm({ title, values }, apply) {
  const field = (key, props = {}) =>
    el("input", { name: key, value: values[key], autocomplete: "off", ...props });
  const style = select(meta.styles.map((s) => [s, s]), values.style, () => {});
  style.name = "style";
  const basic = meta.editFields.flatMap(([key, label]) =>
    [el("label", { textContent: label, htmlFor: `f-${key}` }),
      field(key, { id: `f-${key}`, inputMode: ["shikona", "yomi", "shusshin"].includes(key) ? "text" : "decimal" })]);
  const abil = meta.abils.flatMap(([key, label]) => [el("span", { textContent: label }),
    ...[["3", "現在"], ["4", "素質"]].map(([n, kind]) => field(n + key,
      { type: "number", min: 1, max: 100, ariaLabel: `${label}の${kind}` }))]);
  $("editor-title").textContent = title;
  $("editor-error").textContent = "";
  $("editor-fields").replaceChildren(
    el("div", { className: "grid basic" }, [...basic, el("span", { textContent: "型" }), style]),
    el("div", { className: "grid abil" }, [el("span", { textContent: "能力 (1〜100)" }),
      el("span", { textContent: "現在" }), el("span", { textContent: "素質" }), ...abil]));
  $("editor").showModal();

  return new Promise((resolve) => {
    let applying = false;
    const finish = (applied) => {
      $("editor-form").removeEventListener("submit", onSubmit);
      $("editor-cancel").removeEventListener("click", onCancel);
      $("editor").removeEventListener("close", onClose);
      $("editor").close();
      resolve(applied);
    };
    const onSubmit = async (e) => {
      e.preventDefault();
      if (applying) return; // 続けて押しても1回だけ反映する
      applying = true;
      const input = JSON.stringify(Object.fromEntries(new FormData($("editor-form"))));
      const result = await apply(input);
      applying = false;
      if (result?.error) $("editor-error").textContent = result.error;
      else finish(true);
    };
    const onCancel = () => {
      if (!applying) finish(false);
    };
    const onClose = () => {
      if (!$("editor").open && !applying) finish(false); // Esc で閉じた
    };
    $("editor-form").addEventListener("submit", onSubmit);
    $("editor-cancel").addEventListener("click", onCancel);
    $("editor").addEventListener("close", onClose);
  });
}

// 世界を書き換えた後の保存状態と画面の更新
async function edited(note) {
  dirty = unsaved = true;
  autosaved = false;
  note = await autosave(note);
  await render();
  $("info").textContent = note;
}

$("edit").addEventListener("click", async () => {
  const id = detail.top.id;
  if (await editForm(await query("edit_form", id), (values) => query("edit_apply", id, values))) {
    await edited("力士を書き換えました");
    await renderDetail();
  }
});

$("add").addEventListener("click", async () => {
  const form = await query("add_form");
  if (form.error) {
    await ask(form.error, "閉じる", "戻る", { title: "力士を追加" });
  } else if (await editForm(form, (values) => query("add_apply", values))) {
    await edited("力士を追加しました");
  } else {
    await query("add_cancel");
  }
});

// ---------------------------------------------------------------- 保存と読み込み

let dirty = false; // ファイルに保存していない進行がある(破棄する前に確かめる)
let unsaved = false; // 自動保存にもファイルにも残っていない(ページを閉じる前に確かめる)
let autosaved = false; // 今の状態が自動保存されている
let fileName = null; // 開いているか保存したセーブデータの名前
let fileHandle = null; // そのファイルに直接書き込めるときの参照

// 画面内の確認。focus は最初に選んでおく側。required なら答えるまで閉じない
async function ask(text, yes, no, { title = "", focus = "yes", required = false } = {}) {
  $("ask-title").textContent = title;
  $("ask-text").textContent = text;
  $("ask-yes").textContent = yes;
  $("ask-no").textContent = no;
  return await runDialog($("ask"), { focus: $(`ask-${focus}`), required }) === "yes";
}

const confirmDiscard = async () =>
  !dirty || ask("ファイルに保存していない進行があります。破棄してよろしいですか?", "破棄する", "やめる");

// 読み込みや新しい世界の後は、選択と開いている詳細を最初の状態に戻す
async function replaced(message) {
  Object.assign(ui, { day: null, rikishi: null, past: null });
  closeDetail(true);
  dirty = unsaved = false;
  await render();
  $("content").scrollTo(0, 0);
  $("info").textContent = message;
}

// ファイル操作のあいだはボタンを止め、失敗したら画面に出して今の世界を続ける
async function fileAction(label, action) {
  setBusy(true);
  $("info").textContent = `${label}中…`;
  try {
    await action();
  } catch (e) {
    $("info").textContent = "";
    await fileError(label, e);
  }
  setBusy(false);
}

// ファイルを直接読み書きできるブラウザ(PC の Chrome と Edge)では PC 版と同じように上書き保存する。
// それ以外では、読み込みはファイル選択、保存はダウンロードになる
const canPick = () => "showSaveFilePicker" in window;
const FILE_TYPES = [{ description: "セーブデータ", accept: { "application/json": [".json"] } }];

function defaultName() {
  const stamp = new Date().toLocaleString("sv-SE").replace(/\D/g, ""); // YYYYMMDDHHMMSS
  return `sumo_save_${stamp}.json`;
}

// ファイルの選択画面を出す。取り消されたら null
async function pick(show) {
  try {
    return await show();
  } catch (e) {
    if (e.name === "AbortError") return null;
    throw e;
  }
}

async function askName(value) {
  $("namer-input").value = value;
  const answer = runDialog($("namer"), { focus: $("namer-input") });
  $("namer-input").select();
  if (await answer !== "ok") return null;
  const name = $("namer-input").value.trim();
  return !name || name.toLowerCase().endsWith(".json") ? name : `${name}.json`;
}

const fileError = (label, e) => ask(`${label}に失敗しました。\n${e.message}`, "閉じる", "戻る");

// asNew なら名前を付けて保存。そうでなければ、開いているファイルに上書きする
async function save(asNew) {
  let handle = fileHandle;
  let name = fileName;
  setBusy(true); // 選択画面や許可を待つ間に、進めたり保存を重ねたりできないようにする
  try {
    // 選択画面と書き込みの許可は、押した直後でないと出せないので、世界の書き出しより先に済ませる
    if (asNew || !name) {
      if (canPick()) {
        handle = await pick(() => showSaveFilePicker({ suggestedName: name ?? defaultName(), types: FILE_TYPES }));
        name = handle?.name;
      } else {
        handle = null;
        name = await askName(name ?? defaultName());
      }
      if (!name) {
        setBusy(false);
        return;
      }
    } else if (handle && await handle.requestPermission({ mode: "readwrite" }) !== "granted") {
      throw new Error("ファイルへの書き込みが許可されませんでした");
    }
  } catch (e) {
    await fileError("保存", e);
    setBusy(false);
    return;
  }
  await fileAction("保存", async () => {
    const blob = await query("export");
    if (handle) {
      const out = await handle.createWritable();
      await out.write(blob);
      await out.close();
    } else {
      const link = el("a", { href: URL.createObjectURL(blob), download: name });
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
    }
    [fileHandle, fileName] = [handle, name];
    dirty = unsaved = false;
    showFileName();
    $("info").textContent = `${name} を保存しました`;
  });
}

function importFile(file, handle) {
  return fileAction("読み込み", async () => {
    await query("import", file);
    [fileHandle, fileName] = [handle, file.name];
    autosaved = false;
    await replaced(`${file.name} を読み込みました`);
  });
}

async function openFile() {
  if (!await confirmDiscard()) return;
  if (!canPick()) {
    $("file").click();
    return;
  }
  let handle;
  let file;
  setBusy(true);
  try {
    handle = await pick(async () => (await showOpenFilePicker({ types: FILE_TYPES }))[0]);
    file = await handle?.getFile();
  } catch (e) {
    await fileError("読み込み", e);
  }
  if (file) await importFile(file, handle);
  else setBusy(false);
}

$("save").addEventListener("click", () => save(false));
$("save-as").addEventListener("click", () => save(true));
$("load").addEventListener("click", openFile);

$("file").addEventListener("change", () => {
  const file = $("file").files[0];
  $("file").value = ""; // 同じファイルをもう一度選べるようにする
  if (file) importFile(file, null);
});

// Ctrl+S で保存、Ctrl+O で読み込み(Mac は ⌘)。ブラウザの「ページを保存」などは出さない
document.addEventListener("keydown", (e) => {
  const key = e.key.toLowerCase();
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || (key !== "s" && key !== "o")) return;
  e.preventDefault();
  if (e.repeat || $("save").disabled || detail.stack.length || document.querySelector("dialog[open]")) return;
  if (key === "s") save(false);
  else openFile();
});

$("new").addEventListener("click", async () => {
  if (!await confirmDiscard()) return;
  fileAction("作成", async () => {
    await query("new_world");
    [fileHandle, fileName] = [null, null];
    autosaved = false;
    await replaced("新しい世界を始めました");
  });
});

addEventListener("beforeunload", (e) => {
  if (unsaved) e.preventDefault();
});

// ---------------------------------------------------------------- 進行

// 1場所ぶんまでの進行。番付発表で昇進候補が出たら諮問する。戻り値は計算にかかった時間(答えを待つ時間は除く)
async function advanceAsking(fn) {
  let { result: question, ms } = await call("start", [fn]);
  while (question) {
    const q = question; // worker.js が JSON を読み取ったあとの値
    const ok = await ask(q.message, "昇進させる", "見送る",
      { title: q.title, focus: q.recommended ? "yes" : "no", required: true });
    const next = await call("answer", [ok]);
    question = next.result;
    ms += next.ms;
  }
  return ms;
}

// 場所が終わっていれば自動保存する。戻り値は画面に出す文(失敗したら note の代わりにその旨)
async function autosave(note) {
  try {
    autosaved = await query("autosave");
    if (autosaved) unsaved = false;
    return note;
  } catch (e) {
    return `自動保存できませんでした(${e.message})`;
  }
}

async function advance(fn, times) {
  setBusy(true);
  try {
    const announce = fn === "step_day" && $("next").textContent === "番付発表へ";
    // 何年もまとめて進めるときは諮問せず、目安どおりに決める
    const ms = times > 1 ? (await call(fn, [], times)).ms : await advanceAsking(fn);
    ui.day = null;
    if (announce) ui.tab = "news"; // 番付発表のニュースを見せる
    dirty = unsaved = true;
    autosaved = false;
    const note = await autosave(`計算 ${(ms / 1000).toFixed(2)}秒`);
    await render();
    $("info").textContent = note;
    setBusy(false);
  } catch (e) {
    showError(e.message);
  }
}

async function start(loadedAt) {
  meta = await query("meta");
  let note = `読み込み ${(loadedAt / 1000).toFixed(1)}秒`;
  let resumed = false;
  try {
    const saved = await query("peek");
    const when = saved && new Date(saved.when).toLocaleString("ja-JP", { dateStyle: "short", timeStyle: "short" });
    if (saved && await ask(`${saved.name} 終了時点の自動保存があります(${when} 保存)。\n\n続きから遊びますか?`,
      "続きから遊ぶ", "新しい世界を始める")) {
      $("status").textContent = "自動保存を読み込んでいます…";
      await query("resume");
      resumed = autosaved = true;
    }
  } catch (e) {
    note = `自動保存を読み込めませんでした(${e.message})`;
  }
  if (!resumed) await query("new_world");
  await render();
  $("info").textContent = note;
  setBusy(false);
  narrow.addEventListener("change", () => {
    render();
    if (detail.top) renderDetail();
  });
}

// スマホのメニュー。中のボタンか、メニューの外を押すと閉じる
function openMenu(open) {
  $("menu").classList.toggle("open", open);
  $("menu-button").setAttribute("aria-expanded", open);
}

$("menu-button").addEventListener("click", () => openMenu(!$("menu").classList.contains("open")));
document.addEventListener("click", (e) => {
  const inside = e.target.closest("#menu") && !e.target.closest("button");
  if (!inside && !e.target.closest("#menu-button")) openMenu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") openMenu(false);
});

// PC 版と同じく 1〜100 年に収める。空や数字以外なら何もしない
$("run-years").addEventListener("click", () => {
  const years = Math.trunc($("years").valueAsNumber);
  if (Number.isNaN(years)) return;
  $("years").value = Math.max(1, Math.min(100, years));
  advance("finish_basho", Number($("years").value) * 6);
});

document.querySelectorAll("button[data-fn]").forEach((b) =>
  b.addEventListener("click", () => advance(b.dataset.fn, Number(b.dataset.times || 1))));

boot();
