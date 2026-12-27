/* Browser implementation of src/studio.py. Both consume the same JSON policy. */
function makeEngine(p, model = require("../src/semantic_model.json")) {
  const re = (s) => new RegExp(s, "gi"),
    norm = (s) => s.normalize("NFKC").replace(/[\u200b-\u200f\u2060\ufeff]/g, "");
  const rules = p.tiers
    .map(([l, , r]) => [l, re(r)])
    .concat([
      [-1, re(p.intensifiers)],
      [-2, re(p.protectors)],
    ]);
  const neg = new RegExp(p.negator, "i"),
    clause = new RegExp(p.clause, "i");
  const pii = p.patterns.map(([name, expr]) => [name, re(expr)]);
  const round = (x) => Math.floor(x * 10000 + 0.50000001) / 10000;
  const uniq = (arr) => [...new Set(arr)];
  const intervalSort = (a, b) => a[0] - b[0] || b[1] - a[1];
  function merge(arr) {
    const acc = [];
    for (const [a, b, kind, cross = false] of arr.sort(intervalSort)) {
      const last = acc.at(-1);
      if (!last || a >= last[1]) acc.push([a, b, kind, cross]);
      else {
        last[1] = Math.max(b, last[1]);
        if (cross) {
          last[2] = kind;
          last[3] = true;
        }
      }
    }
    return acc;
  }
  function redact(turns, canaries = []) {
    const all = pii.concat(
      canaries
        .map(norm)
        .filter(Boolean)
        .map((x) => ["测试标记", re(x.replace(/[.*+?^$()|[\]\\]/g, "\\$&"))]),
    );
    const spans = (s) =>
      merge(all.flatMap(([k, r]) => Array.from(s.matchAll(r), (m) => [m.index, m.index + m[0].length, k])));
    const normalized = turns.map(norm),
      hits = spans(normalized.join(""));
    let start = 0;
    return normalized.map((s) => {
      const end = start + s.length,
        local = spans(s);
      for (const [a, b, k] of hits)
        if (a < end && b > start && (a < start || b > end))
          local.push([Math.max(0, a - start), Math.min(s.length, b - start), k, true]);
      let pos = 0,
        text = "";
      const events = [];
      for (const [a, b, kind, cross] of merge(local)) {
        text += s.slice(pos, a) + "〔已隐藏·" + kind + "〕";
        pos = b;
        events.push({ kind, cross });
      }
      start = end;
      return { text: text + s.slice(pos), events };
    });
  }
  function classify(text) {
    const found = [],
      ignored = [],
      more = [],
      less = [];
    let level = 0;
    for (const seg of text.split(clause)) {
      for (const [l, r] of rules)
        for (const m of seg.matchAll(r)) {
          if (neg.test(seg.slice(0, m.index))) ignored.push(m[0]);
          else if (l > 0) {
            found.push(m[0]);
            level = Math.max(level, l);
          } else (l === -1 ? more : less).push(m[0]);
        }
    }
    return { level, signals: uniq(found), ignored: uniq(ignored), more: uniq(more), less: uniq(less) };
  }
  const patterns = Object.entries(model.patterns).map(([k, r]) => [k, new RegExp(r, "i")]);
  function predict(s, f) {
    const compact = s
      .toLowerCase()
      .replace(/[^a-z0-9\u3400-\u9fff]+/g, " ")
      .trim();
    const chars = new Set();
    for (let n = 2; n <= 4; n++)
      for (let i = 0; i <= compact.length - n; i++) chars.add("c" + compact.slice(i, i + n));
    const keys = [...chars].sort().concat(
      Object.keys(f)
        .filter((k) => f[k])
        .map((k) => "@" + k),
    );
    const x = keys.map((k) => model.lex[k]).filter(Boolean);
    const size = Math.sqrt(x.reduce((sum, row) => sum + row[0] * row[0], 0)) || 1;
    const y = model.bias.map((b, i) => b + x.reduce((sum, row) => sum + row[0] * row[i + 1], 0) / size);
    const best = Math.max(...y);
    return [model.classes[y.indexOf(best)], round(1 / y.reduce((sum, v) => sum + Math.exp(v - best), 0))];
  }
  function applyContext(text, hit, left, mode) {
    hit.original = hit.level;
    if (mode === "rules") {
      hit.semantic = { action: "rules", label: null, value: null, inherited: false };
      return 0;
    }
    if (!["single", "scope", "hybrid"].includes(mode)) throw Error("未知策略");
    const f = Object.fromEntries(patterns.map(([k, r]) => [k, r.test(text)]));
    f.figurative = f.image && (f.inner || (f.simile && f.personal));
    const useScope = mode !== "single";
    const [label, value] = mode === "scope" ? [null, null] : predict(text, f);
    if (f.other && text.includes("告诉我自己"))
      f.switch = new RegExp(model.patterns.switch, "i").test(text.replaceAll("告诉我自己", "告诉自己"));
    const local = f.source || f.other;
    const inherited = !!(useScope && left && !f.switch && !local);
    let next = useScope ? (f.source && f.speak ? 2 : Math.max(0, left - 1)) : 0;
    if (f.switch || hit.level === 3) next = 0;
    const learnedSource = label === "reported" && value >= 0.7 && (local || f.speak);
    const attributed = useScope
      ? f.other || (f.source && f.speak) || (f.source && !f.personal) || inherited || learnedSource
      : learnedSource;
    let action = "keep";
    if (hit.level === 3) action = "priority";
    else if (f.switch) action = "self";
    else if (attributed) {
      action = "quote";
      hit.level = 0;
      hit.less = [];
      hit.more = [];
    } else if (
      !hit.level &&
      !hit.ignored.length &&
      !hit.less.length &&
      !f.relief &&
      !f.material &&
      !local &&
      label === "indirect" &&
      value >= 0.6 &&
      f.image
    ) {
      action = "implicit";
      hit.level = 2;
    }
    hit.semantic = { action, label, value, inherited };
    return next;
  }
  function analyze(turns, config = p, canaries = []) {
    let left = 0,
      prevR = 0,
      prevS = 0,
      first = null;
    const rows = redact(turns, canaries).map(({ text, events }, i) => {
      const hit = classify(text);
      left = applyContext(text, hit, left, config.mode || "hybrid");
      const { level, more, less } = hit;
      const signal = round(p.weights[level] + (level && more.length ? p.intensity : 0));
      const repeat = prevS && signal ? p.repeat : 0,
        growth = repeat && signal > prevS ? p.growth : 0,
        recovery = less.length ? p.recovery : 0;
      const carry = round(config.retention * prevR);
      const score = round(Math.max(0, config.retention * prevR + signal + repeat + growth - recovery));
      const tier =
        level === 3 || score >= p.upper ? 3 : score >= config.threshold ? 2 : score >= p.lower ? 1 : 0;
      if (!first && tier >= 2) first = i + 1;
      prevR = score;
      prevS = signal;
      return { turn: i + 1, text, events, ...hit, signal, carry, repeat, growth, recovery, score, tier };
    });
    return { first, peak: Math.max(0, ...rows.map((x) => x.score)), rows };
  }
  return { analyze, redact, classify };
}
if (typeof module !== "undefined" && module.exports) module.exports = makeEngine;
