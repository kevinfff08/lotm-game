// 诡秘百科窗口页面：所有数据都由 Python 一侧整理好，这里只负责显示、跳转与前进后退。
"use strict";

const view = document.getElementById("view");
const topbar = document.getElementById("topbar");
let api = null;
let home = null;
const past = [];
const future = [];
let here = null;

// ── 工具 ─────────────────────────────────────────────────────

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function refAttr(ref) {
  return esc(JSON.stringify(ref));
}

function segs(parts) {
  return (parts || []).map((p) => (p.r ? `<a class="link" data-ref="${refAttr(p.r)}">${esc(p.t)}</a>` : esc(p.t))).join("");
}

function plain(parts) {
  return (parts || []).map((p) => p.t).join("");
}

async function call(name, ...args) {
  const result = await api[name](...args);
  if (result && typeof result === "object" && "error" in result) {
    toast(result.error);
    return null;
  }
  return result;
}

function toast(message) {
  document.querySelector(".toast-box")?.remove();
  const box = document.createElement("div");
  box.className = "toast-box panel";
  box.textContent = message;
  document.body.appendChild(box);
  setTimeout(() => box.remove(), 3500);
}

function heading(title) {
  return title ? `<h3 class="heading">${esc(title)}</h3>` : "";
}

// 一张条目卡片；detail 给出时代替简介显示（已是可以直接写入页面的内容）
function card(item, extraClass = "", detail = "") {
  return `<div class="card panel ${extraClass}" data-ref="${refAttr(item.ref)}">
    ${item.note ? `<span class="note">${esc(item.note)}</span>` : ""}
    <div class="name">${esc(item.title)}</div>
    <div class="summary">${detail || esc(plain(item.summary))}</div></div>`;
}

// ── 导航 ─────────────────────────────────────────────────────

// 一条历史记录是 { type, key | ref | query, scroll, ui }：scroll 是离开时的滚动位置，
// ui 是离开时的页面内状态（筛选条件、页签、地图视角），后退、前进时按它们恢复。
// 当前页面把“取出页面内状态”的函数登记在 hooks.capture 上；挂了窗口级监听的页面
// 把清理函数登记在 hooks.teardown 上，离开时执行。
let hooks = {};
let navigating = false;

function snapshot() {
  return { ...here, scroll: view.scrollTop, ui: hooks.capture ? hooks.capture() : undefined };
}

// 取页面数据；取不到时返回 null，此时已经提示过原因
async function load(state) {
  if (state.type === "home") return { render: renderHome };
  if (state.type === "section") {
    const data = await call("section", state.key);
    return data && { render: (ui) => renderSection(state.key, data, ui) };
  }
  if (state.type === "entry") {
    const page = await call("entry", state.ref);
    return page && { render: () => renderEntry(page), anchor: page.anchor };
  }
  if (state.type === "search") {
    const data = await call("search", state.query);
    return data && { render: () => renderSearch(state.query, data) };
  }
  return null;
}

// 打开 state；打不开时留在原页面，原页面原样不动。commit 在换页前把离开的页面记入历史
async function show(state, commit) {
  if (navigating) return;
  navigating = true;
  try {
    const page = await load(state);
    if (!page) return;
    commit(here ? snapshot() : null);
    if (hooks.teardown) hooks.teardown();
    hooks = {};
    here = state;
    page.render(state.ui || {});
    renderTopbar();
    // 后退、前进回到离开时的位置；新打开的序列条目定位到那一阶序列
    if (state.scroll !== undefined) view.scrollTop = state.scroll;
    else if (page.anchor >= 0) jump(page.anchor);
    else view.scrollTop = 0;
  } finally {
    navigating = false;
  }
}

function go(state) {
  return show(state, (leaving) => {
    if (leaving) past.push(leaving);
    future.length = 0;
  });
}

function back() {
  if (!past.length) return;
  show(past[past.length - 1], (leaving) => {
    past.pop();
    future.push(leaving);
  });
}

function forward() {
  if (!future.length) return;
  show(future[future.length - 1], (leaving) => {
    future.pop();
    past.push(leaving);
  });
}

function renderTopbar() {
  if (!home || here.type === "home") {
    topbar.hidden = true;
    return;
  }
  topbar.hidden = false;
  const current = here.type === "section" ? here.key : "";
  topbar.innerHTML = `
    <span class="brand" data-home>${esc(home.title)}</span>
    <span class="history"><button class="btn" data-back ${past.length ? "" : "disabled"}>‹</button>
    <button class="btn" data-forward ${future.length ? "" : "disabled"}>›</button></span>
    <nav class="nav">${home.entrances.map((e) => `<button data-section="${e.key}" class="${e.key === current ? "active" : ""}">${esc(e.title)}</button>`).join("")}</nav>
    <input id="search" placeholder="搜索名称、别名或正文" value="${here.type === "search" ? esc(here.query) : ""}">`;
  topbar.querySelector("#search").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.target.value.trim()) go({ type: "search", query: event.target.value.trim() });
  });
}

document.addEventListener("click", (event) => {
  const target = event.target.closest("[data-ref],[data-section],[data-home],[data-back],[data-forward]");
  if (!target || target.disabled) return;
  if (target.dataset.ref) go({ type: "entry", ref: JSON.parse(target.dataset.ref) });
  else if (target.dataset.section) go({ type: "section", key: target.dataset.section });
  else if ("home" in target.dataset) go({ type: "home" });
  else if ("back" in target.dataset) back();
  else if ("forward" in target.dataset) forward();
});

document.addEventListener("keydown", (event) => {
  if (event.altKey && event.key === "ArrowLeft") back();
  if (event.altKey && event.key === "ArrowRight") forward();
});

document.addEventListener("mouseup", (event) => {
  if (event.button === 3) back();
  if (event.button === 4) forward();
});

// ── 首页 ─────────────────────────────────────────────────────

function renderHome() {
  const main = home.entrances.filter((e) => !e.minor);
  const minor = home.entrances.filter((e) => e.minor);
  view.innerHTML = `<div class="home">
    <div class="emblem-crown">${(home.emblems || []).map((e) => `<img src="assets/pathways/${esc(e)}.png" alt="">`).join("")}</div>
    <h1>${esc(home.title)}</h1>
    <div class="subtitle">${esc(home.subtitle)}</div>
    <input class="search" id="home-search" placeholder="搜索人物、途径、序列、地点、事件……">
    <div class="tiles">${main.map((e) => `<div class="tile panel" data-section="${e.key}">
      <span class="count">${e.count}</span><div class="name">${esc(e.title)}</div>
      <div class="summary">${esc(e.summary)}</div></div>`).join("")}</div>
    <div class="minor-links">${minor.map((e) => `<a class="link" data-section="${e.key}">${esc(e.title)}</a>（${e.count}）`).join("　")}</div>
    <div class="foot">${esc(home.disclaimer)}</div></div>`;
  view.querySelector("#home-search").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.target.value.trim()) go({ type: "search", query: event.target.value.trim() });
  });
}

// ── 入口页 ───────────────────────────────────────────────────

// 每个分区返回 { html, mount }：html 写入页面后立即执行 mount，绑定控件并按 ui 恢复页面内状态
const sections = {
  pathways(data) {
    const groups = data.groups.map((g) => `<div class="group panel">
      <div class="group-head"><a class="link heading" data-ref="${refAttr(g.ref)}">${esc(g.title)}</a>
        ${g.sefirah.length ? `<span class="muted">源质：${segs(g.sefirah)}</span>` : ""}
        <span class="summary">${esc(plain(g.summary))}</span></div>
      <div class="pathway-row">${g.pathways.map((p) => `<div class="pathway-tile" data-ref="${refAttr(p.ref)}">
        <img src="assets/pathways/${esc(p.emblem)}.png" alt=""><div class="name">${esc(p.title)}</div></div>`).join("")}</div></div>`).join("");
    return { html: `${groups}
      ${data.sefirot.length ? `${heading("源质")}<div class="cards">${data.sefirot.map((s) => card(s)).join("")}</div>` : ""}
      ${data.deities.length ? `${heading("外神")}<div class="cards">${data.deities.map((d) => card(d)).join("")}</div>` : ""}` };
  },

  people(data, ui) {
    const options = (list) => list.map((x) => `<option>${esc(x)}</option>`).join("");
    const mount = () => {
      const book = view.querySelector("#f-book");
      const pathway = view.querySelector("#f-pathway");
      const faction = view.querySelector("#f-faction");
      const core = view.querySelector("#f-core");
      const text = view.querySelector("#f-text");
      book.value = ui.book || "";
      pathway.value = ui.pathway || "";
      faction.value = ui.faction || "";
      core.checked = Boolean(ui.core);
      text.value = ui.text || "";
      const read = () => ({ book: book.value, pathway: pathway.value, faction: faction.value, core: core.checked, text: text.value });
      const apply = () => {
        const f = read();
        const words = f.text.trim();
        const shown = data.items.filter((p) =>
          (!f.book || p.books.includes(f.book)) && (!f.pathway || p.pathways.includes(f.pathway)) &&
          (!f.faction || p.factions.includes(f.faction)) && (!f.core || p.core) &&
          (!words || p.title.includes(words) || plain(p.summary).includes(words)));
        view.querySelector("#people").innerHTML = shown.map((p) => card(p, p.core ? "core" : "")).join("") || `<span class="muted">没有符合条件的人物</span>`;
      };
      view.querySelectorAll(".filters select, .filters input").forEach((el) => el.addEventListener("input", apply));
      apply();
      hooks.capture = read;
    };
    return { mount, html: `<div class="filters">
      <select id="f-book"><option value="">全部作品</option>${options(data.books)}</select>
      <select id="f-pathway"><option value="">全部途径</option>${options(data.pathways)}</select>
      <select id="f-faction"><option value="">全部势力</option>${options(data.factions)}</select>
      <label><input type="checkbox" id="f-core"> 只看核心人物 ✦</label>
      <input id="f-text" placeholder="筛选名称"></div>
      <div class="cards" id="people"></div>` };
  },

  factions(data) {
    return { html: data.kinds.map((k) => `${heading(k.kind)}<div class="cards">${k.items.map((f) => card(f)).join("")}</div>`).join("") };
  },

  history(data) {
    return { html: data.eras.map((era) => `<div class="era panel">
      <a class="link heading" data-ref="${refAttr(era.ref)}">${esc(era.title)}</a>
      <div class="muted">${esc(plain(era.summary))}</div>
      <ul class="timeline">${era.events.map((e) => `<li><span class="when">${esc(e.note)}</span>
        <span><a class="link" data-ref="${refAttr(e.ref)}">${esc(e.title)}</a>
        <span class="summary">　${esc(plain(e.summary))}</span></span></li>`).join("")}</ul></div>`).join("") };
  },

  things(data, ui) {
    const tabs = { artifacts: "封印物与神奇物品", creatures: "非凡生物", formulas: "魔药配方一览" };
    const mount = () => {
      let current = "";
      const open = (key) => {
        current = key;
        view.querySelectorAll(".tabs .btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === key));
        view.querySelectorAll("[data-pane]").forEach((p) => (p.hidden = p.dataset.pane !== key));
      };
      view.querySelectorAll(".tabs .btn").forEach((b) => b.addEventListener("click", () => open(b.dataset.tab)));
      open(ui.tab in tabs ? ui.tab : "artifacts");
      hooks.capture = () => ({ tab: current });
    };
    const list = (items) => items.map((x) => segs(x)).join("；") || `<span class="unknown">未知</span>`;
    return { mount, html: `<div class="tabs">${Object.entries(tabs).map(([k, v]) => `<button class="btn" data-tab="${k}">${v}</button>`).join("")}</div>
      <div data-pane="artifacts">${data.artifacts.map((k) => `${heading(k.kind)}<div class="cards">${k.items.map((a) => card(a)).join("")}</div>`).join("")}</div>
      <div data-pane="creatures"><div class="cards">${data.creatures.map((c) => card(c)).join("")}</div></div>
      <div data-pane="formulas">${data.formulas.map((f) => `${heading(f.title)}
        <table class="grid"><tr><th>序列</th><th>主材料</th><th>辅助材料</th></tr>
        ${f.rows.map((r) => `<tr><td><a class="link" data-ref="${refAttr(r.ref)}">${r.number}　${esc(r.title)}</a></td>
        <td>${list(r.main)}</td><td>${list(r.auxiliary)}</td></tr>`).join("")}</table>`).join("")}</div>` };
  },

  terms(data, ui) {
    const mount = () => {
      const input = view.querySelector("#f-term");
      input.value = ui.text || "";
      const apply = () => {
        const words = input.value.trim();
        view.querySelector("#terms").innerHTML = data.items.filter((t) => !words || t.title.includes(words) || plain(t.summary).includes(words)).map((t) => card(t)).join("")
          || `<span class="muted">没有符合条件的术语</span>`;
      };
      input.addEventListener("input", apply);
      apply();
      hooks.capture = () => ({ text: input.value });
    };
    return { mount, html: `<div class="filters"><input id="f-term" placeholder="筛选术语"></div><div class="cards" id="terms"></div>` };
  },
};

function renderSection(key, data, ui) {
  if (key === "map") {
    renderMap(data, ui);
    return;
  }
  const section = sections[key](data, ui);
  view.innerHTML = `<div class="page"><h2 class="section-title">${esc(data.title)}</h2>${section.html}</div>`;
  if (section.mount) section.mount();
}

// ── 地图 ─────────────────────────────────────────────────────

// 滚轮每滚一格（deltaY 约 100）放大 WHEEL_STEP 倍；按钮与双击放大 BUTTON_STEP 倍；最大放大到原图尺寸
const WHEEL_STEP = 1.5;
const BUTTON_STEP = 1.8;
const MAX_SCALE = 1;

function renderMap(data, ui) {
  const map = data.maps[0];
  if (!map) {
    view.innerHTML = `<div class="page"><h2 class="section-title">${esc(data.title)}</h2><div class="tree">${tree(data.tree)}</div></div>`;
    return;
  }
  const pins = data.pins.filter((p) => p.map === map.name);
  const years = pins.flatMap((p) => p.events.map((e) => e.year)).filter((y) => y);
  const minYear = Math.min(...years, 1349);
  const maxYear = Math.max(...years, 1368);
  view.innerHTML = `<div class="map-page">
    <div class="map-stage" id="stage">
      <div class="map-tools">
        <button class="btn" id="tools-toggle">筛选</button>
        <div class="tools-body" id="tools-body" hidden>
          <label><input type="checkbox" id="l-events" checked> 显示事件数</label>
          <label><input type="checkbox" id="l-factions"> 只看势力据点</label>
          <label><input type="checkbox" id="l-all-years" checked> 全部年份</label>
          <label><input type="range" id="l-year" min="${minYear}" max="${maxYear}" value="${maxYear}"> <span id="l-year-v">全部</span></label>
        </div>
      </div>
      <div class="map-zoom">
        <button class="btn" id="zoom-in" title="放大">＋</button>
        <button class="btn" id="zoom-out" title="缩小">－</button>
        <button class="btn" id="zoom-reset" title="复位">⌂</button>
      </div>
      <div class="map-canvas" id="canvas"><img src="assets/maps/${esc(map.image)}" width="${map.width}" height="${map.height}" alt="">
        ${pins.map((p, i) => `<div class="pin" data-pin="${i}" style="left:${p.x * map.width}px;top:${p.y * map.height}px">
          <span class="dot"></span><span class="badge" hidden></span><span class="label">${esc(p.title)}</span></div>`).join("")}</div>
      <div class="map-credit">${esc(map.credit)}</div>
    </div>
    <div class="map-side" id="map-side"></div></div>`;

  const stage = view.querySelector("#stage");
  const canvas = view.querySelector("#canvas");
  const side = view.querySelector("#map-side");
  const tools = view.querySelector("#tools-body");
  const showEvents = view.querySelector("#l-events");
  const onlyFactions = view.querySelector("#l-factions");
  const allYears = view.querySelector("#l-all-years");
  const yearSlider = view.querySelector("#l-year");
  // ── 视角：scale 是缩放比例，x、y 是地图左上角在舞台里的位置；home 表示还停在全图视角 ──
  // 铺满舞台的比例是默认视角，能看到整张地图的比例是缩小的下限；两者都随窗口大小变化
  const cover = () => Math.max(stage.clientWidth / map.width, stage.clientHeight / map.height);
  const contain = () => Math.min(stage.clientWidth / map.width, stage.clientHeight / map.height);
  let scale = 1;
  let x = 0;
  let y = 0;
  let home = true;
  // 把视角限制在地图范围内：地图比舞台大的方向不露出空白，比舞台小的方向居中
  const within = (position, size, room) => (size <= room ? (room - size) / 2 : Math.min(0, Math.max(room - size, position)));
  const place = () => {
    scale = Math.min(Math.max(scale, contain()), MAX_SCALE);
    x = within(x, map.width * scale, stage.clientWidth);
    y = within(y, map.height * scale, stage.clientHeight);
    canvas.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
    canvas.querySelectorAll(".pin").forEach((pin) => (pin.style.transform = `translate(-50%, -50%) scale(${1 / scale})`));
  };
  const reset = () => {
    scale = cover();
    x = (stage.clientWidth - map.width * scale) / 2;
    y = (stage.clientHeight - map.height * scale) / 2;
    home = true;
    place();
  };
  const zoom = (factor, cx, cy) => {
    const next = Math.min(Math.max(scale * factor, contain()), MAX_SCALE);
    x = cx - ((cx - x) * next) / scale;
    y = cy - ((cy - y) * next) / scale;
    scale = next;
    home = false;
    place();
  };
  stage.addEventListener("wheel", (event) => {
    event.preventDefault();
    const box = stage.getBoundingClientRect();
    // 按滚动量计算倍数：鼠标滚轮一格约放大 WHEEL_STEP 倍，触控板的细小滚动对应细小缩放
    zoom(Math.pow(WHEEL_STEP, -event.deltaY / 100), event.clientX - box.left, event.clientY - box.top);
  }, { passive: false });
  stage.addEventListener("dblclick", (event) => {
    if (event.target.closest(".pin,.map-tools,.map-zoom")) return;
    const box = stage.getBoundingClientRect();
    zoom(BUTTON_STEP, event.clientX - box.left, event.clientY - box.top);
  });
  view.querySelector("#zoom-in").onclick = () => zoom(BUTTON_STEP, stage.clientWidth / 2, stage.clientHeight / 2);
  view.querySelector("#zoom-out").onclick = () => zoom(1 / BUTTON_STEP, stage.clientWidth / 2, stage.clientHeight / 2);
  view.querySelector("#zoom-reset").onclick = reset;
  view.querySelector("#tools-toggle").onclick = () => (tools.hidden = !tools.hidden);

  let drag = null;
  stage.addEventListener("mousedown", (event) => {
    if (event.target.closest(".pin,.map-tools,.map-zoom")) return;
    drag = { sx: event.clientX, sy: event.clientY, x, y };
    stage.classList.add("dragging");
  });
  const onMove = (event) => {
    if (!drag) return;
    x = drag.x + event.clientX - drag.sx;
    y = drag.y + event.clientY - drag.sy;
    home = false;
    place();
  };
  const onUp = () => {
    drag = null;
    stage.classList.remove("dragging");
  };
  window.addEventListener("mousemove", onMove);
  window.addEventListener("mouseup", onUp);
  // 窗口大小变化：还停在全图视角时重新铺满，否则只把视角收回地图范围内
  const observer = new ResizeObserver(() => (home ? reset() : place()));
  observer.observe(stage);
  hooks.teardown = () => {
    observer.disconnect();
    window.removeEventListener("mousemove", onMove);
    window.removeEventListener("mouseup", onUp);
  };

  // ── 筛选与侧栏：selected 是选中的标记序号，没有选中时为 null ──
  let selected = null;
  const filters = () => ({
    events: showEvents.checked,
    factions: onlyFactions.checked,
    year: allYears.checked ? null : Number(yearSlider.value),
  });
  const visibleEvents = (pin, f) => pin.events.filter((e) => f.year === null || (e.year !== null && e.year <= f.year));
  const showSide = (index) => {
    selected = index;
    canvas.querySelectorAll(".pin").forEach((el) => el.classList.toggle("selected", Number(el.dataset.pin) === index));
    if (index === null) {
      side.innerHTML = `<h3 class="heading">${esc(map.name)}</h3><div class="muted">${esc(map.summary)}</div>
        <h3 class="heading">地点</h3><div class="muted">点击地图上的地点查看详情。</div><div class="tree">${tree(data.tree)}</div>`;
      return;
    }
    const pin = pins[index];
    const events = visibleEvents(pin, filters());
    side.innerHTML = `<h3 class="heading"><a class="link" data-ref="${refAttr(pin.ref)}">${esc(pin.title)}</a></h3>
      <div class="muted">${esc(pin.note)}</div><p>${segs(pin.summary)}</p>
      ${pin.factions.length ? `${heading("势力")}<div class="link-list">${pin.factions.map((x) => `<a class="link" data-ref="${refAttr(x.ref)}">${esc(x.title)}</a>`).join("")}</div>` : ""}
      ${events.length ? `${heading("事件")}<ul class="timeline">${events.map((e) => `<li><span class="when">${esc(e.year ?? "")}</span><a class="link" data-ref="${refAttr(e.ref)}">${esc(e.title)}</a></li>`).join("")}</ul>` : ""}
      <p><a class="link" data-back-to-tree>返回地点列表</a></p>`;
    side.querySelector("[data-back-to-tree]").onclick = () => showSide(null);
  };
  // 按当前筛选刷新标记、事件数和侧栏里选中地点的事件；选中的地点被筛掉时回到地点列表
  const refresh = () => {
    const f = filters();
    view.querySelector("#l-year-v").textContent = f.year === null ? "全部" : `至 ${f.year}`;
    canvas.querySelectorAll(".pin").forEach((el) => {
      const pin = pins[Number(el.dataset.pin)];
      const count = visibleEvents(pin, f).length;
      const badge = el.querySelector(".badge");
      badge.hidden = !f.events || !count;
      badge.textContent = count;
      el.hidden = f.factions && !pin.factions.length;
    });
    if (selected !== null) showSide(f.factions && !pins[selected].factions.length ? null : selected);
  };
  canvas.querySelectorAll(".pin").forEach((el) => el.addEventListener("click", () => showSide(Number(el.dataset.pin))));
  view.querySelectorAll(".map-tools input").forEach((el) => el.addEventListener("input", () => {
    // 拖动年份就表示要按年份看，先取消“全部年份”再刷新
    if (el === yearSlider) allYears.checked = false;
    refresh();
  }));

  // ── 按 ui 恢复离开时的筛选、选中地点与视角；没有 ui 时是默认状态 ──
  if (ui.filters) {
    showEvents.checked = ui.filters.events;
    onlyFactions.checked = ui.filters.factions;
    allYears.checked = ui.filters.allYears;
    yearSlider.value = ui.filters.year;
    tools.hidden = !ui.filters.open;
  }
  if (ui.view && !ui.view.home) {
    ({ scale, x, y } = ui.view);
    home = false;
    place();
  } else {
    reset();
  }
  showSide(ui.selected ?? null);
  refresh();
  hooks.capture = () => ({
    view: { scale, x, y, home },
    selected,
    filters: { events: showEvents.checked, factions: onlyFactions.checked, allYears: allYears.checked, year: yearSlider.value, open: !tools.hidden },
  });
}

function tree(nodes) {
  if (!nodes.length) return "";
  return `<ul>${nodes.map((n) => `<li><a class="link" data-ref="${refAttr(n.ref)}">${esc(n.title)}</a>${tree(n.children)}</li>`).join("")}</ul>`;
}

// ── 条目页 ───────────────────────────────────────────────────

// 一个区块的页面内容。带标题的区块是一个小节；nested 表示它在分组里，标题降一级显示
function block(b, nested = false) {
  const title = (text) => (nested ? (text ? `<div class="subgroup"><h4>${esc(text)}</h4></div>` : "") : heading(text));
  switch (b.type) {
    case "text":
      return `${title(b.title)}<div class="prose">${b.paras.map((p) => `<p>${segs(p)}</p>`).join("")}</div>`;
    case "group":
      return `${heading(b.title)}${b.blocks.map((child) => block(child, true)).join("")}`;
    case "facts":
      return `<div class="facts panel">${b.rows.map((r) => `<span class="label">${esc(r.label)}</span><span>${segs(r.value)}</span>`).join("")}</div>`;
    case "table":
      return `${title(b.title)}<table class="grid"><tr>${b.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>
        ${b.rows.map((row) => `<tr>${row.map((cell) => `<td>${segs(cell)}</td>`).join("")}</tr>`).join("")}</table>`;
    case "links":
      return `${title(b.title)}<div class="link-list">${b.items.map((i) => `<span>${segs(i)}</span>`).join("")}</div>`;
    case "sources":
      return `${heading(b.title)}<ul class="sources">${b.items.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>`;
    case "ladder":
      return `${heading(b.title)}<div class="steps">${b.steps.map((s) => `<div class="step">
        <span class="seqno">序列${s.seq}</span>${segs(s.label)}
        <div class="meta">${esc(s.when)}${s.place.length ? `　${segs(s.place)}` : ""}${s.event.length ? `　${segs(s.event)}` : ""}</div>
        ${s.text.length ? `<div>${segs(s.text)}</div>` : ""}</div>`).join("")}</div>`;
    case "minimap":
      return `${heading(`在${b.map.name}上的位置`)}<div class="minimap panel" data-minimap data-x="${b.x}" data-y="${b.y}">
        <img src="assets/maps/${esc(b.map.image)}" alt=""><span class="marker"></span><span class="credit">${esc(b.map.credit)}</span></div>`;
    case "sequences":
      return `<div class="ladder-nav">${b.items.map((s) => `<button data-jump="${s.number}">序列${s.number} ${esc(s.title)}</button>`).join("")}</div>
        ${b.items.map((s) => `<div class="sequence panel" id="seq-${s.number}">
          <div class="seq-head"><span class="number">序列${s.number}</span><span class="seq-name">${esc(s.title)}</span>
          ${s.other_names.length ? `<span class="muted">又名 ${esc(s.other_names.join("、"))}</span>` : ""}</div>
          ${s.summary.length ? `<div class="prose"><p>${segs(s.summary)}</p></div>` : ""}
          ${s.blocks.map((child) => block(child)).join("")}</div>`).join("")}`;
    default:
      return "";
  }
}

function placeMinimaps() {
  view.querySelectorAll("[data-minimap]").forEach((box) => {
    const img = box.querySelector("img");
    const marker = box.querySelector(".marker");
    const layout = () => {
      const scale = 1.4 * box.clientWidth / img.naturalWidth;
      const w = img.naturalWidth * scale;
      const h = img.naturalHeight * scale;
      const left = Math.min(0, Math.max(box.clientWidth - w, box.clientWidth / 2 - Number(box.dataset.x) * w));
      const top = Math.min(0, Math.max(box.clientHeight - h, box.clientHeight / 2 - Number(box.dataset.y) * h));
      Object.assign(img.style, { width: `${w}px`, height: `${h}px`, left: `${left}px`, top: `${top}px` });
      Object.assign(marker.style, { left: `${left + Number(box.dataset.x) * w}px`, top: `${top + Number(box.dataset.y) * h}px` });
    };
    if (img.complete) layout();
    else img.onload = layout;
  });
}

function renderEntry(page) {
  view.innerHTML = `<div class="page">
    <div class="entry-head">
      ${page.emblem ? `<img class="emblem" src="assets/pathways/${esc(page.emblem)}.png" alt="">` : ""}
      <div><div class="kind">${esc(page.kind)}</div><h1>${esc(page.title)}</h1>
      ${page.other_names.length ? `<div class="aliases">又名 ${esc(page.other_names.join("、"))}</div>` : ""}
      ${page.summary.length ? `<div class="lead">${segs(page.summary)}</div>` : ""}</div></div>
    ${page.blocks.map((child) => block(child)).join("")}</div>`;
  view.querySelectorAll("[data-jump]").forEach((b) => b.addEventListener("click", () => jump(Number(b.dataset.jump))));
  placeMinimaps();
}

// 定位到某一阶序列：让它的标题露在吸顶的序列导航下面，中间留出 JUMP_GAP 的空隙
const JUMP_GAP = 8;

function jump(number) {
  const target = view.querySelector(`#seq-${number}`);
  if (!target) return;
  const nav = view.querySelector(".ladder-nav");
  const covered = nav ? nav.offsetHeight : 0;
  view.scrollTop += target.getBoundingClientRect().top - view.getBoundingClientRect().top - covered - JUMP_GAP;
  target.classList.add("flash");
  setTimeout(() => target.classList.remove("flash"), 1200);
}

// ── 搜索 ─────────────────────────────────────────────────────

function renderSearch(query, data) {
  const words = query.trim();
  // 只在正文里命中的条目显示提到搜索词的那段文字，并标出搜索词
  const excerpt = (text) => text.split(words).map(esc).join(`<mark>${esc(words)}</mark>`);
  const count = data.total > data.items.length ? `共 ${data.total} 条，显示前 ${data.items.length} 条；换一个更具体的词可以缩小范围。` : `共 ${data.total} 条。`;
  view.innerHTML = `<div class="page"><h2 class="section-title">搜索：${esc(query)}</h2>
    ${data.items.length ? `<div class="muted search-count">${count}</div>
      <div class="cards">${data.items.map((i) => card({ ...i, note: i.kind }, "", i.excerpt ? excerpt(i.excerpt) : "")).join("")}</div>` : `<div class="muted">没有找到相关条目。</div>`}</div>`;
}

// ── 启动 ─────────────────────────────────────────────────────

window.addEventListener("pywebviewready", async () => {
  api = window.pywebview.api;
  home = await call("home");
  if (!home) return;
  for (const [name, value] of Object.entries(home.palette)) document.documentElement.style.setProperty(`--${name}`, value);
  go({ type: "home" });
});
