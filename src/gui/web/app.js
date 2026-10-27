// 诡秘人生窗口页面：所有规则与数据都在 Python 一侧，这里只负责显示与转发操作。
"use strict";

const view = document.getElementById("view");
const overlay = document.getElementById("overlay");
const dialog = document.getElementById("dialog");
let api = null;
let current = null; // 主界面最近一次的数据

// ── 工具 ─────────────────────────────────────────────────────

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function h(html) {
  const box = document.createElement("template");
  box.innerHTML = html.trim();
  return box.content;
}

async function call(name, ...args) {
  const result = await api[name](...args);
  if (result && typeof result === "object" && !Array.isArray(result) && "error" in result) {
    toast(result.error);
    return null;
  }
  return result;
}

function toast(message) {
  const old = document.querySelector(".toast-box");
  if (old) old.remove();
  const box = document.createElement("div");
  box.className = "toast-box panel";
  box.textContent = message;
  document.body.appendChild(box);
  setTimeout(() => box.remove(), 4000);
}

function applyPalette(palette) {
  for (const [name, value] of Object.entries(palette)) {
    document.documentElement.style.setProperty(`--${name}`, value);
  }
}

function openDialog(html, onClose) {
  dialog.innerHTML = "";
  dialog.appendChild(h(`<div class="dialog panel">${html}</div>`));
  overlay.hidden = false;
  overlay.onclose = onClose || null;
  return dialog.firstElementChild;
}

function closeDialog() {
  overlay.hidden = true;
  dialog.innerHTML = "";
  const after = overlay.onclose;
  overlay.onclose = null;
  if (after) after();
}

function blocksHtml(blocks) {
  return blocks
    .map((b) => {
      if (b.kind === "heading") return `<h3 class="heading">${esc(b.text)}</h3>`;
      if (b.kind === "line") return `<p class="${esc(b.tone)}">${esc(b.text)}</p>`;
      if (b.kind === "card") {
        return `<div class="card-inline"><img src="${esc(b.card.image)}" alt="">
          <div><div class="name" style="color:${esc(b.card.color)}">${esc(b.card.name)}</div>
          <div class="muted">${esc(b.caption || b.card.first)}</div></div></div>`;
      }
      if (b.kind === "pathway") {
        return `<div class="pathway-row"><img src="${esc(b.card.image)}" alt="">
          <span style="color:${esc(b.card.color)}" class="serif">${esc(b.card.name)}</span>
          <span class="muted">${esc(b.text)}</span></div>`;
      }
      return "";
    })
    .join("");
}

function showPage(page) {
  if (!page) return;
  const box = openDialog(`<h2>${esc(page.title)}</h2><div class="rule">✦</div>
    <div class="content scroll">${blocksHtml(page.blocks)}</div>
    <div class="actions"><button class="btn" data-close>合上</button></div>`);
  box.querySelector("[data-close]").onclick = () => closeDialog();
}

// ── 标题 ─────────────────────────────────────────────────────

async function renderTitle(data) {
  data = data || (await call("title"));
  applyPalette(data.palette);
  current = null;
  const strip = data.emblems.map((src) => `<img src="${esc(src)}" alt="">`).join("");
  view.innerHTML = "";
  view.appendChild(
    h(`<section class="title-screen">
      <div class="emblem-crown">${strip}</div>
      <h1>${esc(data.title)}</h1>
      <div class="subtitle">${esc(data.subtitle)}</div>
      <div class="title-menu">
        <button class="btn primary" data-act="new">新的人生</button>
        ${data.hasSave ? '<button class="btn" data-act="continue">继续人生</button>' : ""}
        <button class="btn" data-act="archive">卷宗馆</button>
        <button class="btn" data-act="guide">说明</button>
      </div>
      <div class="title-foot">${esc(data.tagline)}<br>${esc(data.disclaimer)}</div>
    </section>`),
  );
  view.querySelector('[data-act="new"]').onclick = () => renderNewLife();
  const cont = view.querySelector('[data-act="continue"]');
  if (cont) cont.onclick = async () => renderMain(await call("continue_life"));
  view.querySelector('[data-act="archive"]').onclick = async () => showPage(await call("archive"));
  view.querySelector('[data-act="guide"]').onclick = async () => showPage(await call("guide"));
}

// ── 开局 ─────────────────────────────────────────────────────

async function renderNewLife() {
  const form = await call("new_life_form");
  const points = Object.fromEntries(form.attributes.map((a) => [a, 0]));
  let intent = null;
  const options = (items) => items.map((x) => `<option value="${esc(x.value)}">${esc(x.label)}</option>`).join("");
  const groups = [];
  for (const p of form.pathways) {
    if (!groups.length || groups[groups.length - 1].kind !== p.kind) groups.push({ kind: p.kind, items: [] });
    groups[groups.length - 1].items.push(p);
  }
  const grid = groups
    .map(
      (g) =>
        `<div class="group">${esc(g.kind)}</div>` +
        g.items
          .map((p) => `<button data-pathway="${esc(p.id)}" title="${esc(p.name)}"><img src="${esc(p.image)}" alt="">${esc(p.name)}</button>`)
          .join(""),
    )
    .join("");
  const perks = form.perks.length
    ? `<div class="field"><label>传承优势</label><div>
        <div class="note">预算${form.legacyBudget}点，最多${form.legacyMax}项</div>
        ${form.perks
          .map((p) => `<div><label class="text"><input type="checkbox" value="${esc(p.id)}" style="width:auto"> ${esc(p.name)}（${p.cost}点）</label>
            <div class="note">${esc(p.description)}</div></div>`)
          .join("")}</div></div>`
    : "";
  view.innerHTML = "";
  view.appendChild(
    h(`<section class="newlife">
      <div class="form panel scroll">
        <h2>新的人生</h2><div class="rule">✦</div>
        <div class="field"><label>姓名</label><input id="name" maxlength="16" placeholder="这一生的名字"></div>
        <div class="field"><label>开始于</label><select id="start">${options(form.starts)}</select></div>
        <div class="field"><label>年龄</label><input id="age" type="number" min="${form.ageMin}" max="${form.ageMax}" value="${form.defaultAge}"></div>
        <div class="field"><label>出身</label><div><select id="background"><option value="">请选择</option>${options(form.backgrounds)}</select><div class="note" id="background-note"></div></div></div>
        <div class="field"><label>城市</label><div><select id="city"><option value="">请选择</option>${options(form.cities)}</select><div class="note" id="city-note"></div></div></div>
        <div class="field"><label>生活承诺</label><input id="commitment" placeholder="例如：照顾家人"></div>
        ${perks}
        <div class="field"><label>属性</label><div>
          <div class="note">${esc(form.attributeNote)}</div>
          <div class="attrs" id="attrs"></div>
          <div style="margin-top:8px"><button class="btn" id="spread">平均分配</button> <span class="muted" id="left"></span></div>
        </div></div>
        <div class="field"><label>意向途径</label><div>
          <div class="note">可不选。意向只决定你最初留意的方向，真正踏上哪条路，要看这一生的际遇。</div>
          <div class="pathway-grid">${grid}</div></div></div>
        <div class="problems" id="problems"></div>
        <div style="display:flex;gap:10px;justify-content:flex-end">
          <button class="btn" id="back">返回</button>
          <button class="btn primary" id="begin">核对出身与开始</button>
        </div>
      </div>
      <aside class="card panel" id="card"></aside>
    </section>`),
  );
  view.querySelector("#start").value = form.defaultStart;
  const describe = (id, items) => {
    const select = view.querySelector(`#${id}`);
    select.onchange = () => {
      const item = items.find((x) => x.value === select.value);
      view.querySelector(`#${id}-note`).textContent = item ? item.description : "";
    };
  };
  describe("background", form.backgrounds);
  describe("city", form.cities);

  const drawAttrs = () => {
    const spent = Object.values(points).reduce((a, b) => a + b, 0);
    view.querySelector("#attrs").innerHTML = form.attributes
      .map(
        (a) => `<div class="attr"><span class="name">${esc(a)}</span><span class="stepper">
          <button data-minus="${esc(a)}">−</button><span>${form.attributeBase + points[a]}</span><button data-plus="${esc(a)}">＋</button></span></div>`,
      )
      .join("");
    view.querySelector("#left").textContent = `剩余 ${form.attributePoints - spent} 点`;
    view.querySelectorAll("[data-plus]").forEach((b) => {
      b.onclick = () => {
        const a = b.dataset.plus;
        if (spent < form.attributePoints && points[a] < form.attributeBonusMax) points[a] += 1;
        drawAttrs();
      };
    });
    view.querySelectorAll("[data-minus]").forEach((b) => {
      b.onclick = () => {
        const a = b.dataset.minus;
        if (points[a] > 0) points[a] -= 1;
        drawAttrs();
      };
    });
  };
  drawAttrs();
  view.querySelector("#spread").onclick = () => {
    const share = Math.floor(form.attributePoints / form.attributes.length);
    const extra = form.attributePoints % form.attributes.length;
    form.attributes.forEach((a, i) => (points[a] = share + (i < extra ? 1 : 0)));
    drawAttrs();
  };

  const drawCard = () => {
    const card = view.querySelector("#card");
    const p = form.pathways.find((x) => x.id === intent);
    if (!p) {
      card.innerHTML = `<h3 class="heading">意向途径</h3><p class="muted">尚未选定。</p>
        <p class="muted">左侧的徽记是二十二条标准途径、外神的恩赐与西大陆的受箓。点选一项，查看它的序列九与主题。</p>`;
      return;
    }
    card.innerHTML = `<img class="emblem" src="${esc(p.image)}" alt="">
      <div class="name" style="color:${esc(p.color)}">${esc(p.name)}</div>
      <div class="first">${esc(p.kind)} · 序列九 ${esc(p.first)}</div>
      <div class="rule">✦</div>
      <div class="theme">${esc(p.theme)}</div>
      <div class="playstyle">${esc(p.playstyle)}</div>`;
  };
  drawCard();
  view.querySelectorAll("[data-pathway]").forEach((b) => {
    b.onclick = () => {
      intent = intent === b.dataset.pathway ? null : b.dataset.pathway;
      view.querySelectorAll("[data-pathway]").forEach((x) => x.classList.toggle("selected", x.dataset.pathway === intent));
      drawCard();
    };
  });

  view.querySelector("#back").onclick = () => renderTitle();
  view.querySelector("#begin").onclick = async () => {
    const value = (id) => view.querySelector(`#${id}`).value;
    const result = await call("start_life", {
      name: value("name"),
      start: value("start"),
      age: value("age"),
      background: value("background"),
      city: value("city"),
      commitment: value("commitment"),
      intent,
      allocation: points,
      perks: [...view.querySelectorAll(".form input[type=checkbox]:checked")].map((x) => x.value),
    });
    if (!result) return;
    if (!result.ok) {
      view.querySelector("#problems").textContent = result.problems.join("；");
      return;
    }
    renderMain(await call("state"));
    const paragraphs = result.intro.split(/\n\s*\n/).map((p) => `<p>${esc(p.replace(/\n/g, ""))}</p>`).join("");
    const box = openDialog(`<h2>序章</h2><div class="rule">✦</div><div class="content scroll intro">${paragraphs}</div>
      <div class="actions"><button class="btn primary" data-close>翻开第一页</button></div>`);
    box.querySelector("[data-close]").onclick = () => closeDialog();
  };
}

// ── 主界面 ───────────────────────────────────────────────────

function gauge(label, value, max, color) {
  const width = max ? Math.max(0, Math.min(100, (value / max) * 100)) : 0;
  return `<span class="gauge">${esc(label)} ${value}/${max}<span class="bar"><i style="width:${width}%;background:${color}"></i></span></span>`;
}

function stageTone(level) {
  return ["safe", "warn", "warn", "danger", "danger"][Math.min(level, 4)];
}

function renderMain(data) {
  if (!data) return;
  if (data.ending) return renderEnding(data.ending);
  if (data.confirm) return showDrink(data.confirm);
  if (data.review) return showReview(data.review);
  current = data;
  const { header, status, sidebar } = data;
  const boons = status.boons
    .map((b) => `<span style="color:${esc(b.color)}">${b.focus ? "◆" : "◇"} ${esc(b.name)}</span> <span class="muted">${esc(b.adapted)}</span>`)
    .join("　");
  const nav =
    `<div class="group">行动</div>` +
    data.entries.map((e) => `<button data-entry="${esc(e)}" class="${e === data.entry ? "active" : ""}">${esc(e)}</button>`).join("") +
    `<div class="group">卷宗</div>` +
    data.pages.map((p) => `<button data-page="${esc(p)}">${esc(p)}</button>`).join("") +
    `<div class="group">设置</div>
     <button data-stable>${data.stable ? "◆" : "◇"} 稳定文本</button>
     <button data-quit>保存并返回</button>`;

  let center;
  if (data.event) {
    const choices = data.event.choices
      .map((c, i) => {
        const meta = [];
        if (c.cost) meta.push(esc(c.cost));
        if (c.percent !== null) meta.push(`成功约${c.percent}%`);
        if (c.risk) meta.push(esc(c.risk));
        if (c.lethal) meta.push('<span class="lethal">可能致命</span>');
        if (!c.available) meta.push(esc(c.reasons.join("；")));
        return `<button class="choice" data-choice="${c.index}" ${c.available ? "" : "disabled"}>${i + 1}　${esc(c.text)}
          ${meta.length ? `<span class="meta">${meta.join("，")}</span>` : ""}</button>`;
      })
      .join("");
    center = `<div class="event panel scroll"><h3>${esc(data.event.title)}</h3>
      <div class="text">${esc(data.event.text)}</div><div class="choices">${choices}</div></div>`;
  } else {
    const notes = data.notes.map((n) => `<p>${esc(n)}</p>`).join("");
    const options = data.options.length
      ? data.options
          .map((o) => {
            const days = o.lengths
              .map((d) => `<button class="btn" data-act="${o.index}" data-days="${d}" ${o.reasons.length ? "disabled" : ""}>${d === 1 ? "一日" : `${d}日`}</button>`)
              .join("");
            return `<div class="option"><div><div class="label">${esc(o.label)}</div>
              ${o.reasons.length ? `<div class="reasons">${esc(o.reasons.join("；"))}</div>` : ""}</div>
              <div class="days">${days}</div></div>`;
          })
          .join("")
      : '<p class="muted">这里暂时没有可做的事。</p>';
    center = `<div class="narrative panel scroll"><h3>${esc(data.entry)}</h3>
        ${data.hint ? `<div class="hint">${esc(data.hint)}</div>` : ""}${notes || '<p class="muted">日子照常过去。</p>'}</div>
      <div class="options panel scroll">${options}</div>`;
  }

  const pathway = sidebar.pathway;
  const side = `<aside class="side panel scroll">
    ${pathway ? `<img class="emblem" src="${esc(pathway.image)}" alt=""><div class="pname" style="color:${esc(pathway.color)}">${esc(pathway.name)}</div>` : ""}
    <h3 class="heading">现金</h3><div class="cash">${esc(sidebar.cash)}</div>
    ${sidebar.goal ? `<h3 class="heading">近期目标</h3><div>${esc(sidebar.goal)}</div>` : ""}
    ${sidebar.potions.length ? `<h3 class="heading">未服用的魔药</h3>${sidebar.potions.map((p) => `<div class="warn">${esc(p)}</div>`).join("")}` : ""}
    <h3 class="heading">最近</h3><div class="recent">${sidebar.recent.map((r) => `<p>${esc(r)}</p>`).join("")}</div>
  </aside>`;

  view.innerHTML = "";
  view.appendChild(
    h(`<section class="main">
      <header class="topbar">
        <div class="where">${esc(header.date)}　${esc(header.place)}　${header.age}岁
          <span class="identity" style="color:${esc(header.color || "var(--text)")}">${esc(header.identity)}</span></div>
        <div class="gauges">
          ${gauge("生命", status.life, status.lifeMax, "var(--danger)")}
          ${gauge("灵性", status.spirit, status.spiritMax, "var(--unknown)")}
          <span class="gauge">疲劳 ${status.fatigue}</span>
          <span class="gauge">人性 ${status.humanity}</span>
          <span class="gauge ${stageTone(status.stageLevel)}">${esc(status.stage)}</span>
          ${status.digestion ? `<span class="gauge">消化 ${esc(status.digestion)}</span>` : ""}
        </div>
      </header>
      ${boons ? `<div class="boons">恩赐　${boons}</div>` : ""}
      <div class="body">
        <nav class="nav panel scroll">${nav}</nav>
        <div class="center">${center}</div>
        ${side}
      </div>
    </section>`),
  );

  view.querySelectorAll("[data-entry]").forEach((b) => (b.onclick = async () => renderMain(await call("select_entry", b.dataset.entry))));
  view.querySelectorAll("[data-page]").forEach((b) => (b.onclick = async () => showPage(await call("page", b.dataset.page))));
  view.querySelector("[data-stable]").onclick = async () => renderMain(await call("toggle_stable"));
  view.querySelector("[data-quit]").onclick = async () => renderTitle(await call("save_and_quit"));
  view.querySelectorAll("[data-choice]").forEach((b) => (b.onclick = async () => renderMain(await call("choose", Number(b.dataset.choice)))));
  view.querySelectorAll("[data-act]").forEach(
    (b) => (b.onclick = async () => renderMain(await call("act", Number(b.dataset.act), Number(b.dataset.days)))),
  );
  if (data.phase === "market") showMarket();
}

// ── 对话：服药、复盘、黑市 ───────────────────────────────────

function showDrink(report) {
  const factors = report.factors
    .map((f) => `<p class="${f.lowers ? "safe" : "warn"}">${f.lowers ? "▼ 降低风险" : "▲ 增加风险"}　${esc(f.label)}</p>`)
    .join("");
  const blockers = report.blockers.map((b) => `<p class="danger">阻碍：${esc(b)}</p>`).join("");
  const box = openDialog(`<h2>${esc(report.title)}</h2><div class="rule">✦</div>
    <div class="content scroll"><div class="card-inline"><img src="${esc(report.image)}" alt="">
    <div class="muted">魔药在杯中翻涌。服下之前，你清点了自己知道的一切。</div></div>
    ${factors}${blockers}<p class="focus">${esc(report.estimate)}</p></div>
    <div class="actions"><button class="btn" data-close>再等等</button>
    <button class="btn danger" data-drink ${report.blockers.length ? "disabled" : ""}>服下</button></div>`);
  box.querySelector("[data-close]").onclick = () => closeDialog();
  box.querySelector("[data-drink]").onclick = async () => {
    closeDialog();
    renderMain(await call("confirm_drink", report.option));
  };
}

function showReview(rules) {
  const list = rules
    .map((r) => `<button class="choice" data-rule="${esc(r.id)}" ${r.id ? "" : "disabled"}>${esc(r.label)}</button>`)
    .join("");
  const box = openDialog(`<h2>笔记复盘</h2><div class="rule">✦</div>
    <div class="content scroll"><p class="muted">选一条尚未确证的守则，写下你对它的解释。复盘耗时一日。</p>
    <div class="choices">${list || '<p class="muted">尚无可以复盘的守则。</p>'}</div></div>
    <div class="actions"><button class="btn" data-close>合上</button></div>`);
  box.querySelector("[data-close]").onclick = () => closeDialog();
  box.querySelectorAll("[data-rule]").forEach(
    (b) =>
      (b.onclick = async () => {
        const rule = b.dataset.rule;
        const options = await call("review_explanations", rule);
        if (!options) return;
        const inner = openDialog(`<h2>写下解释</h2><div class="rule">✦</div>
          <div class="content scroll"><div class="choices">${options
            .map((o, i) => `<button class="choice" data-guess="${i}">${esc(o)}</button>`)
            .join("")}</div></div>
          <div class="actions"><button class="btn" data-close>放弃</button></div>`);
        inner.querySelector("[data-close]").onclick = () => closeDialog();
        inner.querySelectorAll("[data-guess]").forEach(
          (g) =>
            (g.onclick = async () => {
              closeDialog();
              renderMain(await call("review", rule, options[Number(g.dataset.guess)]));
            }),
        );
      }),
  );
}

async function showMarket(data) {
  data = data || (await call("market"));
  if (!data) return;
  const pence = (n) => `${n}便士`;
  const offers = data.offers
    .map((o) => `<div class="market-row"><span>${esc(o.name)}${o.formula ? '<span class="muted">（配方）</span>' : ""}</span>
      <span>${pence(o.price)}　<button class="btn" data-buy="${o.index}" ${o.price > data.cash ? "disabled" : ""}>买下</button></span></div>`)
    .join("");
  const sellable = data.sellable
    .map((s) => `<div class="market-row"><span>${esc(s.name)} ×${s.count}</span><button class="btn" data-sell="${esc(s.id)}">卖出一件</button></div>`)
    .join("");
  const box = openDialog(`<h2>黑市</h2><div class="rule">✦</div>
    <div class="content scroll">
      <p>手头：${pence(data.cash)}</p>
      ${data.notes.map((n) => `<p class="muted">${esc(n)}</p>`).join("")}
      <h3 class="heading">报价</h3>${offers || '<p class="muted">今天没有人出货。</p>'}
      <h3 class="heading">可出售</h3>${sellable || '<p class="muted">身上没有能出手的东西。</p>'}
    </div>
    <div class="actions"><button class="btn primary" data-finish>离开黑市</button></div>`);
  box.querySelectorAll("[data-buy]").forEach((b) => (b.onclick = async () => showMarket(await call("buy", Number(b.dataset.buy)))));
  box.querySelectorAll("[data-sell]").forEach((b) => (b.onclick = async () => showMarket(await call("sell", b.dataset.sell))));
  box.querySelector("[data-finish]").onclick = async () => {
    closeDialog();
    renderMain(await call("finish_market"));
  };
}

// ── 终章 ─────────────────────────────────────────────────────

function renderEnding(ending) {
  current = null;
  const p = ending.pathway;
  view.innerHTML = "";
  view.appendChild(
    h(`<section class="title-screen"><div class="dialog panel ending scroll" style="width:min(760px,86vw);max-height:90vh">
      ${p ? `<img src="${esc(p.image)}" alt="">` : ""}
      <h2>${esc(ending.name)}</h2><div class="rule">✦</div>
      <div class="text">${esc(ending.text)}</div>
      ${ending.notes.map((n) => `<p class="muted">${esc(n)}</p>`).join("")}
      <p class="focus serif">${esc(ending.epitaph)}</p>
      ${ending.unlocked.length ? `<p class="safe">卷宗馆解锁：${esc(ending.unlocked.join("、"))}</p>` : ""}
      <div class="actions" style="justify-content:center"><button class="btn primary" data-back>合上卷宗</button></div>
    </div></section>`),
  );
  view.querySelector("[data-back]").onclick = () => renderTitle();
}

// ── 键盘 ─────────────────────────────────────────────────────

document.addEventListener("keydown", (event) => {
  if (event.target instanceof HTMLInputElement || event.target instanceof HTMLSelectElement) return;
  if (event.key === "Escape" && !overlay.hidden && !dialog.querySelector("[data-finish]")) {
    closeDialog();
    return;
  }
  if (event.key === "?" && overlay.hidden) {
    call("guide").then(showPage);
    return;
  }
  if (!overlay.hidden || !current) return;
  if (current.event && /^[1-9]$/.test(event.key)) {
    const button = view.querySelectorAll("[data-choice]")[Number(event.key) - 1];
    if (button && !button.disabled) button.click();
  }
});

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  renderTitle();
});
