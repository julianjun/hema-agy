"use strict";
/* The write token is only in the link printed in the researcher's terminal (?t=…), never in the page:
   assistants on the server can fetch the page but cannot approve anything. */
const TOKEN = (() => {
  const q = new URLSearchParams(location.search);
  const t = q.get("t");
  if (t) { sessionStorage.setItem("lab-token", t); history.replaceState(null, "", location.pathname + location.hash); }
  return sessionStorage.getItem("lab-token") || "";
})();
const $ = (s, el) => (el || document).querySelector(s);
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const WHO = { running: "运行中", gemini: "执笔方", codex: "Codex", you: "你", done: "—" };
let OV = null;

async function api(path) {
  const r = await fetch(path, { cache: "no-store" });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
async function post(path, body) {
  if (!TOKEN) { toast("看板是只读模式"); throw new Error("readonly"); }
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Lab-Token": TOKEN }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) { toast(j.error || "没成功"); throw new Error(j.error); }
  return j;
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("on"), 2600); }
function copy(text) {
  const done = () => toast("已复制");
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, () => fallbackCopy(text));
  else fallbackCopy(text);
  function fallbackCopy(t) { const a = document.createElement("textarea"); a.value = t; document.body.appendChild(a); a.select(); document.execCommand("copy"); a.remove(); done(); }
}

/* ── tiny Markdown renderer (headings, lists, tables, code, quotes, bold, links) ── */
function inline(s) {
  s = esc(s);
  s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
  s = s.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
  s = s.replace(/【改动】([^。；\n]*)/g, '<span class="change">【改动】$1</span>');
  s = s.replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  s = s.replace(/(^|[\s(（])(https?:\/\/[^\s<)）]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
  return s;
}
function md(src) {
  if (!src) return "";
  const lines = String(src).replace(/\r/g, "").split("\n");
  let out = [], i = 0;
  while (i < lines.length) {
    let l = lines[i];
    if (/^\s*```/.test(l)) {
      const pad = l.match(/^\s*/)[0].length; const buf = []; i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) { const t = lines[i++]; buf.push(t.slice(Math.min(pad, t.match(/^\s*/)[0].length))); }
      i++;
      const id = "c" + Math.random().toString(36).slice(2);
      out.push('<pre><button class="mini copy" data-copy="' + id + '">复制</button><code id="' + id + '">' + esc(buf.join("\n")) + "</code></pre>");
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(l) && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
      const row = (x) => x.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const head = row(l); i += 2;
      let h = "<table><tr>" + head.map((c) => "<th>" + inline(c) + "</th>").join("") + "</tr>";
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) { h += "<tr>" + row(lines[i]).map((c) => "<td>" + inline(c) + "</td>").join("") + "</tr>"; i++; }
      out.push(h + "</table>"); continue;
    }
    let m;
    if ((m = l.match(/^(#{1,4})\s+(.*)$/))) { const n = Math.min(m[1].length + 1, 4); out.push("<h" + n + ">" + inline(m[2]) + "</h" + n + ">"); i++; continue; }
    if (/^\s*>/.test(l)) { const buf = []; while (i < lines.length && /^\s*>/.test(lines[i])) buf.push(lines[i++].replace(/^\s*>\s?/, "")); out.push("<blockquote>" + md(buf.join("\n")) + "</blockquote>"); continue; }
    if (/^\s*([-*]|\d+[.)])\s+/.test(l)) {
      const ordered = /^\s*\d/.test(l); const buf = [];
      while (i < lines.length && !/^\s*```/.test(lines[i]) && (/^\s*([-*]|\d+[.)])\s+/.test(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && buf.length))) {
        if (/^\s*([-*]|\d+[.)])\s+/.test(lines[i]) && !/^\s{2,}/.test(lines[i])) buf.push(lines[i].replace(/^\s*([-*]|\d+[.)])\s+/, ""));
        else buf[buf.length - 1] += "<br>" + inline(lines[i].trim().replace(/^([-*]|\d+[.)])\s+/, "· "));
        i++;
      }
      out.push((ordered ? "<ol>" : "<ul>") + buf.map((b) => "<li>" + (b.includes("<br>") ? inline(b.split("<br>")[0]) + "<br>" + b.split("<br>").slice(1).join("<br>") : inline(b)) + "</li>").join("") + (ordered ? "</ol>" : "</ul>"));
      continue;
    }
    if (!l.trim()) { i++; continue; }
    const buf = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|```|\s*>|\s*([-*]|\d+[.)])\s+|\s*\|)/.test(lines[i])) buf.push(lines[i++]);
    if (!buf.length) { buf.push(lines[i++]); }
    out.push("<p>" + buf.map(inline).join("<br>") + "</p>");
  }
  return '<div class="md">' + out.join("\n") + "</div>";
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-copy]");
  if (b) { const el = document.getElementById(b.dataset.copy); copy(el ? el.textContent : b.dataset.copy); return; }
  const s = e.target.closest("[data-say]");
  if (s) { copy(s.dataset.say); return; }
  const img = e.target.closest(".gallery img");
  if (img) { const lb = document.createElement("div"); lb.className = "lightbox"; lb.innerHTML = '<img src="' + img.src + '">'; lb.onclick = () => lb.remove(); document.body.appendChild(lb); }
});

function whoBadge(w) { return '<span class="who ' + esc(w) + '">' + esc(WHO[w] || w) + "</span>"; }
function sayBox(st) {
  if (!st.say) return "";
  const where = st.who === "gemini" ? "在 agy 里说" : st.who === "codex" ? "在 codex 里说" : "";
  const deep = st.deep ? ' · Neon High' : '';
  return '<div class="say"><span class="where">' + where + deep + '</span><span class="txt">' + esc(st.say) + '</span><button class="mini" data-say="' + esc(st.say) + '">复制</button></div>';
}
function writerChoice(actions) {
  if (!(actions || []).some(a => a.who === "gemini")) return "";
  return '<details class="writer"><summary>执笔方默认 Gemini · 可手动选 Claude</summary><p>在自己的终端打开一个新会话。只选这次要用的模型。</p>' +
         md("```bash\n./bin/lab open gemini\n```\n出方案和回应审稿用 High\n```bash\n./bin/lab open gemini --deep\n```\n这次改用 Claude Opus 5.5 Medium\n```bash\n./bin/lab open claude\n```") + "</details>";
}
const JUDGE = { pushback: ["挑刺，坚持原说法", ""], keep: ["对方说得对，但点仍成立", "ok"], wrong: ["我错了，已改", "bad"], agree: ["无异议", "ok"] };
function judgePill(kind, text) { const j = JUDGE[kind]; return j ? '<span class="pill ' + j[1] + '">执笔方：' + j[0] + "</span>" : (text ? '<span class="pill">' + esc(text) + "</span>" : ""); }

/* ── header ── */
function header(o) {
  const b = o.brief;
  $("#topic").textContent = b.title;
  $("#topic-sub").textContent = b.venue ? "目标：" + b.venue : "";
  $("#banner").innerHTML = o.readonly ? '<div class="ro-banner">只读模式：可以看，不能批准或修改。</div>'
    : !TOKEN ? '<div class="ro-banner">现在只能看。要批准、挑线索，请用 <code>lab dash</code> 在你终端里打印的完整链接打开（带 ?t=…）。</div>' : "";
  $("#countdown").innerHTML = b.days_left != null ? "<b>" + b.days_left + " 天</b>距截稿 " + esc(b.deadline) + (b.deadline_note ? "<br>" + esc(b.deadline_note) : "") : "";
}

/* ── home ── */
async function viewHome() {
  const o = OV = await api("/api/overview");
  header(o);
  let h = "";
  h += '<div class="grid"><div>';
  h += '<div class="card hl"><h2>现在可以分别处理</h2><div class="muted small">按你的节奏启动，各项进度独立。</div>';
  if (!o.turn.length) h += '<div class="empty">没有进行中的轮次。在下面用一句话开新一轮，或在 agy 里直接告诉 Gemini 你想弄清什么。</div>';
  h += writerChoice(o.turn);
  for (const t of o.turn) {
    h += '<div class="turn">' + whoBadge(t.who) + '<div class="what"><a class="rid" href="#/round/' + t.round + '">' + t.round + "</a>" + esc(t.label) + '<div class="muted small">' + esc(t.title) + "</div>" + sayBox(t) + "</div></div>";
  }
  h += "</div>";
  h += '<div class="card"><h2>等你决定</h2>';
  if (!o.waiting.length) h += '<div class="empty">现在没有要你决定的事。</div>';
  for (const w of o.waiting) h += '<div class="list-item"><a href="#/round/' + w.round + '"><b>' + w.round + "</b></a> " + esc(w.label) + ' <span class="muted small">' + esc(w.title) + "</span></div>";
  h += "</div>";
  if (o.usage && o.usage.length) {
    h += "<details><summary>最近的助手调用（仅 lab 发起的请求）</summary>";
    for (const u of o.usage) h += '<div class="list-item small">' + esc([u.at, u.round, u.model, u.job, u.status, u.sec + " 秒"].filter(Boolean).join(" · ")) + "</div>";
    h += "</details>";
  }
  if (o.gemini_problems.length) {
    h += '<div class="card warn"><h2>Gemini 最近没完成的调用</h2>';
    for (const c of o.gemini_problems) h += '<div class="list-item small">' + esc(c.at) + " · " + esc(c.job) + " · " + esc(c.error || c.status) + "</div>";
    h += '<div class="muted small">按规矩不会让 Codex 代写。等额度恢复后在 agy 里继续即可。</div></div>';
  }
  h += '<div class="card"><h2>开新一轮</h2><div class="muted small">用你自己的话说想弄清什么，模糊也没关系。原话会一字不改地交给 Gemini。</div>' +
       '<textarea id="newwords" placeholder="例如：我想看看现在的方法在小目标上是不是特别差，差在哪"></textarea>' +
       '<div style="margin-top:8px"><button class="primary" id="newbtn">开新一轮</button></div></div>';
  h += "</div><div>";
  h += '<div class="card"><h2>最近的发现</h2>';
  if (!o.recent.length) h += '<div class="empty">还没有。实验跑完后 Gemini 会在这里写它看到的意外，Codex 会核对数字。</div>';
  for (const r of o.recent) {
    const chk = r.check === "✓" ? '<span class="pill ok">数字已核对</span>' : r.check === "✗" ? '<span class="pill bad">数字有误</span>' : '<span class="pill">未核对</span>';
    const pk = r.picked === "star" ? '<span class="pill star">⭐ 你留下了</span>' : r.picked === "keep" ? '<span class="pill">📎 留档</span>' : r.picked === "drop" ? '<span class="pill">🗑</span>' : "";
    h += '<div class="list-item"><a href="#/round/' + r.round + '">' + r.round + " " + r.id + "</a> " + esc(r.title) + " " + chk + (r.reply ? judgePill(r.reply) : "") + pk + "</div>";
  }
  h += "</div>";
  h += '<div class="card"><h2>⭐ 线索库</h2>';
  const stars = o.lines.filter((l) => l.level === "star");
  if (!stars.length) h += '<div class="empty">还没有你标过 ⭐ 的线索。</div>';
  for (const l of stars.slice(0, 6)) h += '<div class="list-item"><b>' + esc(l.id) + "</b> " + esc(l.title) + (l.why ? '<div class="muted small">你的理由：' + esc(l.why) + "</div>" : "") + "</div>";
  h += '<div class="small"><a href="#/lines">全部线索 →</a></div></div>';
  h += '<div class="card"><h2>数据集</h2>';
  if (!o.datasets.length) h += '<div class="empty">还没有数据集笔记。在 codex 里说：「按 lab-data 技能把服务器上的数据集整理成笔记」</div>';
  for (const d of o.datasets) h += '<div class="list-item"><a href="#/data/' + d.slug + '">' + esc(d.name) + "</a> " + verdictPills(d.verdicts) + '<div class="muted small">' + esc(d.one) + "</div></div>";
  h += "</div></div></div>";
  $("#main").innerHTML = h;
  const btn = $("#newbtn");
  if (btn) btn.onclick = async () => {
    const words = $("#newwords").value.trim();
    if (!words) return toast("先写一句话");
    const r = await post("/api/new", { words });
    toast("已开 " + r.round);
    location.hash = "#/round/" + r.round;
  };
}
function verdictPills(v) {
  return Object.entries(v || {}).map(([t, x]) => '<span class="pill ' + (x.ok ? "ok" : "bad") + '">' + esc(t) + (x.ok ? " ✓" : " ✗") + "</span>").join("");
}

/* ── rounds list ── */
async function viewRounds() {
  const o = OV || (OV = await api("/api/overview"));
  header(o);
  let h = "<h1>每一轮</h1>";
  if (!o.rounds.length) h += '<div class="empty">还没有。</div>';
  for (const r of o.rounds) h += '<div class="card"><div class="turn">' + whoBadge(r.stage.who) + '<div class="what"><a class="rid" href="#/round/' + r.id + '">' + r.id + "</a><b>" + esc(r.title) + '</b><div class="muted small">' + esc(r.actions.map(a => a.label).join(" · ")) + " · " + esc(r.at) + "</div></div></div></div>";
  $("#main").innerHTML = h;
}

/* ── one round ── */
const FIELD_ORDER = [["想弄清", ""], ["数据", ""], ["怎么做", ""], ["参照", ""], ["谁和谁比", ""], ["正常应该看到", "expect"], ["看到什么算意外", "surprise"], ["要看的细节", ""], ["代价", ""], ["局限", ""]];
async function viewRound(rid) {
  const r = await api("/api/round/" + rid);
  if (!OV) { OV = await api("/api/overview"); }
  header(OV);
  let h = "";
  if (r.trashed) h += '<div class="ro-banner">这一轮在回收站里。</div>';
  const title = (r.plan && r.plan.title) || rid;
  h += "<h1>" + esc(title) + "</h1>";
  h += writerChoice(r.actions);
  for (const a of r.actions || []) h += '<div class="stage">' + whoBadge(a.who) + '<div style="flex:1"><b>' + esc(a.label) + "</b>" + sayBox(a) + "</div></div>";
  h += "<h2>你的原话</h2><div class=\"quote\">" + esc((r.ask || "").replace(/^#.*\n/m, "").trim()) + "</div>";

  if (r.directions) {
    h += '<h2>Gemini 给的方向</h2><div class="card">' + md(r.directions);
    const ids = Array.from(new Set((r.directions.match(/\bD\d+\b/g) || [])));
    if (r.choice) h += '<p><span class="pill ok">你选了 ' + esc(r.choice.pick) + "</span> " + esc(r.choice.note || "") + "</p>";
    else if (!r.trashed) h += '<div class="decide">' + ids.map((d) => '<button data-pick="' + d + '">选 ' + d + "</button>").join("") + '<input type="text" id="picknote" placeholder="补充一句（可不填）"></div>';
    h += "</div>";
  }
  if (r.search) {
    const rc = r.recall;
    const rtxt = rc ? " · 召回 " + rc.found.length + "/" + rc.total + (rc.missed.length ? "（没搜到：" + rc.missed.join("；") + "）" : "") : "";
    h += "<details><summary>Codex 的检索结果（参考）" + esc(rtxt) + "</summary>" + md(r.search) + "</details>";
  }

  if (r.plan) {
    const p = r.plan, lint = r.lint || { cards: {}, warnings: [] };
    h += "<h2>方案 <span class=\"muted small\">第 " + p.version + " 版 · " + esc(p.meta.author || "") + " " + esc(p.meta.model || "") + "</span></h2>";
    if (p.goal) h += '<div class="card">' + md(p.goal) + "</div>";
    for (const w of lint.warnings || []) h += '<div class="problems">' + esc(w) + "</div>";
    if (p.disputes && p.disputes.trim()) h += '<div class="card warn"><h3>两边还没谈拢，等你拍板</h3>' + md(p.disputes) + '<div class="muted small">拿不准就复制上面的问题去问别的 AI，再把你的决定告诉 Gemini 或直接在下面批准/不做。</div></div>';
    const ap = (r.approval && r.approval.items) || {};
    const reviewing = (r.actions || []).find(a => ["respond", "review"].includes(a.code));
    const code = reviewing && reviewing.code;
    if (code === "review" || code === "respond") h += '<div class="muted small" style="margin:0 0 10px">方案还在两边来回（' + esc(reviewing.label) + '）。改过的卡片需重新批准，其他已批项可继续。</div>';
    for (const c of p.cards) {
      const probs = (lint.cards || {})[c.id] || [];
      const dec0 = ap[c.id];
      const changed = dec0 && dec0.changed;
      const dec = changed ? null : dec0;
      const trashed = r.trash && r.trash[c.id];
      h += '<div class="exp" id="card-' + c.id + '"><div class="exp-head"><span class="id">' + c.id + '</span><span class="t">' + esc(c.title) + "</span>" +
        (dec ? '<span class="pill ' + (dec.state === "approved" ? "ok" : dec.state === "confused" ? "bad" : "") + '">' + ({ approved: "已批准", hold: "暂缓", confused: "没看懂", dropped: "不做" }[dec.state] || dec.state) + "</span>" : "") +
        (changed ? '<span class="pill bad" title="你上次的决定：' + esc(dec0.state) + '">你决定之后卡片改过，请重新看</span>' : "") +
        (trashed ? '<span class="pill bad">🗑 已丢弃</span>' : "") + "</div><div class=\"exp-body\">";
      for (const a of r.actions || []) if (a.ids.includes(c.id)) h += '<span class="pill">' + esc(a.label.replace(a.ids.join("、"), "").trim()) + "</span>";
      if ((r.reminders || {})[c.id]) h += '<div class="problems">' + esc(r.reminders[c.id]) + "</div>";
      for (const [k, cls] of FIELD_ORDER) if (c.fields[k]) h += '<div class="f ' + cls + '"><div class="k">' + k + "</div><div>" + md(c.fields[k]) + "</div></div>";
      if (probs.length) h += '<div class="problems">还不能批准：' + esc(probs.join("；")) + "</div>";
      h += "</div>";
      if (!r.trashed && !trashed) {
        const cur = dec ? dec.state : "";
        const opt = (v, t) => '<label><input type="radio" name="d-' + c.id + '" value="' + v + '"' + (cur === v ? " checked" : "") + (v === "approved" && probs.length ? " disabled" : "") + "> " + t + "</label>";
        h += '<div class="decide">' + opt("approved", "批准") + opt("hold", "暂缓") + opt("confused", "没看懂") + opt("dropped", "不做") +
          '<input type="text" id="note-' + c.id + '" placeholder="想说的（没看懂时写哪里不懂）" value="' + esc(dec ? dec.note : "") + '">' +
          (r.results && r.results[c.id] ? '<button class="mini danger" data-trash-exp="' + c.id + '">实验做错了，丢进回收站</button>' : "") + "</div>";
      }
      h += "</div>";
    }
    if (!r.trashed && p.cards.length) h += '<div style="margin:6px 0 18px"><button class="primary" id="savedec">保存我的决定</button> <span class="muted small">可以只批一部分。由你启动 Codex 后执行。</span></div>';
    for (const change of (r.approval.history || []).filter(x => x.state === "revised")) {
      h += "<details><summary>" + esc(change.exp + " 重新批准时的变化 · " + change.at) + "</summary><h4>先前批准</h4>" + md(change.before || "旧记录缺少原文") + "<h4>重新批准</h4>" + md(change.after) + "</details>";
    }
    if (p.total) h += '<div class="card"><h3>本轮合计</h3>' + md(p.total) + (lint.hours ? '<div class="muted small">按卡片估计约 ' + lint.hours + " 小时</div>" : "") + "</div>";
    if (p.read) h += "<details><summary>执笔方亲自读过的原文</summary>" + md(p.read) + "</details>";
    if (p.lines) h += '<div class="card"><h3>和线索库的关系</h3>' + md(p.lines) + "</div>";
    if (p.response) h += "<details" + (p.version >= 2 ? " open" : "") + "><summary>执笔方对审稿的逐条判断（第二版就是终版）</summary>" + md(p.response) + "</details>";
  }
  if (r.review) {
    const rv = r.review;
    h += "<details" + (r.plan && r.plan.version < 2 ? " open" : "") + "><summary>Codex 的审稿（" + rv.objections.filter((o) => o.blocking).length + " 条会拦住，" + rv.objections.filter((o) => !o.blocking).length + " 条建议）</summary><div class=\"card\">";
    if (rv.strengths) h += "<h3>值得做的地方</h3>" + md(rv.strengths);
    if (rv.verify) h += "<h3>逐卡核实（Codex 查了 Gemini 说的哪些事实）</h3>" + md(rv.verify);
    for (const o of rv.objections) h += '<div class="objection' + (o.blocking ? " block" : "") + '"><span class="tag' + (o.blocking ? " block" : "") + '">' + esc(o.type) + "</span><b>" + esc(o.id + " " + o.title) + "</b>" + md(o.text) + "</div>";
    if (rv.limits) h += "<h3>记为局限，不拦</h3>" + md(rv.limits);
    if (rv.facts) h += "<h3>顺手核实的事实</h3>" + md(rv.facts);
    h += "</div></details>";
  }
  if (r.explain) h += '<h2>讲解</h2><div class="card">' + md(r.explain) + "</div>";

  const resIds = Object.keys(r.results || {});
  if (resIds.length) {
    h += "<h2>结果（Codex 只记事实）</h2>";
    for (const e of resIds) {
      const x = r.results[e];
      h += '<div class="exp"><div class="exp-head"><span class="id">' + e + '</span><span class="t">' + esc(x.title) + '</span><span class="pill ' + (x.state.startsWith("完成") ? "ok" : x.state.startsWith("停下") ? "bad" : "") + '">' + esc(x.state || "未写状态") + '</span></div><div class="exp-body">' + md(x.text);
      const past = (r.answers || {})[e] || [];
      for (const a of past) h += '<div class="answer"><b>当时的问题</b> ' + esc(a.question) + '<br><b>你的回答</b>（' + esc(a.at) + "）：" + esc(a.answer) + "</div>";
      for (const run of r.runs || []) if (run.exp === e && run.decision) h += '<div class="answer"><b>按回答实际执行</b> ' + esc(run.note) + ' · ' + esc(run.started) + '</div>';
      if (x.state.startsWith("停下") && !r.trashed && (r.actions || []).some(a => a.code === "answer" && a.ids.includes(e))) {
        h += '<div class="ask-box"><div class="small"><b>Codex 停下这一项问你。</b>拿不准就复制上面「可以发给 Gemini 的话」去 agy 问问，再在这里回答（其他已批准的实验可继续）。</div>' +
          '<textarea id="ans-' + e + '" placeholder="你的回答，例如：用 B 数据集的官方划分，局限里写一句就行"></textarea><button class="primary" data-answer="' + e + '">回答 Codex</button></div>';
      }
      h += "</div></div>";
    }
  }
  if (r.runs && r.runs.length) {
    h += "<details><summary>运行记录（" + r.runs.length + " 次，输出在服务器 runs/ 下）</summary><div class=\"card md\"><table><tr><th>实验</th><th>时间</th><th>状态</th><th>分钟</th><th>数据</th><th>目录</th></tr>";
    for (const x of r.runs) h += "<tr><td>" + esc(x.exp) + "</td><td>" + esc(x.started) + "</td><td>" + esc(x.status) + (x.data_warning ? ' <span class="pill bad" title="' + esc(x.data_warning) + '">数据不一致</span>' : "") + "</td><td>" + esc(x.minutes == null ? "-" : x.minutes) + "</td><td>" + esc((x.data || []).join(", ")) + "</td><td><code>" + esc(x.dir) + "</code></td></tr>";
    h += "</table></div></details>";
  }
  if (r.observations) {
    const author = m => m && m.author === "claude" ? "Claude" : m && m.author === "gemini" ? "Gemini" : "执笔方";
    h += '<h2>观察与核对 <span class="muted small">① 执笔方原始观察 → ② Codex 核对（只标注，不删）→ ③ 执笔方怎么看 Codex 的核对</span></h2>';
    const rp = r.reply || { items: {} };
    h += '<div class="muted small">原观察由 ' + author(r.obs_meta) + ' 撰写' + (r.reply ? " · 回应由 " + author(rp.meta) + " 撰写" : "") + "</div>";
    const note = rp.note || r.obs_note || "";
    if (note) h += '<div class="card hl"><h3>执笔方给你的话' + (rp.note ? "（看过核对之后）" : "") + "</h3>" + md(note) + "</div>";
    for (const n of (r.obs_notes || []).filter(n => n.includes("全部"))) h += '<div class="problems">' + esc(n) + "</div>";
    if (!r.observations.length) h += '<div class="card">' + md(r.nothing || "这一轮没发现特别的。") + "</div>";
    for (const o of r.observations) {
      const chk = (r.check || {})[o.id];
      const rep = rp.items[o.id];
      const pk = (r.picked || {})[o.id];
      const state = (r.states || {})[o.id];
      const chkPill = state && state.code === "check" ? '<span class="pill">待补核对</span>' : !chk ? '<span class="pill">未核对</span>' : chk.mark === "✓" ? '<span class="pill ok">数字 ✓</span>' : chk.mark === "✗" ? '<span class="pill bad">数字 ✗</span>' : '<span class="pill">数字 ?</span>';
      h += '<div class="exp"><div class="exp-head"><span class="id">' + o.id + '</span><span class="t">' + esc(o.title) + "</span>" + chkPill + (rep ? judgePill(rep.kind, rep.judgment) : "") +
        '<span class="pill">把握：' + esc(o.sure || "?") + (rep && rep.sure && rep.sure !== o.sure ? " → " + esc(rep.sure) : "") + "</span>" +
        (pk ? '<span class="pill ' + (pk.level === "star" ? "star" : "") + '">' + { star: "⭐ 值得关注", keep: "📎 留档", drop: "🗑 不要" }[pk.level] + "</span>" : "") + "</div>";
      if (state && state.gaps.length) h += '<div class="muted small">' + esc(state.gaps.join(" · ")) + "</div>";
      if (rep && rep.now) h += '<div class="final"><b>核对之后的说法：</b>' + esc(rep.now) + "</div>";
      h += '<div class="obs"><div class="g"><h4>① 执笔方原始观察</h4>' + md(o.text) + '</div><div class="c"><h4>② Codex 核对</h4>' + (chk ? (chk.one ? '<div class="small"><b>' + esc(chk.one) + "</b></div>" : "") + md(chk.text) : '<div class="muted">还没核对</div>') + "</div></div>";
      if (rep) h += '<div class="reply"><h4>③ 执笔方怎么看这份核对</h4>' + md(rep.text) + "</div>";
      if (!r.trashed && !o.title.includes("回收站")) {
        h += '<div class="curate"><button data-keep="star" data-obs="' + o.id + '">⭐ 值得关注</button><button data-keep="keep" data-obs="' + o.id + '">📎 留档</button><button data-keep="drop" data-obs="' + o.id + '">🗑 不要</button><input type="text" id="why-' + o.id + '" placeholder="为什么留（可不填，写了以后的 AI 能懂你的眼光）" value="' + esc(pk ? pk.why : "") + '">' +
          (pk && pk.level !== "drop" ? '<button data-dig="' + esc(pk.id) + '">沿这条深挖 → 开新一轮</button>' : "") + "</div>";
      }
      h += "</div>";
    }
  }
  if (!r.trashed) h += '<div style="margin-top:28px"><button class="danger" id="trashround">整轮放进回收站</button> <span class="muted small">这一轮做错了就丢掉：它的结果和线索不再给助手看，原始输出不删。</span></div>';
  else h += '<div style="margin-top:28px"><button id="restoreround">从回收站恢复</button></div>';
  $("#main").innerHTML = h;
  bindRound(r);
}
function bindRound(r) {
  const rid = r.id;
  document.querySelectorAll("[data-pick]").forEach((b) => b.onclick = async () => { await post("/api/pick", { round: rid, choice: b.dataset.pick, note: ($("#picknote") || {}).value || "" }); toast("已记下"); refresh(); });
  const sd = $("#savedec");
  if (sd) sd.onclick = async () => {
    const decisions = {};
    for (const c of r.plan.cards) {
      const v = document.querySelector('input[name="d-' + c.id + '"]:checked');
      const last = r.approval.items[c.id];
      const note = ($("#note-" + c.id) || {}).value || "";
      if (v && (!last || last.changed || last.state !== v.value || last.note !== note)) decisions[c.id] = [v.value, note];
    }
    if (!Object.keys(decisions).length) return toast("还没有新决定");
    await post("/api/approve", { round: rid, decisions, displayed: r.displayed });
    toast("已保存");
    refresh();
  };
  document.querySelectorAll("[data-keep]").forEach((b) => b.onclick = async () => {
    await post("/api/keep", { round: rid, obs: b.dataset.obs, level: b.dataset.keep, why: ($("#why-" + b.dataset.obs) || {}).value || "" });
    toast("已记下"); refresh();
  });
  document.querySelectorAll("[data-trash-exp]").forEach((b) => b.onclick = async () => {
    const why = prompt("为什么丢掉 " + b.dataset.trashExp + "？（会写进记录，助手以后不再参考它）");
    if (why === null) return;
    await post("/api/trash", { round: rid, exp: b.dataset.trashExp, why }); toast("已放进回收站"); refresh();
  });
  document.querySelectorAll("[data-answer]").forEach((b) => b.onclick = async () => {
    const answer = ($("#ans-" + b.dataset.answer) || {}).value || "";
    if (!answer.trim()) return toast("先写你的回答");
    await post("/api/answer", { round: rid, exp: b.dataset.answer, answer }); toast("已记下，Codex 会接着跑"); refresh();
  });
  bindDig();
  const tr = $("#trashround");
  if (tr) tr.onclick = async () => { const why = prompt("为什么把整轮 " + rid + " 放进回收站？"); if (why === null) return; await post("/api/trash", { round: rid, why }); toast("已放进回收站"); location.hash = "#/"; };
  const rs = $("#restoreround");
  if (rs) rs.onclick = async () => { await post("/api/restore", { round: rid }); toast("已恢复"); refresh(); };
}

function bindDig() {
  document.querySelectorAll("[data-dig]").forEach((b) => b.onclick = async () => {
    const words = prompt("沿 " + b.dataset.dig + " 深挖：用一句话说你想弄清什么（会原话交给 Gemini，它会先读这条线索的来龙去脉）");
    if (!words || !words.trim()) return;
    const r = await post("/api/new", { words, from: b.dataset.dig });
    toast("已开 " + r.round); location.hash = "#/round/" + r.round;
  });
}

/* ── lines ── */
async function viewLines() {
  const o = OV || (OV = await api("/api/overview"));
  header(o);
  const all = (await api("/api/lines")).lines.filter((l) => !l.trashed);
  let h = '<h1>线索库</h1><div class="muted small" style="margin-bottom:12px">你挑过的发现。助手设计新实验时会先独立构思，只在最后对照这里：有没有冲突、有没有几条连起来能 1+1&gt;2。想沿某条深挖，直接告诉 Gemini。</div>';
  for (const [lv, title] of [["star", "⭐ 值得关注"], ["keep", "📎 留档"]]) {
    const xs = all.filter((l) => l.level === lv);
    h += '<div class="card"><h2>' + title + "</h2>";
    if (!xs.length) h += '<div class="empty">暂无</div>';
    for (const l of xs) h += '<div class="list-item"><b>' + esc(l.id) + "</b> " + esc(l.title) + ' <a class="small" href="#/round/' + l.round + '">' + l.round + " " + l.obs + "</a>" + (l.check === "✓" ? '<span class="pill ok">数字已核对</span>' : l.check === "✗" ? '<span class="pill bad">数字有误</span>' : "") + ' <button class="mini" data-dig="' + esc(l.id) + '">沿这条深挖</button>' + (l.why ? '<div class="muted small">你的理由：' + esc(l.why) + "</div>" : "") + (l.note ? '<div class="small" style="color:var(--bad)">' + esc(l.note) + "</div>" : "") + '<div class="muted small">来龙去脉：research/leads/' + esc(l.id) + ".md</div></div>";
    h += "</div>";
  }
  $("#main").innerHTML = h;
  bindDig();
}

/* ── datasets ── */
async function viewData(slug) {
  const o = OV || (OV = await api("/api/overview"));
  header(o);
  if (!slug) {
    let h = '<h1>数据集</h1><div class="muted small" style="margin-bottom:12px">笔记由助手维护；「适合做什么」以你的判断为准，以后的方案和你的判断冲突时会提醒。</div>';
    if (!o.datasets.length) h += '<div class="card empty">还没有。在 codex 里说：「按 lab-data 技能把服务器上的数据集整理成笔记」</div>';
    for (const d of o.datasets) h += '<div class="card"><a href="#/data/' + d.slug + '"><b>' + esc(d.name) + "</b></a> " + verdictPills(d.verdicts) + '<div class="muted small">' + esc(d.one) + (d.samples.length ? " · " + d.samples.length + " 张样图" : "") + "</div></div>";
    $("#main").innerHTML = h;
    return;
  }
  const d = await api("/api/dataset/" + encodeURIComponent(slug));
  let h = '<div class="small"><a href="#/data">← 全部数据集</a></div><h1>' + esc(d.name) + "</h1>";
  h += '<div class="card"><h2>你的判断：适合做什么</h2>';
  const tasks = Object.entries(d.verdicts || {});
  if (!tasks.length) h += '<div class="empty">还没记下你的判断。</div>';
  for (const [t, x] of tasks) h += '<div class="list-item">' + esc(t) + "：" + (x.ok ? '<span class="pill ok">适合</span>' : '<span class="pill bad">不适合</span>') + " " + esc(x.why || "") + ' <span class="muted small">' + esc(x.at) + "</span></div>";
  h += '<div class="verdict-row"><input type="text" id="vtask" placeholder="任务，如：分割"><label><input type="radio" name="vok" value="1" checked> 适合</label><label><input type="radio" name="vok" value="0"> 不适合</label><input type="text" id="vwhy" placeholder="理由（例如：掩膜只标了一部分细胞）"><button class="primary" id="vsave">记下</button></div></div>';
  if (d.samples.length) {
    h += '<div class="card"><h2>样图（带标注，只在服务器本机）</h2><div class="gallery">' + d.samples.map((s) => '<img loading="lazy" src="/api/sample/' + encodeURIComponent(d.slug) + "/" + encodeURIComponent(s) + '" title="' + esc(s) + '">').join("") + "</div></div>";
  } else h += '<div class="card muted small">还没有样图。让 Codex 按 lab-data 技能生成带标注的样图（放在 runs/_samples/' + esc(d.slug) + "/，不上传）。</div>";
  h += '<div class="card">' + md(d.body) + "</div>";
  $("#main").innerHTML = h;
  $("#vsave").onclick = async () => {
    const task = $("#vtask").value.trim();
    if (!task) return toast("写上任务名");
    await post("/api/verdict", { slug: d.slug, task, ok: document.querySelector('input[name="vok"]:checked').value === "1", why: $("#vwhy").value });
    toast("已记下"); OV = null; viewData(slug);
  };
}

/* ── trash ── */
async function viewTrash() {
  const o = OV = await api("/api/overview");
  header(o);
  let h = '<h1>回收站</h1><div class="muted small" style="margin-bottom:12px">丢进来的轮次或实验：结果、观察和由它们来的线索都不再给助手看。服务器上的原始输出（runs/）没动。</div><div class="card">';
  if (!o.trash.length) h += '<div class="empty">空的。</div>';
  for (const t of o.trash) h += '<div class="list-item"><b>' + esc(t.id) + "</b> " + esc(t.why || "没写原因") + ' <span class="muted small">' + esc(t.at) + "</span>" + (t.kind === "round" ? ' <button class="mini" data-restore="' + t.id + '">恢复</button> <a class="small" href="#/round/' + t.id + '">看看</a>' : "") + "</div>";
  h += "</div>";
  $("#main").innerHTML = h;
  document.querySelectorAll("[data-restore]").forEach((b) => b.onclick = async () => { await post("/api/restore", { round: b.dataset.restore }); toast("已恢复"); viewTrash(); });
}

/* ── router ── */
async function refresh() {
  OV = null;
  const hash = location.hash || "#/";
  const parts = hash.slice(2).split("/");
  document.querySelectorAll(".side a").forEach((a) => a.classList.toggle("on", a.dataset.nav === ({ "": "home", round: "rounds" }[parts[0]] || parts[0])));
  try {
    if (parts[0] === "round" && parts[1]) await viewRound(parts[1]);
    else if (parts[0] === "rounds") await viewRounds();
    else if (parts[0] === "lines") await viewLines();
    else if (parts[0] === "data") await viewData(parts[1]);
    else if (parts[0] === "trash") await viewTrash();
    else await viewHome();
  } catch (e) {
    $("#main").innerHTML = '<div class="card warn">出错了：' + esc(e.message) + "</div>";
  }
}
window.addEventListener("hashchange", refresh);
refresh();
