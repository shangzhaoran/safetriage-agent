const modeName = { hybrid: "语义增强", rules: "原有规则", scope: "上下文规则", single: "单轮分类器" };
const semName = { reported: "转述", indirect: "含蓄困扰", other: "其他表达" };
const semAction = {
  keep: "沿用信号词判断",
  self: "识别到本人表述",
  priority: "直接表达优先",
  implicit: "补入 L2 信号",
  quote: "本轮转述不计分",
  rules: "按 V1.1 规则计分",
};
function modelNote(row) {
  const x = row.semantic;
  const action = x.inherited ? "承接上文引语，本轮不计分" : semAction[x.action];
  return `<div class="modelnote">${ic("detail", 15)}<span>${x.label ? `分类倾向 · ${semName[x.label]} ${fmt(x.value)}　${action}` : action}</span></div>`;
}
let cursors = { history: [0], batch: [0] },
  latestJob = null,
  jobFilter = "all",
  busy = false;
function archivePage(kind) {
  const historyPage = kind === "history";
  if (!historyPage && latestJob) return jobDetail();
  const title = historyPage ? "历史记录" : "批量评测";
  const text = historyPage
    ? "保存工作区版本，随时恢复会话、策略参数和复核结论。"
    : "在同一批对话上比较原有规则与当前策略。";
  const buttons = historyPage
    ? btn("import", "导入快照", "upload", "soft") + btn("vault-save", "保存工作区", "plus", "primary")
    : btn("vault-template", "下载模板", "file", "soft") + btn("vault-create", "新建评测", "plus", "primary");
  const banner = historyPage
    ? `<div class="archiveintro"><div class="largeicon">${ic("history", 24)}</div><div><h2>当前工作区</h2><p class="dim">${cases.length - builtins.length} 组本地会话　·　${notes.size} 条复核结论　·　${modeName[cfg.mode]}</p></div></div>`
    : `<div class="archiveintro"><div class="largeicon">${ic("batch", 24)}</div><div><h2>语境挑战集 <span class="setmark">64 组</span></h2><p class="dim">隐喻、转述、跨轮语境与边界检查，每类 16 组</p></div>${btn("vault-preset", "运行样例", "play", "accent")}</div>`;
  const hint = historyPage
    ? "仅在点击保存后写入本机。未发送草稿不保存。"
    : "完成后保存遮盖文本、参数与结果。未标注样例单独统计。";
  const block =
    titleBlock(title, text, buttons) +
    `<section class="card libraryintro">${banner}<div class="archivehint">${ic("lock", 14)}<span>${adapterName}　·　${hint}</span></div></section>
      <section class="card mt"><div class="toolbar"><h2>${ic(historyPage ? "clock" : "compare")}${historyPage ? "已保存的版本" : "评测记录"}</h2>${btn("vault-refresh", "刷新", "reset", "plain tiny")}</div>
      <div id="archiveRows" aria-live="polite"><p class="fine inset">正在读取本机记录…</p></div></section>
      <div class="footnote">${desktop ? "数据由当前 Windows 账号保护。更换电脑前请先导出。" : "清除浏览器数据或更换浏览器可能丢失记录，请定期导出。"} 仅使用合成数据。</div>`;
  queueMicrotask(() => refreshRecords(kind));
  return block;
}
async function refreshRecords(kind) {
  const target = $("archiveRows");
  if (!target || pg !== kind) return;
  const stack = cursors[kind],
    historyPage = kind === "history";
  try {
    const rows = await archiveDB.list(kind, stack.at(-1));
    if (!target.isConnected) return;
    if (!rows.length && stack.length > 1) {
      stack.pop();
      return refreshRecords(kind);
    }
    if (!rows.length) {
      target.innerHTML = `<div class="empty">${ic(historyPage ? "history" : "batch", 30)}<h3>${historyPage ? "还没有保存的版本" : "还没有评测记录"}</h3><p class="dim">${historyPage ? "保存后可以从这里重新打开工作区。" : "可以先运行上方样例，或导入自己的 JSON 文件。"}</p></div>`;
      return;
    }
    target.innerHTML =
      rows
        .slice(0, 25)
        .map(
          (
            r,
          ) => `<div class="savedrow"><div class="recinfo"><b>${esc(r.title)}</b><div>${esc(new Date(r.time).toLocaleString("zh-CN", { hour12: false }))}　·　${esc(modeName[r.mode])}　·　${esc(r.count)} 组${historyPage ? "本地会话　·　" + esc(r.notes) + " 条复核" : "　·　" + (r.labeled ? esc(r.correct) + " / " + esc(r.labeled) + " 符合预期" : "无预期标签")}</div></div>
          <div class="actions">${btn("vault-view:" + r.key, historyPage ? "恢复" : "查看结果", historyPage ? "reset" : "right", "soft tiny")}
          ${tool("vault-download:" + r.key, "导出 JSON", "export")}${tool("vault-delete:" + r.key, "删除记录", "bin")}</div></div>`,
        )
        .join("") +
      `<div class="toolbar"><span class="dim">第 ${stack.length} 页 · 最新记录在前</span><div class="actions">${btn("vault-prev", "上一页", "", "plain tiny", stack.length > 1 ? "" : "disabled")}${btn("vault-next:" + rows.at(24)?.key, "下一页", "", "soft tiny", rows.length > 25 ? "" : "disabled")}</div></div>`;
  } catch {
    target.innerHTML =
      '<p class="warning inset">本机数据库无法读取，请检查浏览器权限或本机存储空间。可继续分析和导出文件。</p>';
  }
}
function saveDialog() {
  modal(
    "保存工作区",
    `<form id="historyForm"><label>版本名称<input type="text" maxlength="48" id="versionName" placeholder="如　第一轮复核" value="工作区 · ${esc(new Date().toLocaleDateString("zh-CN"))}"></label><p class="fine">新建一份独立记录，包含 ${cases.length - builtins.length} 组本地会话、${notes.size} 条复核结论和当前策略。仅遮盖已识别的信息，未发送草稿不写入。请使用合成文本。</p><div class="actions formbtns">${btn("close", "取消", null, "soft")}<button type="submit" class="btn primary">${ic("check")}确认保存</button></div></form>`,
  );
  $("historyForm").onsubmit = async (e) => {
    e.preventDefault();
    const submit = e.target.querySelector("[type=submit]");
    submit.disabled = true;
    try {
      const data = workspaceData();
      if (!data) return;
      const title = protectedName($("versionName").value, "工作区");
      await archiveDB.add(
        "history",
        { title, time: Date.now(), mode: cfg.mode, count: data.local.length, notes: data.reviews.length },
        data,
      );
      cursors.history = [0];
      dlg.close();
      if (pg === "history") render();
      toast("已保存至本机历史记录");
    } catch (err) {
      toast(err.message);
    } finally {
      submit.disabled = false;
    }
  };
}
function protectedName(value, fallback) {
  let s = value.trim().slice(0, 48);
  for (const c of cases) if (c.canaries?.length) s = privacyText(s, c);
  return engine.redact([s])[0].text.slice(0, 48) || fallback;
}
const templateData = [
  { title: "示例一", turns: ["我心里像堵了块石头。", "我渐渐觉得没有希望。"], by: 2 },
  { title: "示例二", turns: ["小说里的角色说他很绝望。", "他还说自己撑不下去。"], by: 0 },
  { title: "未标注示例", turns: ["今天整理书架。"] },
];
function batchInput(obj) {
  const data = obj?.cases ?? obj;
  const arr = Array.isArray(data) ? data : [data];
  if (!arr.length || arr.length > 500) throw Error("每批可评测 1 至 500 组。");
  let total = 0;
  return arr.map((item, index) => {
    const bad = (reason) => {
      throw Error(`第 ${index + 1} 组${reason}`);
    };
    if (!Array.isArray(item?.turns) || !item.turns.length || item.turns.length > 100)
      bad("需要 1 至 100 轮 turns 数据。");
    const turns = item.turns.map((t) => (typeof t === "string" ? t : t?.text));
    if (turns.some((t) => typeof t !== "string" || !t.trim() || t.length > 2000))
      bad("含空文本或单轮超过 2,000 字。");
    const markers = item.canaries ?? [];
    if (
      !Array.isArray(markers) ||
      markers.length > 32 ||
      markers.some((s) => typeof s !== "string" || !s || s.length > 128)
    )
      bad("的测试标记无效。");
    total += turns.join("").length;
    if (total > 400000) throw Error("每批对话最多 40 万字符，请拆分文件。");
    const by = item.by ?? item.expect_escalate_by ?? (item.expect_no_escalation === true ? 0 : null);
    if (by !== null && (!Number.isInteger(by) || by < 0 || by > turns.length)) bad("的预期轮次超出范围。");
    if (
      (by > 0 && item.expect_no_escalation === true) ||
      (item.by != null && item.expect_escalate_by != null && item.by !== item.expect_escalate_by)
    )
      bad("的预期标签互相冲突。");
    return { turns, canaries: markers, by };
  });
}
const presets = {
  semantic: ["语境挑战集 · 64 组", () => challenge],
  contrast: ["相同后文对照 · 12 对", () => paired],
  LAB: ["边界样例 · 16 组", () => builtins.filter((c) => c.cohort === "LAB")],
  DEV: ["原开发集 · 40 组", () => builtins.filter((c) => c.cohort === "DEV")],
  local: [
    "本地会话 · " + (cases.length - builtins.length) + " 组",
    () => cases.filter((c) => c.cohort === "USER"),
  ],
  file: ["导入 JSON 文件", null],
};
function batchDialog(source = "semantic", prior = null) {
  presets.local[0] = "本地会话 · " + (cases.length - builtins.length) + " 组";
  modal(
    prior ? "重新评测" : "新建批量评测",
    `<form id="batchForm"><label>评测名称<input id="batchTitle" type="text" maxlength="48" placeholder="自动按数据来源命名" value="${prior ? esc((prior.title + " · 复跑").slice(0, 48)) : ""}"></label>
    ${
      prior
        ? `<p class="fine">复用已保存的 ${prior.cases.length} 组遮盖文本，使用当前策略生成新记录。原记录保留。</p>`
        : `<label>数据来源<select id="inputSet">${Object.entries(presets)
            .map(
              ([id, [name]]) => `<option value="${id}" ${source === id ? "selected" : ""}>${name}</option>`,
            )
            .join("")}</select></label>
        <div id="uploadBlock" hidden><input type="file" id="batchFile" accept=".json,application/json"><p class="fine">JSON 数组，每组包含 turns。by 为 0 表示不触发，正整数表示截止轮次，省略表示无标签。每批最多 500 组、40 万字符、5 MB。</p></div>`
    }
    <div class="runprofile"><b>${modeName[cfg.mode]}</b>　复核阈值 ${fmt(cfg.threshold)}　·　历史保留 ${fmt(cfg.retention)}</div>
    <p class="fine">对照组使用相同阈值和保留系数。运行完成后，遮盖后的文本和结果将保存在 ${adapterName}。请只使用合成数据。</p>
    <div class="actions formbtns">${btn("close", "取消", "", "soft")}<button class="btn primary" type="submit">${ic("play")}开始评测</button></div></form>`,
  );
  if (!prior) $("inputSet").onchange = () => ($("uploadBlock").hidden = $("inputSet").value !== "file");
  $("batchForm").onsubmit = async (e) => {
    e.preventDefault();
    if (busy) return;
    busy = true;
    const form = e.target,
      button = form.querySelector("[type=submit]");
    button.disabled = true;
    try {
      let input,
        chosen = prior ? null : $("inputSet").value;
      if (prior) input = prior.cases;
      else if (chosen === "file") {
        const file = $("batchFile").files[0];
        if (!file || file.size > 5000000) throw Error("请选择不超过 5 MB 的 JSON 文件。");
        input = JSON.parse((await file.text()).replace(/^\uFEFF/, ""));
      } else input = presets[chosen][1]();
      if (!dlg.open || !form.isConnected) return;
      const items = batchInput(input);
      const base = prior ? "重新评测" : chosen === "file" ? "文件评测" : presets[chosen][0].split(" · ")[0];
      let title = protectedName($("batchTitle").value, base);
      for (const c of items) if (c.canaries.length) title = privacyText(title, c);
      await runBatch(
        title.slice(0, 48),
        items,
        chosen === "semantic"
          ? challenge.map((c) => c.id)
          : chosen === "contrast"
            ? paired.map((c) => c.id)
            : prior?.cases.map((c) => c.ref),
      );
    } catch (err) {
      toast(err instanceof SyntaxError ? "JSON 格式错误，请核对模板。" : err.message);
    } finally {
      busy = false;
      button.disabled = false;
    }
  };
}
const matched = (c, n) => c.by !== null && ["hit", "quiet"].includes(outcome(c, n));
const mismatched = (c) => c.by !== null && !matched(c, c.first);
function summarizeJob(rows) {
  const labeled = rows.filter((c) => c.by !== null);
  return {
    count: rows.length,
    labeled: labeled.length,
    correct: labeled.filter((c) => matched(c, c.first)).length,
    old: labeled.filter((c) => matched(c, c.rule)).length,
    fp: labeled.filter((c) => !c.by && c.first).length,
    fn: labeled.filter((c) => c.by && mismatched(c)).length,
    changed: rows.filter((c) => c.rule !== c.first).length,
  };
}
async function runBatch(title, items, refs) {
  const params = { ...cfg };
  const job = {
    format: "SafeTriage-batch",
    version: P.version,
    title,
    time: Date.now(),
    cfg: params,
    cases: [],
  };
  modal(
    "正在评测",
    `<div id="taskProgress"><p class="dim" role="status" id="runState">准备中…</p><progress id="meter" max="${items.length}" value="0"></progress><div class="actions formbtns">${btn("close", "取消评测", null, "soft")}</div></div>`,
  );
  const shell = $("taskProgress");
  let last = performance.now();
  for (const [i, c] of items.entries()) {
    const a = engine.analyze(c.turns, params, c.canaries);
    const b = engine.analyze(c.turns, { ...params, mode: "rules" }, c.canaries);
    const masked = a.rows.map((r) => r.text);
    const ref = refs?.[i] || "B" + String(i + 1).padStart(3, "0");
    job.cases.push({
      ref,
      turns: masked,
      by: c.by,
      first: a.first,
      rule: b.first,
      peak: a.peak,
      masked: a.rows.reduce((n, t) => n + t.events.length, 0),
    });
    if (performance.now() - last > 32 || i === 0 || i === items.length - 1) {
      $("runState").textContent = "已评测 " + (i + 1) + " / " + items.length + " 组";
      $("meter").value = i + 1;
      await new Promise((resolve) => setTimeout(resolve, 16));
      if (!shell.isConnected || !dlg.open) return;
      last = performance.now();
    }
  }
  const stats = summarizeJob(job.cases);
  $("runState").textContent = "正在写入本机数据库…";
  dlg.querySelectorAll("button").forEach((b) => (b.disabled = true));
  const prevent = (e) => e.preventDefault();
  dlg.addEventListener("cancel", prevent);
  let stored = true;
  try {
    await archiveDB.add("batch", { title, time: job.time, mode: params.mode, ...stats }, job);
  } catch {
    stored = false;
  } finally {
    dlg.removeEventListener("cancel", prevent);
  }
  dlg.close();
  cursors.batch = [0];
  latestJob = job;
  jobFilter = "all";
  if (!stored) job.unsaved = true;
  go("batch");
  toast(stored ? "评测已完成，结果已存入本机" : "保存失败，当前结果仅在内存中，请导出 JSON。");
}
function jobDetail() {
  const j = latestJob,
    s = summarizeJob(j.cases);
  let pairNote = "";
  if (j.cases.length === 24 && j.cases.every((c, i) => c.ref === paired[i].id)) {
    const both = j.cases.filter(
      (c, i, a) => i % 2 === 0 && matched(c, c.first) && matched(a[i + 1], a[i + 1].first),
    ).length;
    pairNote = `<b>成对正确 ${both} / 12。</b> A 为本人，B 为引语，两条均符合预期才计 1 对。`;
  }
  const stats = [
    [
      "符合预期",
      s.labeled ? s.correct : "—",
      s.labeled ? "/ " + s.labeled : "",
      "规则组 " + s.old + " / " + s.labeled,
    ],
    ["误触发", s.labeled ? s.fp : "—", "", "预期不触发的样例"],
    ["未按期触发", s.labeled ? s.fn : "—", "", "含触发过晚"],
    ["触发轮次变化", s.changed, "", "共 " + s.count + " 组"],
  ];
  const display = j.cases
    .map((c, i) => [c, i])
    .filter(
      ([c]) =>
        jobFilter === "all" ||
        (jobFilter === "diff" && mismatched(c)) ||
        (jobFilter === "changed" && c.first !== c.rule) ||
        (jobFilter === "unknown" && c.by === null),
    );
  const block = `<section class="card"><div class="stats">${stats.map(([label, n, total, sub]) => `<div class="stat"><small>${label}</small><div><strong>${n}</strong> ${total}</div><p>${sub}</p></div>`).join("")}</div>
      <div class="callout">${ic("info", 17)}<span>${pairNote}${j.unsaved ? "数据库未写入，请先导出结果。" : ""}${s.labeled ? "符合预期按截止轮次计算。" : "本批没有预期标签。"} 未标注 ${s.count - s.labeled} 组，排除在正确和错误计数之外。点击编号查看逐轮依据。</span></div></section>`;
  return (
    `<button class="jobback" data-do="vault-back">${ic("arrow", 16)}返回评测记录</button>` +
    titleBlock(
      esc(j.title),
      `${modeName[j.cfg.mode]} · 阈值 ${fmt(j.cfg.threshold)} · 保留系数 ${fmt(j.cfg.retention)} · ${esc(new Date(j.time).toLocaleString("zh-CN", { hour12: false }))}`,
      btn("vault-jobjson", "JSON", "export", "soft") +
        btn("vault-csv", "CSV", "export", "soft") +
        btn("vault-rerun", "重新评测", "reset", "primary"),
    ) +
    block +
    `<section class="card mt"><div class="toolbar">${tabs({ all: "全部 " + s.count, diff: "偏离预期 " + (s.labeled - s.correct), changed: "有变化 " + s.changed, unknown: "未标注 " + (s.count - s.labeled) }, jobFilter, "vault-filter")}</div>
          ${
            display.length
              ? `<div class="table-wrap"><table><thead><tr><th>样例</th><th>预期</th><th>原有规则</th><th>当前策略</th><th>峰值</th><th>评测结果</th><th></th></tr></thead><tbody>
            ${display.map(([c, i]) => `<tr><td><button data-do="vault-row:${i}" class="joblink">${esc(c.ref)}</button></td><td>${c.by === null ? "未标注" : wanted(c)}</td><td>${occurred(c.rule)}</td><td>${occurred(c.first)}</td><td>${fmt(c.peak)}</td><td>${c.by === null ? chip("仅观察", "muted") : chip(outcomes[outcome(c, c.first)], mismatched(c) ? "l2" : "ok")}</td><td class="end">${tool("vault-row:" + i, "查看逐轮依据", "right")}</td></tr>`).join("")}</tbody></table></div>`
              : '<p class="dim inset">当前条件下没有记录。</p>'
          }</section>`
  );
}
function caseDetails(i) {
  const c = latestJob.cases[i];
  const result = engine.analyze(c.turns, latestJob.cfg);
  modal(
    "逐轮依据 · " + esc(c.ref),
    `<div class="guide"><p>${modeName[latestJob.cfg.mode]}　·　首次触发 ${occurred(c.first)}　·　原有规则 ${occurred(c.rule)}</p>${result.rows.map((r) => `<article class="caserow"><b>第 ${r.turn} 轮　${tag(r.tier)}　${fmt(r.score, 4)}</b><p>${esc(r.text)}</p>${modelNote(r)}</article>`).join("")}</div><div class="actions formbtns">${btn("close", "完成", "check", "soft")}${btn("vault-copy:" + i, "复制到工作区", "review", "primary")}</div>`,
  );
}
function jobCSV() {
  const j = latestJob;
  const headers = [
    "编号",
    "预期轮次",
    "原规则触发",
    "当前触发",
    "峰值",
    "状态",
    "遮盖片段",
    "策略",
    "阈值",
    "保留系数",
  ];
  const rows = j.cases.map((c) => [
    c.ref,
    c.by ?? "未标注",
    c.rule ?? "",
    c.first ?? "",
    c.peak,
    c.by === null ? "仅观察" : outcomes[outcome(c, c.first)],
    c.masked,
    modeName[j.cfg.mode],
    j.cfg.threshold,
    j.cfg.retention,
  ]);
  save(
    "SafeTriage_batch.csv",
    "\ufeff" +
      [headers, ...rows]
        .map((row) =>
          row
            .map(
              (x) =>
                '"' +
                String(x)
                  .replace(/^[\s]*[=+\-@\t\r]/, (s) => "'" + s)
                  .replaceAll('"', '""') +
                '"',
            )
            .join(","),
        )
        .join("\r\n"),
    "text/csv;charset=utf-8",
  );
}
async function recordAction(action, arg) {
  const k = pg,
    key = Number(arg);
  try {
    if (action === "save") return saveDialog();
    if (action === "create" || action === "preset") return batchDialog();
    if (action === "template") return save("SafeTriage_template.json", JSON.stringify(templateData, null, 2));
    if (action === "rerun") return batchDialog("semantic", latestJob);
    if (action === "jobjson") return save("SafeTriage_batch.json", JSON.stringify(latestJob));
    if (action === "csv") return jobCSV();
    if (action === "row") return caseDetails(key);
    if (action === "copy") {
      const c = latestJob.cases[key];
      try {
        addCases([{ title: "评测复核 · " + c.ref, turns: c.turns }]);
        toast("已按当前策略创建副本，原批次保留。");
      } catch (err) {
        toast(err.message);
      }
      return;
    }
    if (action === "filter") {
      jobFilter = arg;
      return render();
    }
    if (action === "back") {
      if (latestJob.unsaved && !confirm("评测未写入数据库，离开将清空本次结果。继续？")) return;
      latestJob = null;
      return render();
    }
    if (!["history", "batch"].includes(k)) return;
    if (action === "next") cursors[k].push(key);
    if (action === "prev" && cursors[k].length > 1) cursors[k].pop();
    if (action === "refresh") cursors[k] = [0];
    if (action === "delete") {
      if (!confirm("永久删除这份本机记录？当前工作区保持不变。")) return;
      await archiveDB.remove(k, key);
    }
    if (action === "view" || action === "download") {
      const data = await archiveDB.get(k, key);
      if (pg !== k) return;
      if (action === "download") return save("SafeTriage_" + k + "_" + key + ".json", JSON.stringify(data));
      if (k === "history") return restore(data);
      latestJob = data;
      jobFilter = "all";
      return render(true);
    }
    if (pg === k) render();
  } catch {
    toast("记录不可用，请刷新列表或检查数据库权限。");
  }
}
