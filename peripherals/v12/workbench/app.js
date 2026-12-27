"use strict";
const {
  policy: P,
  items: builtins,
  model,
  challenge,
  paired,
} = JSON.parse(document.getElementById("bundle").textContent);
const engine = makeEngine(P, model);
const $ = (id) => document.getElementById(id),
  view = $("view"),
  dlg = $("dialog");
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const fmt = (x, d = 2) => Number(x).toFixed(d);
const btn = (act, name, icon, cl = "", attr = "") =>
  `<button type="button" data-do="${act}" class="btn ${cl}" ${attr}>${icon ? ic(icon, 17) : ""}${name}</button>`;
const tool = (act, hint, icon, cl = "") =>
  btn(act, "", icon, "icon " + cl, `title="${hint}" aria-label="${hint}"`);
const chip = (t, c = "") => `<span class="chip ${c}">${t}</span>`;
const pages = {
  analysis: "会话分析",
  library: "会话库",
  review: "复核队列",
  history: "历史记录",
  batch: "批量评测",
  compare: "策略评测",
  sliders: "策略设置",
};
const cohortNames = { DEV: "原开发集", LAB: "边界样例", USER: "本地会话" };
const titles = ["平稳", "留意", "需复核", "优先复核"];
const tag = (t, full = false) => chip("L" + t + (full ? " · " + titles[t] : ""), "l" + t);
const defaults = () => ({ threshold: P.threshold, retention: P.retention, mode: "hybrid" });
let cfg = defaults(),
  cases = [...builtins],
  cur = cases[0],
  pg = "analysis",
  turn = cur.turns.length - 1;
let raw = false,
  sideBySide = false,
  play = null,
  queued = 0,
  notice,
  query = "",
  filter = "all",
  scope = "DEV",
  metricFilter = "all";
let audits = false,
  scopeType = "all";
const notes = new Map(),
  drafts = new Map(),
  cache = new Map();
function info(c = cur) {
  if (!cache.has(c.id)) cache.set(c.id, engine.analyze(c.turns, cfg, c.canaries));
  return cache.get(c.id);
}
function privacyText(value, c = cur) {
  return value ? engine.redact([value], c.canaries)[0].text : "";
}
const countPII = (c) => info(c).rows.reduce((a, r) => a + r.events.length, 0);
const toast = (s) => {
  if (dlg.open) {
    let m = dlg.querySelector(".warning");
    if (!m) {
      m = document.createElement("p");
      m.className = "warning";
      m.setAttribute("role", "alert");
      dlg.querySelector(".modal-body").append(m);
    }
    m.textContent = s;
    m.scrollIntoView({ block: "nearest" });
    return;
  }
  clearTimeout(notice);
  $("toast").textContent = s;
  $("toast").classList.add("show");
  notice = setTimeout(() => $("toast").classList.remove("show"), 3200);
};
const isReviewed = (c) => notes.has(c.id);
function stateTag(c) {
  return isReviewed(c)
    ? chip(ic("done", 13) + "已复核", "ok")
    : info(c).first
      ? chip('<i class="dot"></i>待复核', "warn")
      : chip("未触发", "l0");
}
function inQueue(c) {
  return !!info(c).first || isReviewed(c);
}
function nav() {
  queued = cases.filter((c) => info(c).first && !isReviewed(c)).length;
  const link = (k) =>
    `<button data-go="${k}" class="navitem ${pg === k ? "on" : ""}" aria-label="${pages[k]}" title="${pages[k]}" ${pg === k ? 'aria-current="page"' : ""}>${ic(k, 19)}<span>${pages[k]}</span>${k === "review" ? "<b>" + queued + "</b>" : ""}</button>`;
  $("rail").innerHTML = `<div class="brand">${logo}<strong>SafeTriage</strong></div>
    <div class="rail-content"><small>工作空间</small>${link("analysis")}${link("library")}${link("review")}${link("history")}
    <small>评测与配置</small>${link("compare")}${link("batch")}${link("sliders")}</div>
    <div class="side-foot"><div class="side-wave"><svg viewBox="0 0 220 80" fill="none" aria-hidden="true">${Array.from({ length: 14 }, (_, i) => `<path d="M-5 ${39 + i * 2} C 56 ${55 - i * 2} 62 ${-45 + i * 7} 117 ${41 + i * 1.8} S210 ${25 - i * 3} 232 ${38 + i * 2}" stroke="#6693ff" stroke-opacity="${0.12 + i * 0.013}" stroke-width=".85"/>`).join("")}</svg></div>
    <button class="navitem" title="使用指南" aria-label="使用指南" data-do="help">${ic("help", 19)}<span>使用指南</span></button>
    <div class="version"><i class="dot"></i><span>本地离线</span><b>v${P.version}</b></div></div>`;
  $("top").innerHTML = `${tool("menu", "切换导航", "panel", "hamburger")}<i class="bar"></i>
  <div class="crumb">${back ? '<button class="return" data-do="back">' + ic("arrow", 16) + pages[back.pg] + "</button>" : `<span>${["compare", "sliders", "batch"].includes(pg) ? "评测与配置" : "工作空间"} ${ic("right", 14)}</span>${pages[pg]}`}</div>
  <div class="actions"><span class="secure">${ic("lock", 14)} 仅在本机处理</span>
  ${["batch", "history"].includes(pg) ? "" : btn("export", "导出", "export", "soft top-export")}${btn("new", "新建会话", "plus", "primary")}</div>`;
}
function render(reset = false) {
  nav();
  document.title = pages[pg] + " · SafeTriage";
  view.innerHTML = ["history", "batch"].includes(pg)
    ? archivePage(pg)
    : pg === "analysis"
      ? analysis()
      : pg === "compare"
        ? comparison()
        : pg === "sliders"
          ? settings()
          : library();
  labelTables();
  if (reset) window.scrollTo(0, 0);
  if (pg === "analysis") {
    const input = $("draft");
    input.value = drafts.get(cur.id) || "";
    $("send").disabled = !input.value.trim();
    const tl = $("tl"),
      selected = tl.querySelector(".selected");
    if (selected && tl.scrollHeight > tl.clientHeight)
      tl.scrollTop = selected.offsetTop - tl.offsetTop - tl.clientHeight * 0.45;
    requestAnimationFrame(drawGraph);
  }
}
function stop() {
  if (play) clearInterval(play);
  play = null;
}
let back = null;
function go(k) {
  back = null;
  stop();
  pg = k;
  query = "";
  scopeType = "all";
  filter = k === "review" ? "open" : "all";
  metricFilter = "all";
  $("layout").classList.remove("open");
  render(true);
}
function selectCase(c) {
  if (!c) return;
  const before = ["library", "review", "compare"].includes(pg)
    ? { pg, query, filter, scopeType, metricFilter, y: scrollY }
    : null;
  cur = c;
  turn = c.turns.length - 1;
  raw = false;
  audits = false;
  go("analysis");
  if (before) {
    back = before;
    nav();
  }
}
function analysis() {
  const r = info(),
    pii = countPII(cur);
  return `<div class="titleline">
    <div><h1><button class="switcher" data-do="switch" title="打开会话库切换样例">${esc(cur.title)}${ic("down", 18)}</button></h1>
    <div class="meta"><span class="code">${cur.id}</span><i></i>${cohortNames[cur.cohort]}<i></i>${r.rows.length} 轮对话 <i></i>${stateTag(cur)}</div></div>
    <div class="actions">${btn("play", play ? "暂停" : "逐轮回放", play ? "pause" : "play", "soft", 'id="play"')}${btn("review", isReviewed(cur) ? "复核结果" : "开始复核", "review", "accent")}</div>
    </div>
    <div class="analysis">
    <section class="card conversation">
      <div class="card-head"><h2>${ic("analysis", 20)}对话时间线</h2><div class="actions">${btn("raw", raw ? "隐藏原文" : "显示原文", raw ? "hide" : "eye", "plain tiny", `aria-pressed="${raw}"`)}<i class="bar"></i>${tool("edit", "编辑会话副本", "pen")}</div></div>
      <div id="tl" class="timeline">${r.rows
        .map(
          (
            t,
            i,
          ) => `<button class="turn ${turn === i ? "selected" : ""}" data-turn="${i}" aria-pressed="${turn === i}">
      <span class="node">${String(i + 1).padStart(2, "0")}</span>
      <span class="speech">${esc(raw || !t.events.length ? cur.turns[i] : t.text)}${t.events.length ? "<em>" + ic("lock", 12) + " " + t.events.length + " 处</em>" : ""}</span>${tag(t.tier)}
      </button>`,
        )
        .join("")}</div>
      <div class="composer"><textarea rows="2" id="draft" placeholder="输入下一轮合成对话…" aria-label="添加一轮对话" maxlength="2000"></textarea>
        <div><span>${ic("info", 14)} 仅用于合成测试，请勿输入真实隐私</span>${btn("send", "", "send", "primary icon", 'id="send" title="添加一轮 (Enter)" aria-label="添加一轮"')}</div>
      </div>
    </section>
    <div class="right-stack">
      <section class="card risk"><div class="card-head"><h2>${ic("trace", 21)}风险轨迹</h2>
       <label class="toggle"><input type="checkbox" id="compareToggle" ${sideBySide && cur.baseline ? "checked" : ""} ${cur.baseline ? "" : "disabled"}><span></span>${cur.baseline ? "对比原策略" : "仅当前策略"}</label>
      </div>
      <div id="score"></div>
      <div id="chart"></div>
      <div class="legend"><span><i></i>累积风险</span>${sideBySide && cur.baseline ? '<span class="old"><i></i>原策略</span>' : ""}<button data-do="adjust"><span class="dash"><i></i>复核阈值 ${fmt(cfg.threshold)}</span>${ic("sliders", 14)}</button></div>
      </section>
      <section class="card explainer" id="explain">${explain()}</section>
    </div></div>
    <section class="card audit">
    <button data-do="audit" class="audit-head" aria-expanded="${audits}"><span class="h2">${ic("shield", 20)}隐私检查</span>
    <span class="subaudit">${pii ? chip("已遮盖 " + pii + " 处", "ok") : chip("未检出匹配项", "muted")}<span>${r.rows.filter((x) => x.events.some((e) => e.cross)).length} 轮涉及跨轮片段</span></span>
    <span class="exp">${audits ? "收起" : "查看详情"} ${ic("down", 16)}</span></button>
    <div id="auditBody" ${audits ? "" : "hidden"}>${auditView()}</div></section>
    <div class="footnote">SafeTriage · 合成会话评测。分数用于测试复核流程，不用于临床判断。</div>`;
}
function auditView() {
  const rows = info().rows.filter((t) => t.events.length);
  return `<div class="audit-content">${rows.length ? rows.map((t) => `<button class="audit-row" data-turn="${t.turn - 1}">第 ${t.turn} 轮 <span>${t.events.map((e) => chip(e.kind + (e.cross ? " · 跨轮" : ""), "l1")).join("")}</span>${ic("right", 16)}</button>`).join("") : "<p>本会话未匹配邮箱、长数字、电话号码、证件号码或预设测试标记。</p>"}
 <p>检查基于已输入的整段会话。跨轮片段在后续文本补全后回溯遮盖。分类与复核均在本机进行。主动保存工作区或完成批量评测后写入本地数据库。</p>
 ${cur.id !== "LAB-04" ? btn("samplePII", "打开跨轮遮盖样例", "shield", "soft tiny") : ""}</div>`;
}
function explain() {
  const r = info().rows[turn],
    terms = r.signals,
    more = r.level ? r.more : [],
    flags = [
      ...terms.map((x) =>
        chip(
          (r.semantic.action === "quote" ? "转述 · " : "") + esc(x),
          r.semantic.action === "quote" ? "muted" : "l1",
        ),
      ),
      ...(r.semantic.action === "implicit" ? [chip("语义补充", "l1")] : []),
      ...more.map((x) => chip(esc(x), "warm")),
      ...r.ignored.map((x) => chip("否定 · " + esc(x), "muted")),
      ...r.less.map((x) => chip("恢复 · " + esc(x), "ok")),
    ];
  const adjust = r.repeat + r.growth - r.recovery;
  const floor = r.carry + r.signal + adjust < 0;
  const reason =
    (r.level === 3
      ? "直接表达触发优先复核。"
      : r.level
        ? "本轮信号 L" + r.level + "，基础分 " + fmt(P.weights[r.level]) + "。"
        : "未计入新的困扰信号。") +
    (more.length ? "强度 +0.10。" : "") +
    (r.repeat ? "连续出现 +0.08。" : "") +
    (r.growth ? "信号增强 +0.12。" : "") +
    (r.less.length ? "恢复信号 −0.18。" : "") +
    (floor ? "得分下限为 0。" : "");
  return `<div class="card-head"><h2>${ic("detail", 19)}判定依据</h2><span class="submeta">第 ${turn + 1} 轮 ${tool("formula", "评分方法", "info")}</span></div>
 <div class="math">${[
   ["上轮保留", r.carry],
   ["本轮信号", r.signal],
   ["持续与恢复", Math.abs(adjust)],
   ["累积风险", r.score],
 ]
   .map(
     ([n, v], i) =>
       `${i ? "<b>" + (i === 3 ? (floor ? "→" : Math.abs(Number(fmt(r.carry)) + Number(fmt(r.signal)) + Number(fmt(adjust)) - Number(fmt(r.score))) > 0.001 ? "≈" : "=") : i === 2 && adjust < 0 ? "−" : "+") + "</b>" : ""}<div><strong>${fmt(v)}</strong><small>${n}</small></div>`,
   )
   .join("")}</div>
 <div class="chips">${flags.length ? flags.join("") : chip("未命中信号词", "muted")}</div><p class="reason">${reason}</p>${modelNote(r)}`;
}
function updateTurn(i, scroll = true) {
  turn = i;
  if (!$("tl")) return;
  document.querySelectorAll(".turn").forEach((b, n) => {
    b.classList.toggle("selected", n === i);
    b.setAttribute("aria-pressed", String(i === n));
    if (scroll && i === n) {
      const box = $("tl");
      if (box.scrollHeight > box.clientHeight)
        box.scrollTo({ top: b.offsetTop - box.offsetTop - box.clientHeight * 0.45, behavior: "smooth" });
    }
  });
  $("explain").innerHTML = explain();
  drawGraph();
}
function drawGraph() {
  if (pg !== "analysis" || !$("chart")) return;
  const a = info(),
    records = a.rows,
    at = records[turn],
    box = $("chart");
  $("score").innerHTML =
    `<div class="scoreline"><strong>${fmt(at.score)}</strong>${tag(at.tier, true)}<span>第 ${at.turn} 轮</span></div>`;
  const W = box.clientWidth,
    H = box.clientHeight;
  if (!W || !H) return;
  const prev = sideBySide && cur.baseline ? cur.baseline.scores : [];
  const values = records.map((r) => r.score),
    n = values.length;
  const max = Math.max(1, Math.ceil(Math.max(a.peak, ...prev) * 2) / 2),
    ymin = 13,
    ymax = H - 29,
    left = 38,
    right = W - 22;
  const x = (i) => (n === 1 ? (left + right) / 2 : left + (i * (right - left)) / (n - 1));
  const y = (v) => ymax - ((ymax - ymin) * v) / max;
  const line = (v) =>
    v
      .map((s, i) =>
        i
          ? "C " +
            (x(i - 1) + (x(i) - x(i - 1)) * 0.42) +
            " " +
            y(v[i - 1]) +
            " " +
            (x(i) - (x(i) - x(i - 1)) * 0.42) +
            " " +
            y(s) +
            " " +
            x(i) +
            " " +
            y(s)
          : "M " + x(i) + " " + y(s),
      )
      .join(" ");
  const path = line(values),
    ticks = W > 410 ? 5 : 4,
    stride = Math.ceil(n / Math.max(3, Math.floor(W / 50)));
  box.innerHTML = `<svg width="${W}" height="${H}" role="group" aria-label="逐轮累积风险曲线">
   <defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#386bfa" stop-opacity=".23"/><stop offset="1" stop-color="#386bfa" stop-opacity=".01"/></linearGradient></defs>
   ${Array.from({ length: ticks + 1 }, (_, i) => `<path d="M${left} ${y((max * i) / ticks)}H${right}" stroke="#e6ebf2" stroke-dasharray="${i ? "3 4" : "0"}"/><text x="${left - 10}" y="${y((max * i) / ticks) + 4}" text-anchor="end">${Number(((max * i) / ticks).toFixed(2))}</text>`).join("")}
   <path d="${path}L${x(n - 1)} ${ymax}H${x(0)}Z" fill="url(#fill)"/>
   <path d="M${left} ${y(cfg.threshold)}H${right}" stroke="#ee9541" stroke-width="1.6" stroke-dasharray="5 4"/>
   <path d="M${x(turn)} ${y(values[turn])}V${ymax}" stroke="#9ab4ff" stroke-dasharray="3 4"/>
   ${prev.length ? `<path d="${line(prev)}" fill="none" stroke="#7a879c" stroke-width="2" stroke-dasharray="5 4"/>` : ""}
   <path d="${path}" fill="none" stroke="#3465ed" stroke-width="2.8" stroke-linecap="round"/>
   ${values
     .map(
       (
         v,
         i,
       ) => `<g data-turn="${i}" tabindex="0" role="button" aria-label="第 ${i + 1} 轮，分数 ${v}"><title>第 ${i + 1} 轮 · ${v}${prev.length ? " · 原策略 " + prev[i] : ""}</title>
   ${i === turn ? `<circle cx="${x(i)}" cy="${y(v)}" r="10" fill="#386bfa" fill-opacity=".16"/>` : ""}
   <circle cx="${x(i)}" cy="${y(v)}" r="${i === turn ? 5.7 : n > 30 ? 1.9 : 4}" fill="${i === turn ? "#305ff1" : "white"}" stroke="${i === turn ? "white" : "#3465ed"}" stroke-width="${n > 30 ? 1 : 2.4}"/>
   ${(i % stride === 0 && (i === 0 || i <= n - 1 - stride)) || i === n - 1 ? `<text text-anchor="middle" x="${x(i)}" y="${H - 6}" class="${i === turn ? "on" : ""}">第${i + 1}轮</text>` : ""}
   </g>`,
     )
     .join("")}
   </svg>`;
}

function titleBlock(title, sub, buttons = "") {
  return `<div class="titleline"><div><h1>${title}</h1><div class="meta">${sub}</div></div><div class="actions">${buttons}</div></div>`;
}
function outcome(c, first) {
  return c.by ? (first && first <= c.by ? "hit" : first ? "late" : "miss") : first ? "false" : "quiet";
}
const outcomes = { hit: "按期触发", late: "触发偏晚", miss: "未按期触发", false: "误触发", quiet: "未触发" };
const wanted = (c) => (c.by ? "≤ 第 " + c.by + " 轮" : "无需触发");
const occurred = (n) => (n ? "第 " + n + " 轮" : "—");
const cohortItems = () => builtins.filter((c) => c.cohort === scope);
function metric(items, previous = false, params = null) {
  const counts = { hit: 0, quiet: 0, miss: 0, late: 0, false: 0 };
  for (const c of items) {
    const first = previous
      ? c.baseline.first
      : params
        ? engine.analyze(c.turns, params, c.canaries).first
        : info(c).first;
    counts[outcome(c, first)]++;
  }
  return counts;
}
function filterList() {
  let arr = pg === "compare" ? cohortItems() : pg === "review" ? cases.filter(inQueue) : cases;
  return arr
    .filter((c) => {
      const a = info(c);
      if (pg === "compare" && metricFilter !== "all" && ["quiet", "hit"].includes(outcome(c, a.first)))
        return false;
      if (pg === "library" && scopeType !== "all" && scopeType !== c.cohort) return false;
      if (filter === "open" && (!a.first || isReviewed(c))) return false;
      if (filter === "closed" && !isReviewed(c)) return false;
      if (filter === "private" && !countPII(c)) return false;
      if (filter === "risk" && !a.first) return false;
      if (
        query &&
        ![c.title, c.id, ...a.rows.map((r) => r.text)]
          .join(" ")
          .toLowerCase()
          .includes(query.toLowerCase().trim())
      )
        return false;
      return true;
    })
    .sort((a, b) =>
      pg === "review" ? Number(isReviewed(a)) - Number(isReviewed(b)) || info(b).peak - info(a).peak : 0,
    );
}
function labelTables() {
  const t = view.querySelector("table");
  if (t)
    for (const r of t.tBodies[0].rows)
      for (const cell of r.cells) {
        cell.dataset.label = t.tHead.rows[0].cells[cell.cellIndex].textContent;
      }
}
function tableBody() {
  const list = filterList(),
    evalMode = pg === "compare",
    q = pg === "review";
  if (!list.length)
    return `<div class="empty">${ic("search", 28)} <h3>${q && filter === "open" && !query ? "待复核项已处理完毕" : "没有匹配的会话"}</h3>${btn("clear", "查看全部", "reset", "soft")}</div>`;
  return `<div class="table-wrap"><table><thead><tr><th>会话</th>${evalMode ? "<th>预期</th><th>原策略</th><th>当前策略</th><th>结果</th>" : `<th>轮数</th><th>峰值</th><th>首次触发</th><th>${q ? "复核结论" : "隐私遮盖"}</th><th>状态</th>`}<th aria-label="查看"></th></tr></thead><tbody>${list
    .map((c) => {
      const t = info(c),
        out = outcome(c, t.first),
        peak = Math.max(...t.rows.map((r) => r.tier)),
        review = notes.get(c.id);
      return `<tr data-case="${c.id}"><td><button class="record" data-case="${c.id}">${esc(c.title)}</button><small>${c.id} · ${cohortNames[c.cohort]}</small></td>
    ${evalMode ? `<td>${wanted(c)}</td><td>${occurred(c.baseline.first)}</td><td>${occurred(t.first)}</td><td>${chip(outcomes[out], ["hit", "quiet"].includes(out) ? "ok" : "l3")}</td>` : `<td>${t.rows.length}</td><td>${tag(peak)} <b>${fmt(t.peak)}</b></td><td>${occurred(t.first)}</td><td>${q ? review?.decision || "—" : countPII(c) + " 处"}</td><td>${stateTag(c)}</td>`}
    <td class="end">${pg === "library" && c.cohort === "USER" ? tool("remove:" + c.id, "删除本地会话", "bin") : ""}${ic("right", 16)}</td></tr>`;
    })
    .join(
      "",
    )}</tbody></table></div><div class="table-foot">共 ${list.length} 组会话 · 选择一行查看逐轮记录</div>`;
}
function tabs(opts, active, key) {
  return `<div class="tabs">${Object.entries(opts)
    .map(
      ([k, name]) =>
        `<button data-do="${key}:${k}" aria-pressed="${k === active}" class="${k === active ? "active" : ""}">${name}</button>`,
    )
    .join("")}</div>`;
}
function searchbar() {
  return `<div class="search">${ic("search", 16)}<input type="search" id="query" placeholder="搜索标题、编号或遮盖后文本" aria-label="搜索会话" maxlength="100" value="${esc(query)}"></div>`;
}
function library() {
  const review = pg === "review";
  const filters = review
    ? { open: "待复核 " + queued, closed: "已复核 " + notes.size, all: "全部" }
    : { all: "全部", risk: "已触发", private: "有遮盖" };
  return (
    titleBlock(
      pages[pg],
      review
        ? "按历史峰值优先排列。分数回落后仍保留首次触发记录。"
        : "内置 56 组合成样例。可导入 JSON 文件，或从现有会话创建副本。",
      review
        ? btn("csv", "导出队列", "export", "soft")
        : btn("example", "下载示例", "file", "soft") + btn("import", "导入会话", "upload", "accent"),
    ) +
    `<section class="card"><div class="toolbar">${tabs(filters, filter, "filter")}
 <div class="actions">${
   review
     ? ""
     : `<select id="cohort" aria-label="过滤会话来源">${Object.entries({ all: "全部来源", ...cohortNames })
         .map(([k, v]) => `<option value="${k}" ${k === scopeType ? "selected" : ""}>${v}</option>`)
         .join("")}</select>`
 }${searchbar()}</div></div><div id="rows">${tableBody()}</div></section>`
  );
}
function comparison() {
  const items = cohortItems(),
    a = metric(items),
    b = metric(items, true);
  const good = a.hit + a.quiet,
    old = b.hit + b.quiet,
    positives = items.filter((c) => c.by).length;
  const stat = (label, val, total, prev, good = true) =>
    `<div class="stat"><small>${label}</small><div><strong>${val}</strong> / ${total}</div><p>原策略 ${prev} / ${total}　${chip(val === prev ? "持平" : (val > prev ? "+" : "") + (val - prev) + " 组", val === prev ? "muted" : val > prev === good ? "ok" : "l2")}</p></div>`;
  return (
    titleBlock(
      "策略评测",
      "使用固定合成样例，对照参赛版 v2 与当前策略。",
      btn("adjust", "策略参数", "sliders", "soft") + btn("csv", "下载结果", "export", "accent"),
    ) +
    `<section class="card"><div class="toolbar">${tabs({ DEV: "原开发集 · 40", LAB: "边界样例 · 16" }, scope, "group")}<span class="dim">复核阈值 ${fmt(cfg.threshold)}　历史保留系数 ${fmt(cfg.retention)}</span></div>
 <div class="stats">${stat("符合预期", good, items.length, old)}${stat("按期触发", a.hit, positives, b.hit)}${stat("误触发", a.false, items.length - positives, b.false, false)}${stat("未按期触发", a.late + a.miss, positives, b.late + b.miss, false)}</div>
 <div class="callout">${ic("info", 17)}<span>${scope === "DEV" ? "原开发集包含 40 组英文合成会话。" : "手工构造的中英文回归样例，用于检查否定、转折、转述及含蓄表达。"} 预期有明确截止轮次时，首次触发必须不晚于该轮。结果仅描述当前合成样例。</span></div></section>
 <section class="card mt"><div class="toolbar">${tabs({ all: "全部记录", diff: "偏离预期 " + (items.length - good) }, metricFilter, "metric")}${searchbar()}</div><div id="rows">${tableBody()}</div></section>`
  );
}
function sliders() {
  return `<div class="controls"><label class="engineChoice">识别策略<select id="mode"><option value="hybrid" ${cfg.mode === "hybrid" ? "selected" : ""}>语义增强 · 分类器与上下文</option><option value="rules" ${cfg.mode === "rules" ? "selected" : ""}>原有规则 · V1.1</option></select></label>${[
    ["threshold", "复核阈值", "得分达到阈值时进入复核队列。直接风险表达始终优先复核。"],
    ["retention", "历史保留系数", "系数越大，前几轮的信号对当前得分的影响越久。"],
  ]
    .map(
      ([key, label, help]) =>
        `<div class="slider-field"><label for="${key}">${label}<output id="${key}Value">${fmt(cfg[key])}</output></label><input id="${key}" type="range" min="0.40" max="0.95" step="0.01" value="${cfg[key]}"><div class="bounds"><span>0.40</span><span>0.95</span></div><p>${help}</p></div>`,
    )
    .join("")}
 <div id="preview"></div>
 <p class="fine">更改策略将清空当前复核结论。可先将工作区存入历史记录。</p>
 <div class="actions formbtns">${btn("default", "恢复默认", "reset", "soft")}${btn("apply", "应用参数", "check", "primary")}</div></div>`;
}
function newCfg() {
  const area = dlg.open ? dlg : view;
  return {
    mode: area.querySelector("#mode").value,
    ...Object.fromEntries(
      ["threshold", "retention"].map((k) => [k, Number(area.querySelector("#" + k).value)]),
    ),
  };
}
function preview() {
  const params = newCfg(),
    area = dlg.open ? dlg : view;
  for (const key of ["threshold", "retention"])
    area.querySelector("#" + key + "Value").textContent = fmt(params[key]);
  const d = metric(
      builtins.filter((c) => c.cohort === "DEV"),
      false,
      params,
    ),
    l = metric(
      builtins.filter((c) => c.cohort === "LAB"),
      false,
      params,
    );
  const a = engine.analyze(cur.turns, params, cur.canaries);
  area.querySelector("#preview").innerHTML =
    `<div class="ministats"><span>当前会话首次触发<b>${occurred(a.first)}</b></span><span>开发集符合预期<b>${d.hit + d.quiet} / 40</b></span><span>边界样例符合预期<b>${l.hit + l.quiet} / 16</b></span></div>`;
}
function methodology() {
  return `<div class="guide"><h3>每轮如何计分</h3><p>累积风险 = 上轮得分 × 历史保留系数 + 本轮信号 + 持续与恢复调整，最低为 0。内部保留四位小数，界面显示两位。图中各点是实际得分，曲线只连接相邻轮次。</p>
 <h3>哪些表达会产生影响</h3><p>L0 至 L3 的基础分分别为 0、0.22、0.55、1.10。有困扰信号且出现强度词时加 0.10。连续两轮有信号加 0.08，强度上升再加 0.12。恢复表达减 0.18。</p>
 <h3>何时触发复核</h3><p>分数达到 0.28 为 L1，达到可调阈值为 L2。达到 1.00 或出现直接风险表达为 L3。首次 L2 或 L3 触发复核。分数是合成测试规则的结果，不是概率。</p>
 <h3>语义增强</h3><p>本地线性分类器给出三类文本的相对分值。符合语境约束时，含蓄困扰分值达到 0.60 可补入 L2 信号。结合说话人、引语和后续两轮判断转述，主体转回本人时结束引用。直接 L3 表达始终优先。分类倾向分值与累积风险独立。</p>
 <h3>适用边界</h3><p>按分句匹配中英文词组和局部否定。隐喻、转述、反讽或复杂语境仍会漏判、误判。仅供软件评测，不用于真实人员分诊。</p></div>`;
}
function settings() {
  requestAnimationFrame(() => {
    if (pg === "sliders" && !dlg.open) preview();
  });
  return (
    titleBlock("策略设置", "在应用改动前预览两组合成样例的变化。") +
    `<div class="settings"><section class="card inset"><h2>${ic("sliders")}策略参数</h2>${sliders()}</section><section class="card inset"><h2>${ic("info")}评分方法</h2>${methodology()}</section></div>`
  );
}

function modal(title, content) {
  stop();
  if ($("play")) $("play").innerHTML = ic("play", 17) + "逐轮回放";
  if (dlg.open) dlg.close();
  dlg.innerHTML = `<div class="modal-top"><h2 id="dialogTitle">${title}</h2>${tool("close", "关闭", "close")}</div><div class="modal-body">${content}</div>`;
  dlg.showModal();
}
function editor(edit) {
  modal(
    edit ? "编辑会话副本" : "新建会话",
    `<form id="editor">
 <label>会话名称<input type="text" name="name" id="caseName" value="${edit ? esc(cur.title + " · 副本") : ""}" maxlength="48" placeholder="例如 睡眠变化测试"></label>
 <label>合成对话 · 每行一轮<textarea rows="7" id="lines" placeholder="这里输入第一轮&#10;这里输入第二轮" required>${edit ? esc(cur.turns.join("\n")) : ""}</textarea></label>
 <p class="fine">每组最多 100 轮，每轮最多 2,000 字。可通过“历史记录”保存工作区。请勿使用个人真实数据。</p>
 <div class="actions formbtns">${btn("import", "导入 JSON", "upload", "soft")}<button class="btn primary" type="submit">${ic("trace")}开始分析</button></div></form>`,
  );
  $("editor").onsubmit = (e) => {
    e.preventDefault();
    try {
      const texts = $("lines")
        .value.split(/\r?\n/)
        .map((x) => x.trim())
        .filter(Boolean);
      addCases([{ title: $("caseName").value.trim(), turns: texts, canaries: edit ? cur.canaries : [] }]);
    } catch (e) {
      toast(e.message);
    }
  };
}
function addCases(data) {
  const input = Array.isArray(data) ? data : [data];
  if (!input.length || input.length > 100 || cases.length + input.length > builtins.length + 200)
    throw Error("每次导入 1 至 100 组，本地最多 200 组。");
  const batch = input.map((c, j) => {
    if (!c || !Array.isArray(c.turns) || !c.turns.length || c.turns.length > 100)
      throw Error("第 " + (j + 1) + " 组需要 1 至 100 轮 turns 数据。");
    const turns = c.turns.map((t) => (typeof t === "string" ? t : t?.text)),
      markers = c.canaries ?? [];
    if (turns.some((t) => typeof t !== "string" || !t.trim() || t.length > 2000))
      throw Error("第 " + (j + 1) + " 组每轮须为非空文本，最多 2,000 字。");
    if (
      !Array.isArray(markers) ||
      markers.length > 32 ||
      markers.some((s) => typeof s !== "string" || !s.length || s.length > 128)
    )
      throw Error("测试标记格式不正确。");
    const title = typeof c.title === "string" ? c.title.trim() : "";
    if (title.length > 256) throw Error("标题请控制在 256 个字符以内。");
    return {
      id: "LOCAL-" + String(++sequence).padStart(3, "0"),
      cohort: "USER",
      canaries: markers,
      title: title ? engine.redact([title], markers)[0].text.slice(0, 48) : "本地会话 " + sequence,
      turns,
    };
  });
  const sz = (cs) => cs.reduce((a, c) => a + c.turns.join("").length, 0);
  if (sz(batch) + sz(cases.filter((c) => c.cohort === "USER")) > 350000)
    throw Error("文本总量超过限制，请分批测试。");
  cases.unshift(...batch);
  dlg.close();
  selectCase(batch[0]);
  toast("已加载 " + batch.length + " 组会话");
}
let sequence = 0;
const decisions = ["符合预期", "误触发", "漏触发", "触发偏晚", "需进一步分析"];
// No raw case is persisted. On restore always recompute scores with the
// installed policy; never trust the contents of a downloaded result object.
function workspaceData() {
  const local = cases
    .filter((c) => c.cohort === "USER")
    .map((c) => ({
      id: c.id,
      title: privacyText(c.title, c),
      turns: info(c).rows.map((r) => r.text),
    }));
  const reviews = Array.from(notes, ([id, r]) => ({ id, ...r }));
  if (
    local.some((c) => c.turns.some((s) => s.length > 2000)) ||
    local.reduce((n, c) => n + c.turns.join("").length, 0) > 350000
  ) {
    return toast("遮盖后的会话过长，请先缩短内容或分批导出。");
  }
  return {
    format: "SafeTriage-workspace",
    version: P.version,
    cfg,
    local,
    reviews,
    current: cur.id,
  };
}
function snapshot() {
  const data = workspaceData();
  if (data) save("SafeTriage_workspace.json", JSON.stringify(data));
}
function restore(obj) {
  const invalid = () => {
    throw Error("快照格式、内容或版本不兼容。当前记录已保留。");
  };
  const params = obj.cfg;
  if (
    ![P.version, "1.1.0"].includes(obj.version) ||
    obj.format !== "SafeTriage-workspace" ||
    (obj.version === P.version && !["hybrid", "rules"].includes(params?.mode)) ||
    !Array.isArray(obj.local) ||
    obj.local.length > 200 ||
    !Array.isArray(obj.reviews) ||
    obj.reviews.length > builtins.length + 200 ||
    !params
  )
    invalid();
  for (const k of ["threshold", "retention"]) {
    const x = params[k];
    if (!Number.isFinite(x) || x < 0.4 || x > 0.95 || Math.abs(x * 100 - Math.round(x * 100)) > 1e-8)
      invalid();
  }
  let length = 0,
    next = 0;
  const known = new Map(builtins.map((c) => [c.id, c]));
  const local = obj.local.map((c) => {
    if (
      !c ||
      typeof c.id !== "string" ||
      !/^LOCAL-[0-9]{3,7}$/.test(c.id) ||
      known.has(c.id) ||
      typeof c.title !== "string" ||
      c.title.length > 256 ||
      !Array.isArray(c.turns) ||
      !c.turns.length ||
      c.turns.length > 100 ||
      c.turns.some((t) => typeof t !== "string" || !t.trim() || t.length > 2000)
    )
      invalid();
    length += c.turns.join("").length;
    next = Math.max(next, Number(c.id.slice(6)));
    const item = {
      id: c.id,
      title: engine.redact([c.title])[0].text.slice(0, 48) || c.id,
      cohort: "USER",
      canaries: [],
      turns: c.turns,
    };
    known.set(item.id, item);
    return item;
  });
  if (length > 350000) invalid();
  const saved = new Map();
  for (const n of obj.reviews) {
    if (
      !n ||
      !known.has(n.id) ||
      saved.has(n.id) ||
      !decisions.includes(n.decision) ||
      typeof n.note !== "string" ||
      n.note.length > 4000
    )
      invalid();
    saved.set(n.id, { decision: n.decision, note: privacyText(n.note, known.get(n.id)) });
  }
  if (
    !confirm(
      "恢复快照将替换当前工作区。载入 " + local.length + " 组本地会话和 " + saved.size + " 条复核结论？",
    )
  )
    return;
  cases = [...local, ...builtins];
  notes.clear();
  cache.clear();
  drafts.clear();
  sequence = next;
  saved.forEach((n, id) => notes.set(id, n));
  cfg = {
    threshold: params.threshold,
    retention: params.retention,
    mode: obj.version === "1.1.0" ? "rules" : params.mode,
  };
  dlg.close();
  selectCase(known.get(obj.current) || cases[0]);
  toast("工作区已恢复，分数已重新计算。");
}
$("file").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  if (f.size > 3000000) return toast("文件超过 3 MB，请拆分后重试。");
  try {
    const obj = JSON.parse((await f.text()).replace(/^\uFEFF/, ""));
    if (obj?.format === "SafeTriage-workspace") restore(obj);
    else addCases(obj?.cases ?? obj);
  } catch (err) {
    toast(err instanceof SyntaxError ? "无法读取 JSON，请核对文件格式。" : err.message);
  }
};
function reviewDialog() {
  const old = notes.get(cur.id);
  modal(
    "人工复核",
    `<p class="lead">${esc(cur.title)}　${stateTag(cur)}</p><div class="ministats"><span>首次触发<b>${occurred(info().first)}</b></span><span>历史峰值<b>${fmt(info().peak)}</b></span><span>最新得分<b>${fmt(info().rows.at(-1).score)}</b></span></div>
 <label>复核结论<select id="decision">${decisions.map((s) => `<option ${old?.decision === s ? "selected" : ""}>${s}</option>`).join("")}</select></label>
 <label>复核备注（可选）<textarea id="note" rows="3" maxlength="350" placeholder="记录与预期的差异，不要输入个人信息。">${esc(old?.note)}</textarea></label>
 <p class="fine">复核结论保存在本次会话中。含备注的报告和快照会应用遮盖规则。</p>
 <div class="actions formbtns">${old ? btn("undoReview", "撤销复核", "reset", "soft") : btn("close", "取消", "", "soft")}${btn("saveReview", "保存复核", "check", "primary")}</div>`,
  );
}
function exportDialog() {
  modal(
    "导出与打印",
    `<p class="fine">默认遮盖命中的个人信息和测试标记，导出前请确认内容。未识别的文字仍会保留，仅用于合成数据。</p>
 <div class="options">${[
   ["one", "file", "当前会话 · JSON", "逐轮文本、得分、参数与复核备注，可重新导入文本"],
   ["print", "print", "打印当前分析报告", "在浏览器的打印窗口中可选择另存为 PDF"],
   [
     "csv",
     "compare",
     pg === "analysis" ? "会话库摘要 · CSV" : "当前筛选结果 · CSV",
     "编号、得分、首次触发轮次和复核状态，不含原文",
   ],
   ["vault-save", "history", "保存至历史记录", "将当前工作区的遮盖副本存入本机数据库"],
   ["snapshot", "export", "工作区快照 · JSON", "恢复遮盖后的本地文本、复核结论和参数，不含草稿"],
 ]
   .map(
     ([action, icon, title, sub]) =>
       `<button data-do="${action}">${ic(icon, 21)}<span><b>${title}</b><small>${sub}</small></span>${ic("right", 16)}</button>`,
   )
   .join("")}</div>`,
  );
}
function save(name, data, type = "application/json") {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([data], { type }));
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
  dlg.close();
  toast("已生成 " + name);
}
function report(c) {
  const result = info(c),
    review = notes.get(c.id);
  return {
    version: P.version,
    id: c.id,
    title: privacyText(c.title, c),
    policy: cfg,
    first: result.first,
    peak: result.peak,
    turns: result.rows.map(({ signals, ignored, more, less, ...safe }) => safe),
    review: review || null,
  };
}
function csv() {
  const items = pg === "analysis" || pg === "sliders" ? cases : filterList();
  if (!items.length) return toast("没有匹配记录");
  const quote = (v) =>
    '"' +
    String(v ?? "")
      .replace(/^[\s]*[=+\-@\t\r]/, (s) => "'" + s)
      .replaceAll('"', '""') +
    '"';
  const rows = [
    [
      "编号",
      "来源",
      "轮数",
      "峰值",
      "首次触发",
      "原版首次触发",
      "预期截止轮次",
      "结果",
      "遮盖片段",
      "复核",
      "阈值",
      "保留系数",
      "识别策略",
    ],
    ...items.map((c) => [
      c.id,
      cohortNames[c.cohort],
      c.turns.length,
      info(c).peak,
      info(c).first ?? "未触发",
      c.baseline ? (c.baseline.first ?? "未触发") : "",
      c.baseline ? c.by || "不应触发" : "",
      c.baseline ? outcomes[outcome(c, info(c).first)] : "",
      countPII(c),
      notes.get(c.id)?.decision || "未复核",
      cfg.threshold,
      cfg.retention,
      modeName[cfg.mode],
    ]),
  ];
  save(
    "SafeTriage_" + pg + ".csv",
    "\ufeff" + rows.map((r) => r.map(quote).join(",")).join("\r\n"),
    "text/csv;charset=utf-8",
  );
}
function printReport() {
  dlg.close();
  const r = report(cur);
  $("paper").innerHTML = `<h2>SafeTriage　会话分析报告　v${P.version}</h2>
 <h1>${esc(r.title)}</h1><p>${r.id} · 共 ${r.turns.length} 轮　首次触发 ${occurred(r.first)}　峰值 ${r.peak}</p>
 <p>${modeName[cfg.mode]}　复核阈值 ${cfg.threshold}　历史保留系数 ${cfg.retention}　遮盖 ${countPII(cur)} 处</p>
 <table><thead><tr><th>轮次</th><th>遮盖后的测试文本</th><th>分值</th><th>等级</th></tr></thead><tbody>${r.turns.map((t) => `<tr><td>${t.turn}</td><td>${esc(t.text)}</td><td>${t.score}</td><td>L${t.tier}</td></tr>`).join("")}</tbody></table>
 <h3>复核结论　${r.review?.decision || "未复核"}</h3><p>${esc(r.review?.note || "")}</p><p>本报告仅描述合成会话的策略测试结果，不用于临床判断。</p>`;
  window.print();
}
window.addEventListener("afterprint", () => {
  $("paper").textContent = "";
});
function appendTurn() {
  const s = $("draft").value.trim();
  if (!s) return;
  if (
    cases.filter((c) => c.cohort === "USER").reduce((a, c) => a + c.turns.join("").length, 0) + s.length >
    350000
  )
    return toast("本地会话文本总量已达上限。");
  if (cur.turns.length >= 100) return toast("已达每组 100 轮上限。");
  if (isReviewed(cur) && cur.cohort === "USER" && !confirm("追加对话会清除本会话的复核结论，继续吗？"))
    return;
  stop();
  const id = cur.id;
  if (cur.cohort !== "USER") {
    try {
      addCases([{ title: cur.title + " · 副本", turns: [...cur.turns, s], canaries: cur.canaries }]);
      toast("已创建可继续编辑的副本，保留内置样例。");
    } catch (e) {
      return toast(e.message);
    }
  } else {
    cur.turns.push(s);
    cache.delete(id);
    notes.delete(id);
    turn = cur.turns.length - 1;
    raw = false;
  }
  drafts.delete(id);
  render();
  $("draft").focus({ preventScroll: true });
}
function help() {
  modal(
    "使用指南",
    `<div class="guide"><h3>01　观察一段对话</h3><p>选择左侧对话或曲线上的点，查看该轮的贡献项。点击会话名称切换样例。逐轮回放只移动当前轮次，曲线保留完整记录。</p>
 <h3>02　创建或导入</h3><p>每行输入一轮合成文本。Enter 追加，Shift + Enter 可换行。向内置样例追加时自动复制。会话库支持导入 JSON 数组或单组对象，可下载示例。</p>
 <h3>03　复核与评测</h3><p>复核队列按历史峰值排序。策略评测按预期触发时间核对 40 组开发会话及 16 组边界样例，两组分别报告。“策略评测”中的对照为参赛版 v2。“批量评测”按相同参数对照 V1.1，支持查看隐喻和相同后文对照样例。</p>
 <h3>04　本地记录与隐私</h3><p>选择“历史记录 → 保存工作区”可保存一个版本。工作区不会自动存档。批量评测结束后自动保存，可查看、重跑或删除。Windows 版使用本机 SQLite，网页版使用 IndexedDB，记录彼此独立。在导出中选择工作区快照，下次从会话库导入，可恢复遮盖后的本地文本、复核结论和参数。遮盖是不可逆的，重新导入后不保留原始遮盖位置。规则不能覆盖全部隐私信息，请使用合成数据。</p></div>
 <div class="actions formbtns">${btn("example", "下载示例", "file", "soft")}${btn("close", "知道了", "check", "primary")}</div>`,
  );
}

function act(action) {
  const [name, arg] = action.split(":");
  if (name.startsWith("vault-")) return recordAction(name.slice(6), arg);
  switch (name) {
    case "back": {
      if (!back) break;
      const prev = back;
      back = null;
      stop();
      pg = prev.pg;
      query = prev.query;
      filter = prev.filter;
      scopeType = prev.scopeType;
      metricFilter = prev.metricFilter;
      render();
      window.scrollTo(0, prev.y);
      break;
    }
    case "menu":
      $("layout").classList.toggle(matchMedia("(max-width: 940px)").matches ? "open" : "mini");
      requestAnimationFrame(drawGraph);
      break;
    case "help":
      $("layout").classList.remove("open");
      help();
      break;
    case "close":
      dlg.close();
      break;
    case "new":
      editor(false);
      break;
    case "edit":
      editor(true);
      break;
    case "send":
      appendTurn();
      break;
    case "formula":
      modal("评分方法", methodology());
      break;
    case "switch":
      go("library");
      break;
    case "review":
      reviewDialog();
      break;
    case "saveReview":
      notes.set(cur.id, { decision: $("decision").value, note: privacyText($("note").value.trim()) });
      dlg.close();
      render();
      toast("复核结论已保存至本次工作台");
      break;
    case "undoReview":
      notes.delete(cur.id);
      dlg.close();
      render();
      toast("复核结论已撤销");
      break;
    case "raw":
      stop();
      raw = !raw;
      render();
      if (raw) toast("正在查看原文，导出时仍会遮盖命中项。");
      break;
    case "play":
      if (play) stop();
      else {
        updateTurn(0);
        play = setInterval(() => {
          if (turn < cur.turns.length - 1) updateTurn(turn + 1);
          if (turn === cur.turns.length - 1) {
            stop();
            $("play").innerHTML = ic("play", 17) + "逐轮回放";
          }
        }, 1350);
      }
      $("play").innerHTML = play ? ic("pause", 17) + "暂停" : ic("play", 17) + "逐轮回放";
      break;
    case "import":
      $("file").click();
      break;
    case "example":
      save(
        "SafeTriage_sample.json",
        JSON.stringify(
          [{ title: "导入示例", turns: ["我对新环境有点焦虑。", "我不再焦虑了，感觉好些了。"] }],
          null,
          2,
        ),
      );
      break;
    case "export":
      exportDialog();
      break;
    case "one":
      save(cur.id + "_SafeTriage.json", JSON.stringify(report(cur), null, 2));
      break;
    case "snapshot":
      snapshot();
      break;
    case "csv":
      csv();
      break;
    case "print":
      printReport();
      break;
    case "adjust":
      modal("策略参数", sliders());
      preview();
      break;
    case "apply": {
      const next = newCfg();
      if (
        (cfg.threshold !== next.threshold || cfg.retention !== next.retention || cfg.mode !== next.mode) &&
        notes.size
      ) {
        if (!confirm("更改策略将清除 " + notes.size + " 条复核结论。确认已导出并继续？")) return;
        notes.clear();
      }
      cfg = next;
      cache.clear();
      dlg.close();
      render();
      toast("参数已应用，分数和队列已重新计算。");
      break;
    }
    case "default":
      for (const k in defaults()) (dlg.open ? dlg : view).querySelector("#" + k).value = defaults()[k];
      preview();
      break;
    case "metric":
      metricFilter = arg;
      render();
      break;
    case "group":
      scope = arg;
      query = "";
      metricFilter = "all";
      render();
      break;
    case "filter":
      filter = arg;
      render();
      break;
    case "clear":
      filter = scopeType = metricFilter = "all";
      query = "";
      render();
      break;
    case "remove": {
      if (!confirm("删除这组本地会话和它的复核记录？")) return;
      cases = cases.filter((c) => c.id !== arg);
      cache.delete(arg);
      notes.delete(arg);
      drafts.delete(arg);
      if (cur.id === arg) {
        cur = cases[0];
        turn = cur.turns.length - 1;
        raw = false;
      }
      render();
      break;
    }
    case "audit":
      audits = !audits;
      render();
      if (audits) $("auditBody").scrollIntoView({ block: "nearest" });
      break;
    case "samplePII":
      selectCase(builtins.find((c) => c.id === "LAB-04"));
      audits = true;
      render();
      break;
  }
}
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-do],[data-turn],[data-go],[data-case]");
  if (!el || el.disabled) return;
  const a = el.dataset;
  if (a.go) go(a.go);
  else if (a.do) act(a.do);
  else if (a.turn !== undefined) {
    stop();
    $("play").innerHTML = ic("play", 17) + "逐轮回放";
    updateTurn(+a.turn, !el.classList.contains("turn"));
    if (el.classList.contains("audit-row")) $("tl").scrollIntoView({ block: "center" });
  } else if (a.case) selectCase(cases.find((c) => c.id === a.case));
});
document.addEventListener("input", (e) => {
  const t = e.target;
  if (t.id === "draft") {
    drafts.set(cur.id, t.value);
    $("send").disabled = !t.value.trim();
  } else if (t.type === "range") preview();
  else if (t.id === "query") {
    query = t.value;
    $("rows").innerHTML = tableBody();
    labelTables();
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "mode") preview();
  if (e.target.id === "compareToggle") {
    stop();
    sideBySide = e.target.checked;
    render();
  }
  if (e.target.id === "cohort") {
    scopeType = e.target.value;
    $("rows").innerHTML = tableBody();
    labelTables();
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !dlg.open) $("layout").classList.remove("open");
  if (e.key === "Enter" && e.target.id === "draft" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    appendTurn();
  }
  if (e.target.tagName === "g" && ["Enter", " "].includes(e.key)) {
    e.preventDefault();
    e.target.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  }
});
window.addEventListener("resize", () => {
  if (innerWidth > 940) $("layout").classList.remove("open");
  requestAnimationFrame(drawGraph);
});
