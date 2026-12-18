"use strict";

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const enc = encodeURIComponent;
const join = list => list.join("");
const ICONS = {
  brand: "M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20 M7 13a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M16 7h.5",
  home: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  rounds: "m2 7 10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
  star: "m12 2 3 6.4 7 .9-5 5 1.2 7-6.2-3.4-6.2 3.4 1.2-7-5-5 7-.9z",
  data: "M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6 M4 12a8 3 0 0 0 16 0",
  gpu: "M2 5h20v13H2z M6 18v2h10v-2 M6 11.5a3 3 0 1 0 6 0 3 3 0 1 0-6 0 M16 10h2m-2 3h2",
  cpu: "M5 5h14v14H5z M9 9h6v6H9z M9 2v3m6-3v3M9 19v3m6-3v3 M2 9h3m-3 6h3m14-6h3m-3 6h3",
  trash: "M3 6h18M6 6l1 15h10l1-15 M9 6V3h6v3 M10 10v7m4-7v7",
  plus: "M12 5v14M5 12h14", close: "M6 6l12 12M18 6 6 18", check: "M4 12l5 5L20 6",
  lock: "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3",
  unlock: "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0 M12 14v3",
  chart: "M3 3v18h18 M7 16v-4m5 4V5m5 11V9",
  refresh: "M21 4v6h-6M3 20v-6h6 M20 9A8.5 8.5 0 0 0 4 8m0 7a8.5 8.5 0 0 0 16 1",
  copy: "M8 8h13v13H8z M15 5V3H3v12h2",
  search: "M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0 M15 15l6 6",
  sun: "M7 12a5 5 0 1 0 10 0 5 5 0 1 0-10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  moon: "M21 14A9 9 0 0 1 10 3 9 9 0 1 0 21 14Z",
  left: "m15 5-7 7 7 7", right: "m9 5 7 7-7 7", arrow: "M4 12h16m-6-6 6 6-6 6",
  external: "M14 3h7v7m0-7L10 14m0-10H4v16h16v-6",
  log: "M2 4h20v16H2z M6 9l3 3-3 3m6 0h5",
  clip: "M21 11 11 21A6 6 0 0 1 3 13L13 3a4 4 0 0 1 6 6L9 19a2 2 0 0 1-3-3l10-10",
  obs: "M2 12Q12 -4 22 12Q12 28 2 12 M9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0"
};
const icon = name => `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ICONS[name]}"/></svg>`;
const pill = (text, style = "", glyph = "") => `<span class="pill ${style}">${glyph ? icon(glyph) : ""}${esc(text)}</span>`;
const empty = text => `<div class="empty">${esc(text)}</div>`;
const section = (title, body, cls = "") => `<section class="card ${cls}"><h2>${title}</h2>${body}</section>`;
const fold = (title, content) => content ? `<details><summary>${title}</summary>${content}</details>` : "";
const bar = (v, cls = "") => `<div class="bar ${cls}"><i style="width:${Math.min(100, Math.max(0, Number(v) || 0))}%"></i></div>`;
const size = v => v >= 1048576 ? (v / 1048576).toFixed(1) + " MiB" : Math.ceil(v / 1024) + " KiB";
const modal = $("#modal"), main = $("#main");
const key = "lab-token:" + location.origin;
const storage = {
  get(name) { try { return localStorage.getItem(name); } catch { return null; } },
  set(name, value) { try { if (value) localStorage.setItem(name, value); else localStorage.removeItem(name); } catch {} }
};
let token = new URLSearchParams(location.search).get("t") || storage.get(key) || "";
if (location.search) history.replaceState(null, "", location.pathname + location.hash);
let AUTH_OK = false, overview, system, round, route, tab, dataset;
let revision = 0, authVersion = 0, timer, logTimer, auto = true;
const drafts = new Map();
const theme = value => {
  document.documentElement.dataset.theme = value;
  $("#theme").innerHTML = icon(value === "dark" ? "sun" : "moon");
};
theme(storage.get("lab-theme") === "dark" ? "dark" : "light");
$("#theme").onclick = () => {
  theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  storage.set("lab-theme", document.documentElement.dataset.theme);
};
$("#mark").innerHTML = icon("brand");
$("#refresh").innerHTML = icon("refresh");
$("#new").insertAdjacentHTML("afterbegin", icon("plus"));

function toast(message) {
  const el = $("#toast");
  (modal.open ? modal : document.body).append(el);
  el.textContent = message;
  el.classList.add("on");
  clearTimeout(el.timeout);
  el.timeout = setTimeout(() => el.classList.remove("on"), 3300);
}
async function api(path, body, credential = token) {
  const options = body === undefined ? {} : {method:"POST", headers:{"Content-Type":"application/json", "X-Lab-Token":credential}, body:JSON.stringify(body)};
  const response = await fetch("/api/" + path, {cache:"no-store", ...options});
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || response.statusText), {status:response.status});
  return data;
}
const reason = () => (overview.readonly_reason === "agent" ? "助手启动的看板只供查看。" : "非本机地址只供查看。") + "请在本人终端运行 ./bin/lab dash";
function permission() {
  const read = overview.readonly;
  if (overview.dashboard_version !== 2) {
    $("#auth").disabled = true;
    $("#auth").textContent = "需重启看板";
    $("#unlock").hidden = true;
    return;
  }
  $("#auth").disabled = false;
  $("#auth").className = "pill " + (read ? "" : AUTH_OK ? "ok" : "warn");
  $("#auth").innerHTML = icon(!read && AUTH_OK ? "unlock" : "lock") + (read ? "只读模式" : AUTH_OK ? "已解锁" : "未解锁 · 点击输入口令");
  $("#auth").title = read ? reason() : AUTH_OK ? "退出或更换口令" : "输入口令";
  $("#unlock").hidden = read || AUTH_OK;
}
function requireAuth() {
  if (overview?.dashboard_version !== 2) { toast("后台版本已过期，请按页顶提示重启看板"); return false; }
  if (overview && !overview.readonly && AUTH_OK) return true;
  if (!overview) return false;
  if (overview.readonly) toast(reason());
  else {
    if (modal.open) modal.close();
    $("#password").focus();
    $("#unlock").scrollIntoView({block:"center"});
    toast("请先粘贴口令解锁");
  }
  return false;
}
function logout() {
  authVersion++;
  token = "";
  AUTH_OK = false;
  storage.set(key, "");
  permission();
}
async function validate(candidate, manual = false) {
  const version = ++authVersion;
  if (overview.dashboard_version !== 2 || overview.readonly || !candidate) {
    AUTH_OK = false;
    permission();
    return;
  }
  try {
    await api("auth", {}, candidate);
    if (version !== authVersion) return;
    token = candidate;
    AUTH_OK = true;
    storage.set(key, token);
    $("#password").value = "";
    if (manual) toast("已解锁，可以保存决定");
  } catch (err) {
    if (version !== authVersion) return;
    AUTH_OK = false;
    if (err.status === 403) logout();
    toast(err.message);
  }
  permission();
}
async function busy(button, task) {
  if (!button || button.disabled) return;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  try { await task(); } catch (err) { toast(err.message); }
  finally { button.disabled = false; button.removeAttribute("aria-busy"); }
}
$("#unlock").onsubmit = e => {
  e.preventDefault();
  const value = $("#password").value.trim();
  let candidate = value;
  if (value.includes("?")) candidate = new URLSearchParams(value.split("?")[1].split("#")[0]).get("t");
  if (!candidate || !/^[\w-]+$/.test(candidate)) return toast("请检查口令或完整链接");
  busy($("#unlock button"), () => validate(candidate, true));
};
window.addEventListener("storage", e => {
  if (e.key === key && overview) validate(token = e.newValue || "");
});
function dialog(title, body, cls = "") {
  modal.className = cls;
  if ($("#toast",modal)) document.body.append($("#toast",modal));
  modal.innerHTML = `<div class="modal-head row"><h2 id="modal-title">${esc(title)}</h2><button data-close aria-label="关闭">${icon("close")}</button></div>${body}`;
  modal.showModal();
}
modal.onclick = e => { if (e.target.closest("[data-close]")) modal.close(); };
modal.onclose = () => {
  clearTimeout(logTimer);
  const status = $("#toast", modal);
  if (status) document.body.append(status);
  modal.replaceChildren();
};
$("#auth").onclick = () => {
  if (!AUTH_OK || overview.readonly) return requireAuth();
  dialog("管理口令", '<p>退出后，此浏览器需要重新输入口令才能保存决定。</p><div class="row end"><button data-close>取消</button><button class="primary" id="logout">退出或更换口令</button></div>');
  $("#logout").onclick = () => { modal.close(); logout(); $("#password").focus(); };
};
async function copy(value) {
  try { await navigator.clipboard.writeText(value); }
  catch {
    const field = document.createElement("textarea");
    document.body.append(field);
    field.value = value;
    field.select();
    const ok = document.execCommand("copy");
    field.remove();
    if (!ok) return toast("请手动复制");
  }
  toast("已复制");
}

// Build markup from tokens once. Untrusted text is never reparsed as HTML.
const filePattern = /\.(png|jpe?g|webp|svg|pdf)$/i;
const chartURL = (rid, name) => `/api/round/${enc(rid)}/chart/${enc(name)}`;
const artifactURL = rel => "/api/artifact/" + rel.split("/").map(enc).join("/");
const sampleURL = (d, name) => `/api/sample/${enc(d.slug)}/${enc(name)}`;
function localMedia(text, rid) {
  if (round?.outdated) return null;
  const match = text.match(/#page=([1-9]\d*)$/);
  const page = match ? Number(match[1]) : null;
  const path = text.slice(0, match?.index).replace(/^(\.\.\/|\.\/|\/)+/, "");
  if (!filePattern.test(path) || path.split("/").includes("..") || path.includes("#")) return null;
  if (page && (!Number.isSafeInteger(page) || !/\.pdf$/i.test(path))) return null;
  let url;
  if (rid && /^charts\/[^/]+$/.test(path)) url = chartURL(rid, path.slice(7));
  else if (/^(runs\/|research\/(rounds|trash)\/R\d+\/charts\/)/.test(path)) url = artifactURL(path);
  else if (/^(?:api\/)?artifact\/(?:runs|research)\//.test(path)) url = artifactURL(path.replace(/^(?:api\/)?artifact\//,""));
  else if (/^api\/sample\/[^/]+\/[^/]+$/.test(path)) url = "/" + path;
  return url ? {url, page} : null;
}
function mediaAttrs({url, page}, title, caption = "") {
  return `data-media href="${esc(url)}" title="${esc(title)}" data-page="${page || ""}" data-caption="${esc(caption)}"`;
}
function mediaChip(media, label, embed = false) {
  const {url, page} = media;
  const attr = mediaAttrs(media, label);
  if (embed && !/\.pdf$/i.test(url))
    return `<a ${attr}><img src="${esc(url)}" loading="lazy" alt="${esc(label)}"></a>`;
  return `<a class="media-chip" ${attr}>${icon("chart")}${esc(label || "预览")}${page ? `<small>第 ${page} 页</small>` : ""}</a>`;
}
function math(s) {
  const symbols = {rho:"ρ", alpha:"α", beta:"β", gamma:"γ", sigma:"σ", mu:"μ", delta:"δ", Delta:"Δ", theta:"θ", pi:"π", times:"×", pm:"±", leq:"≤", geq:"≥", to:"→"};
  return join((s.match(/\\[a-zA-Z]+|[_^](?:\{[^}]*\}|\w)|[a-zA-Z]|./gu) || []).map(t => {
    if (t.startsWith("\\")) return symbols[t.slice(1)] || esc(t);
    if (/^[_^]./.test(t)) {
      const tag = t[0] === "_" ? "sub" : "sup";
      return `<${tag}>${esc(t.slice(1).replace(/^\{|\}$/g,""))}</${tag}>`;
    }
    return /^[a-zA-Z]$/.test(t) ? `<i>${t}</i>` : esc(t);
  }));
}
function inline(src, rid = round?.id) {
  const pattern = /`[^`\n]+`|!?\[[^\]\n]*\]\([^\n)]+\)|\*\*[^*\n]+\*\*|\*[^*\n]+\*|~~[^~\n]+~~|\$[^$\n]+\$|【改动】|https?:\/\/[^\s<>"'）)]+/g;
  let out = "", last = 0;
  for (const match of String(src).matchAll(pattern)) {
    const t = match[0];
    out += esc(src.slice(last, match.index));
    last = match.index + t.length;
    if (t.startsWith("`")) {
      const text = t.slice(1,-1), media = localMedia(text, rid);
      out += `<code>${esc(text)}</code>` + (media ? " " + mediaChip(media, "预览") : "");
    } else if (t.startsWith("$")) out += `<span class="math">${math(t.slice(1,-1))}</span>`;
    else if (t === "【改动】") out += pill("改动", "warn");
    else if (/^[*~]/.test(t)) {
      const tag = t.startsWith("**") ? "strong" : t.startsWith("~") ? "del" : "em";
      const n = tag === "em" ? 1 : 2;
      out += `<${tag}>${inline(t.slice(n,-n), rid)}</${tag}>`;
    } else {
      const link = t.match(/^(!?)\[([^\]]*)\]\((.+)\)$/);
      const label = link ? link[2] : t, href = link ? link[3].trim() : t;
      let path = href;
      try { path = decodeURIComponent(href); } catch {}
      const media = localMedia(path, rid);
      const table = round && href.match(/^results\.md#table-(\d+-\d+)$/);
      if (table) {
        out += `<button class="mini" data-table="${table[1]}">${esc(label)}</button>`;
      } else if (media) {
        out += mediaChip(media, label, link?.[1]);
      } else if (/^https?:\/\/[^\s]+$/i.test(href)) {
        out += `<a target="_blank" rel="noopener noreferrer" href="${esc(href)}">${esc(label)}</a>`;
      } else out += esc(label);
    }
  }
  return out + esc(src.slice(last));
}
const listMarker = /^(\s*)([-+*]|\d+[.)])\s+(.+)$/;
function md(src, depth = 0) {
  if (!src) return "";
  if (depth > 12) return esc(src);
  const lines = String(src).replace(/\r/g,"").replace(/\t/g,"    ").split("\n");
  const cells = row => row.trim().replace(/^\||\|$/g,"").split(/(?<!\\)\|/).map(c => c.trim().replace(/\\\|/g,"|"));
  const tableAt = i => lines[i]?.includes("|") && lines[i+1]?.includes("|") && cells(lines[i+1]).every(c => /^:?-{2,}:?$/.test(c));
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i], l = line.trim(), marker = line.match(listMarker);
    if (!l) { i++; continue; }
    if (l.startsWith("```")) {
      const buf = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) buf.push(lines[i++]);
      i++;
      out.push(`<pre><button class="mini" data-copy>${icon("copy")}复制</button><code>${esc(buf.join("\n"))}</code></pre>`);
    } else if (tableAt(i)) {
      const align = cells(lines[i+1]);
      const row = (s, tag) => "<tr>" + join(cells(s).map((v, j) => {
        const a = align[j] || "";
        const cls = a.endsWith(":") ? (a.startsWith(":") ? "center" : "num") : !a.startsWith(":") && /^[+−-]?\d/.test(v) ? "num" : "";
        return `<${tag} class="${cls}">${inline(v)}</${tag}>`;
      })) + "</tr>";
      let html = "<thead>" + row(l, "th") + "</thead><tbody>";
      i += 2;
      while (i < lines.length && lines[i].includes("|") && !listMarker.test(lines[i])) html += row(lines[i++], "td");
      out.push(`<div class="table-wrap"><table>${html}</tbody></table></div>`);
    } else if (/^#{1,6}\s/.test(l)) {
      const n = Math.min(5, l.indexOf(" ") + 1);
      out.push(`<h${n}>${inline(l.replace(/^#+\s+/,""))}</h${n}>`);
      i++;
    } else if (/^(---+|\*\*\*+|___+)$/.test(l)) { out.push("<hr>"); i++; }
    else if (l.startsWith(">")) {
      const buf = [];
      while (lines[i]?.trim().startsWith(">")) buf.push(lines[i++].trim().replace(/^>\s?/,""));
      out.push("<blockquote>" + md(buf.join("\n"), depth+1) + "</blockquote>");
    } else if (marker) {
      const indent = marker[1].length, ordered = /^\d/.test(marker[2]), tag = ordered ? "ol" : "ul";
      const items = [];
      while (i < lines.length) {
        const m = lines[i].match(listMarker);
        if (!m || m[1].length !== indent || /^\d/.test(m[2]) !== ordered) break;
        i++;
        const buf = [m[3]];
        while (i < lines.length) {
          const next = lines[i];
          if (!next.trim() && (lines[i+1] || "").search(/\S/) > indent) { buf.push(""); i++; continue; }
          if (next.search(/\S/) <= indent) break;
          buf.push(next.slice(Math.min(next.search(/\S/), indent + 2)));
          i++;
        }
        items.push("<li>" + md(buf.join("\n"), depth+1) + "</li>");
      }
      out.push(`<${tag}>${join(items)}</${tag}>`);
    } else {
      const buf = [inline(l)];
      i++;
      while (lines[i]?.trim() && !listMarker.test(lines[i]) && !tableAt(i) && !/^\s*(#{1,6}\s|```|>|---|\*\*\*|___)/.test(lines[i])) buf.push(inline(lines[i++]));
      out.push("<p>" + buf.join("<br>") + "</p>");
    }
  }
  return `<div class="md">${join(out)}</div>`;
}


const previewURL = (url, page) => url.startsWith("/api/round/") ?
  url.replace("/chart/", "/chart-preview/") + "?page=" + page : url + "?preview=1&page=" + page;
const pages = new Map();
function figureCard(f) {
  const media = localMedia(f.path + (f.page ? "#page=" + f.page : ""), round.id);
  if (!media) return empty(f.title + " · 无法预览");
  const {url, page} = media, pdf = /\.pdf$/i.test(url);
  const badge = pdf ? page ? `PDF 第 ${page} 页` : "PDF" : "实拍样本";
  return `<a class="figure-card" ${mediaAttrs(media, f.title, f.caption)}>
    <div>${pdf ? `<img data-pdf data-page="${page || ""}" alt="${esc(f.title)}">` :
      `<img loading="lazy" src="${esc(url)}" alt="${esc(f.title)}">`}<span>${badge}</span></div>
    <strong>${esc(f.title)}</strong>${f.caption ? `<small>${esc(f.caption)}</small>` : ""}</a>`;
}
const figures = (title, list) => list?.length ?
  `<h3 class="subhead">${title}</h3><div class="gallery figure-grid">${join(list.map(figureCard))}</div>` : "";
function thumbnail(url, name, note = "", count = null) {
  const pdf = /\.pdf$/i.test(url);
  if (count) pages.set(url, count);
  return `<a class="thumb" data-media href="${esc(url)}" title="${esc(name)}">
    <div>${pdf ? `<img data-pdf alt="PDF"><span class="pill">${count ? count+" 页" : "PDF"}</span>` :
      `<img loading="lazy" src="${esc(url)}" alt="${esc(name)}">`}</div>
    <strong>${esc(name)}</strong>${note ? `<small>${esc(note)}</small>` : ""}</a>`;
}
async function renderPDF(img, url, page, fallback, loaded) {
  try {
    const response = await fetch(previewURL(url, page));
    if (!response.ok || !response.headers.get("Content-Type")?.startsWith("image/")) throw new Error();
    const count = Number(response.headers.get("X-Page-Count"));
    if (count) pages.set(url, count);
    const blob = await response.blob();
    if (!img.isConnected) return;
    const src = URL.createObjectURL(blob);
    img.onload = () => URL.revokeObjectURL(src);
    img.onerror = () => { URL.revokeObjectURL(src); if (img.isConnected) fallback(); };
    img.src = src;
    loaded(pages.get(url));
  } catch {
    if (img.isConnected) fallback();
  }
}
const observer = new IntersectionObserver(entries => {
  for (const {target:img, isIntersecting} of entries) {
    if (!isIntersecting || !img.isConnected) continue;
    observer.unobserve(img);
    const page = Number(img.dataset.page);
    renderPDF(img, img.closest("a").getAttribute("href"), page ? page - 1 : 0,
      () => img.parentElement.innerHTML = icon("chart") + "打开 PDF",
      n => { if (n && !page) img.nextElementSibling.textContent = (img.closest(".figure-card") ? "PDF · " : "") + n + " 页"; });
  }
}, {rootMargin:"160px"});
function watchPDF() {
  // The same page can have different captions in a result and a revised observation.
  for (const card of $$("article")) {
    const captions = new Map($$(".figure-card",card).map(el=>[el.href+"#"+el.dataset.page, el.dataset.caption]));
    for (const link of $$(".md [data-media]",card)) {
      link.dataset.caption = captions.get(link.href+"#"+link.dataset.page) || "";
    }
  }
  observer.disconnect();
  $$("img[data-pdf]:not([src])").forEach(el => observer.observe(el));
}
function lightbox(link) {
  const group = link.closest(".gallery");
  const items = group ? $$("[data-media]", group) : [link];
  const startPage = item => /^[1-9]\d*$/.test(item.dataset.page) ? Number(item.dataset.page) - 1 : 0;
  let pos = items.indexOf(link), page = startPage(link), count = 1;
  dialog("查看图表", `<div id="canvas"></div><div id="caption" hidden></div><div class="row controls">
    ${items.length > 1 ? '<button id="prev-image">上一张</button>' : ""}<button id="prev" aria-label="上一页">${icon("left")}</button>
    <strong id="page"></strong><button id="next" aria-label="下一页">${icon("right")}</button>
    ${items.length > 1 ? '<button id="next-image">下一张</button>' : ""}
    <a id="original" target="_blank" rel="noopener">打开原文件 ${icon("external")}</a></div>`, "viewer");
  function controls() {
    if (items.length > 1) {
      $("#prev-image").disabled = !pos;
      $("#next-image").disabled = pos === items.length - 1;
    }
    $("#prev").disabled = !page && !pos;
    $("#next").disabled = page + 1 >= count && pos + 1 === items.length;
    $("#page").textContent = (items.length > 1 ? `${pos+1} / ${items.length} 张   ` : "") + (count > 1 || items.length === 1 ? `${page+1} / ${count} 页` : "");
  }
  function show() {
    const item = items[pos], url = item.getAttribute("href");
    $("#modal-title").textContent = item.title || decodeURIComponent(url.split("/").pop());
    const pdf = /\.pdf$/i.test(url);
    $("#original").href = url + (pdf ? "#page=" + (page + 1) : "");
    const current = !item.dataset.page || startPage(item) === page ? item :
      $$(".figure-card", item.closest("article") || group || item).find(el =>
        el.getAttribute("href") === url && startPage(el) === page);
    const caption = current?.dataset.caption;
    $("#caption").hidden = !caption;
    $("#caption").textContent = caption ? "看图重点　" + caption.replace(/^看图重点[：:]\s*/, "") : "";
    const canvas = $("#canvas");
    const img = new Image();
    img.alt = $("#modal-title").textContent;
    img.onclick = () => img.classList.toggle("zoom");
    canvas.replaceChildren(img);
    count = pages.get(url) || page + 1;
    controls();
    if (pdf) {
      renderPDF(img, url, page, () => {
        canvas.innerHTML = '<p class="empty">此页无法生成预览。请检查文件和页码，或点击下方「打开原文件」查看 PDF。</p>';
        controls();
      }, n => { count = n || page + 1; controls(); });
    } else {
      img.onerror = () => {
        if (img.isConnected) canvas.textContent = "样本图无法读取。请确认当前服务器有这个文件：" + decodeURIComponent(url);
      };
      img.src = url;
    }
  }
  function changeImage(step) {
    if (!items[pos + step]) return;
    pos += step;
    page = startPage(items[pos]);
    show();
  }
  function move(step) {
    if (page + step < 0 || page + step >= count) return changeImage(step);
    page += step;
    show();
  }
  if (items.length > 1) {
    $("#prev-image").onclick = () => changeImage(-1);
    $("#next-image").onclick = () => changeImage(1);
  }
  $("#prev").onclick = () => move(-1);
  $("#next").onclick = () => move(1);
  show();
}
modal.addEventListener("keydown", e => {
  if (e.key === "ArrowLeft") $("#prev")?.click();
  if (e.key === "ArrowRight") $("#next")?.click();
});

const roles = {you:"研究员", gemini:"执笔方", codex:"Codex", running:"运行中", done:"已结束"};
const judgments = {pushback:"坚持原说法", keep:"接受核对，观点仍成立", wrong:"已修正", agree:"无异议"};
const labels = {star:"值得关注", keep:"留档", drop:"不要"};
const glyphs = {star:"star", keep:"clip", drop:"trash"};
const picked = level => level ? pill(labels[level], level === "star" ? "you" : "", glyphs[level]) : pill("待挑","warn");
const judge = kind => kind ? pill(judgments[kind] || kind, "gemini") : "";
const check = mark => pill(mark && mark !== "未核对" ? "数字 " + mark : "未核对", mark === "✓" ? "ok" : mark === "✗" ? "bad" : "warn");
const tabs = {plan:["方案与批准","rounds"], results:["结果与图表","chart"], obs:["最终发现与挑线索","obs"], runs:["运行记录","log"]};
const target = code => ({curate:"obs", check:"obs", reply:"obs", observe:"results", record:"results", answer:"results", running:"runs"}[code] || "plan");
const go = (rid, t, id) => `#/round/${enc(rid)}?tab=${t}${id ? "&focus=" + enc(id) : ""}`;
function action(a, rid) {
  return `<div class="action"><div class="row">${pill(roles[a.who], a.who)}
    <a href="${go(rid,target(a.code),a.ids?.[0])}">${esc(rid)} · ${esc(a.label)} ${icon("arrow")}</a></div>
    ${a.title ? `<small>${esc(a.title)}</small>` : ""}
    ${a.say ? `<div class="say"><small>${a.who === "gemini" ? "agy" : "Codex"}${a.deep ? " · High" : ""}</small><code>${esc(a.say)}</code><button data-copy title="复制">${icon("copy")}</button></div>` : ""}</div>`;
}
function writer(actions) {
  return actions.some(a => a.who === "gemini") ? fold("执笔方默认 Gemini，可在终端手动选择 Claude",
    md("```\n./bin/lab open gemini\n```\n出方案和回应审稿用 High\n```\n./bin/lab open gemini --deep\n```\n本次改用 Claude Opus 5.5 Medium\n```\n./bin/lab open claude\n```")) : "";
}
const stars = () => overview.lines.filter(l => l.level === "star");
const heading = (title, kicker, extra="") => `<div class="heading row"><div><small>${esc(kicker)}</small><h1>${esc(title)}</h1></div>${extra}</div>`;
function navigation() {
  const o = overview, b = o.brief, active = system?.active_runs.length || 0;
  $("#topic").textContent = b.title;
  $("#venue").innerHTML = pill(b.venue,"gemini") + (b.days_left == null ? "" : `<span title="${esc(b.deadline + " " + b.deadline_note)}">${pill(b.days_left+" 天","you")}</span>`);
  const nav = [["","总览","home"],["rounds","每一轮","rounds",o.rounds.length],["lines","线索库","star",stars().length],
    ["data","数据集","data",o.datasets.length],...(atlas?[["atlas","实验数据核对","obs"]]:[]),["compute","算力与运行","cpu",active || null],["trash","回收站","trash",o.trash.length || null]];
  $("nav").innerHTML = join(nav.map(([id, label, glyph, count]) =>
    `<a href="#/${id}" class="${id === (route === "round" ? "rounds" : route) ? "on" : ""}">${icon(glyph)}${label}${count != null ? pill(count,id==="compute"?"running":"") : ""}</a>`));
  if (!system) return;
  const cards = system.gpus, busy = cards.filter(g => !g.idle).length;
  const used = cards.reduce((v,g) => v+g.mem_used_mb,0), total = cards.reduce((v,g) => v+g.mem_total_mb,0);
  const model = cards.length && cards.every(g=>g.name===cards[0].name) ? cards[0].name.replace(/NVIDIA |GeForce |RTX /g,"") : "GPU";
  const gpu = cards.length ? `${cards.length}×${esc(model)} · ${busy ? busy+" 忙碌 · 显存 "+Math.round(100*used/total)+"%" : cards.length+"/"+cards.length+" 空闲"}` : "GPU 未知";
  $("#snapshot").innerHTML = icon("gpu") + gpu + " · CPU " + (system.cpu.util_est_pct ?? "—") + "%";
  $("#snapshot").className = "pill " + (busy ? "running" : "");
}
function home() {
  const o = overview, cards = system?.gpus || [];
  const kpi = (label, n, sub, href, cls) => `<a class="card kpi ${cls}" href="${href}"><small>${label}${icon("arrow")}</small><b>${n}</b>${sub}</a>`;
  const waiting = o.waiting.map(w => `<a class="entry" href="${go(w.round,target(w.kind))}">${pill(w.round,"you")} ${esc(w.label)} ${icon("right")}</a>`);
  const recent = o.recent.map(r => `<a class="entry" href="${go(r.round,"obs",r.id)}"><div class="row"><b>${esc(r.round+" · "+r.id)}</b>
    ${r.reply ? judge(r.reply) : check(r.check)}${picked(r.picked)}</div>${inline(r.title,r.round)}</a>`);
  const first = o.waiting[0];
  return heading("研究总览","工作台  /  "+(o.brief.venue || "课题")) + `<div class="kpis">
    ${kpi("等你决定",o.waiting.length,"待处理事项",first ? go(first.round,target(first.kind)) : "#/rounds","amber")}
    ${kpi("活跃轮次",o.rounds.filter(r=>r.stage.who!=="done").length+" <em>/ "+o.rounds.length+"</em>","正在推进 / 全部","#/rounds","")}
    ${kpi("算力快照",cards.length ? cards.filter(g=>g.idle).length+" <em>/ "+cards.length+" 卡空闲</em>" : "—",
      `<div class="minibars">${join(cards.map(g=>bar(g.mem_used_mb/g.mem_total_mb*100)))}</div>CPU 负载 ${system?.cpu.load_1m ?? "—"}`,"#/compute","green")}
    ${kpi("精选线索",stars().length, o.datasets.length+" 个数据集","#/lines","violet")}</div>
    <div class="columns"><div class="stack">
    ${section("现在可以分别处理",join(o.turn.map(t=>action(t,t.round))) || empty("目前没有进行中的轮次"))}
    ${writer(o.turn)}
    ${section("等你决定",join(waiting) || empty("暂无待办"))}
    ${o.gemini_problems.length ? section("Gemini 未完成的调用",join(o.gemini_problems.map(p=>`<p>${esc([p.at,p.job,p.error||p.status].join(" · "))}</p>`)),"warn") : ""}
    ${fold("最近的助手调用",join(o.usage.map(u=>`<p>${esc([u.at,u.round,u.model,u.job,u.status,u.sec+" 秒"].filter(Boolean).join(" · "))}</p>`)))}
    </div><div class="stack">
    ${section("最近发现速览",join(recent) || empty("还没有观察记录"))}
    ${section(icon("star")+" 精选线索",join(stars().slice(0,5).map(l=>`<a class="entry" href="${go(l.round,"obs",l.obs)}">${esc(l.title)}</a>`)) || empty("还没有精选线索"))}
    ${section('<a href="#/data">数据集视觉速览 →</a>',`<div class="preview-strip">${join(o.datasets.filter(d=>d.samples.length).slice(0,3).map(d=>`<a href="#/data/${enc(d.slug)}"><img loading="lazy" src="${sampleURL(d,d.samples[0])}" alt=""><small>${esc(d.name)}</small></a>`))}</div>`)}
    </div></div>`;
}


function stepper(r) {
  const names = ["原话","检索","方案","审稿","批准","运行","结果","观察核对","挑线索"];
  const steps = {pick:1,plan:2,review:3,respond:3,approve:4,explain:4,run:5,running:5,record:6,answer:6,observe:6,check:7,reply:7,curate:8};
  const completed = [r.ask,r.search,r.plan?.cards.length,r.review,Object.keys(r.approval.items).length,r.runs.length,
    Object.keys(r.results).length,r.observations?.length,Object.keys(r.picked).length];
  return '<ol class="steps">' + join(names.map((name,i) => {
    const current = (r.actions || []).filter(a => steps[a.code] === i);
    const state = current.some(a=>a.who==="you") ? "you" : current.length ? "live" : completed[i] ? "done" : "";
    const label = {you:"等你决定",live:"进行中",done:"已完成"}[state] || (i===1 && r.plan ? "未检索" : "暂无记录");
    return `<li class="${state}" title="${label}"><b>${state==="done" ? icon("check") : i+1}</b>${name}</li>`;
  })) + "</ol>";
}
function workspace(r, params) {
  const actions = r.actions || [];
  const next = actions.find(a=>a.who==="you") || actions[0];
  tab = Object.hasOwn(tabs,params.get("tab")) ? params.get("tab") :
    next && next.who !== "done" ? target(next.code) : r.observations?.length ? "obs" : r.results_raw ? "results" : "plan";
  const title = (r.plan?.title || "轮次工作台").replace(/^R\d+\s*·\s*/,"");
  const ask = (r.ask || "").replace(/^#.*\n/,"").trim();
  return `<div class="round-head">
    ${heading(title, "每一轮  /  "+r.id+(r.trashed ? "  /  回收站" : ""))}
    <div class="quote">${pill("研究员原话","you")}<span>${esc(ask)}</span></div>
    ${stepper(r)}
    ${actions.length ? `<div class="card next">${join(actions.map(a=>action(a,r.id)))}${writer(actions)}</div>` : ""}
    </div><div class="tabs">${join(Object.entries(tabs).map(([id,[label,glyph]]) =>
      `<a class="${tab===id?"on":""}" href="${go(r.id,id)}">${icon(glyph)}${label}</a>`))}</div>
    <div class="stack">${({plan:planView,results:resultsView,obs:obsView,runs:runsView})[tab](r)}</div>
    <div class="bottom">${r.trashed ? '<button data-write="restore">恢复这一轮</button>' :
      `<button class="danger" data-write="trash">${icon("trash")}整轮放进回收站</button> 原始运行输出会保留`}</div>`;
}
const choices = {approved:"批准", hold:"暂缓", confused:"没看懂", dropped:"不做"};
function original(r,id) {
  const v = r.approval.items[id];
  return !v || v.changed ? ["",""] : [v.state,v.note || ""];
}
function experiment(r, c) {
  const id = c.id, probs = r.lint.cards?.[id] || [], prior = r.approval.items[id];
  const dropped = r.trash[id], revised = prior?.changed;
  const [state,note] = drafts.get(r.id)?.[id] || original(r,id);
  const status = dropped ? "已丢弃" : revised ? "卡片已改，需重新决定" : prior?.state === "approved" ? "已批准" : choices[prior?.state] || "未决定";
  const fields = Object.entries(c.fields).filter(([,v])=>v).map(([k,v]) => {
    const cls = k==="正常应该看到" ? "codex" : k==="看到什么算意外" ? "you" : ["怎么做","要看的细节","研究员要求的修改"].includes(k) ? "full" : "";
    return `<div class="field ${cls}"><h4>${esc(k)}</h4>${md(v)}</div>`;
  });
  return `<article class="card" id="item-${id}"><div class="row title">${pill(id,"gemini")}<h2>${esc(c.title)}</h2>
    ${pill(status,revised || dropped ? "bad" : prior?.state === "approved" ? "ok" : "warn")}
    ${join((r.actions || []).filter(a=>a.ids.includes(id)).map(a=>pill(a.label,a.who)))}</div>
    ${r.reminders?.[id] ? notice(r.reminders[id]) : ""}
    <div class="fields">${join(fields)}</div>${probs.length ? notice("还不能批准 · "+probs.join("；")) : ""}
    ${dropped || r.trashed ? "" : `<div class="decide row" data-exp="${id}">
      ${join(Object.entries(choices).map(([k,v])=>`<label><input type="radio" name="d-${id}" value="${k}" ${state===k?"checked":""} ${k==="approved" && probs.length?"disabled":""}><span>${v}</span></label>`))}
      <input type="text" placeholder="留言，或写下哪里没看懂" value="${esc(note)}">
      ${r.results[id] ? `<button class="danger" title="实验放进回收站" data-write="trash" data-id="${id}">${icon("trash")}</button>` : ""}</div>`}</article>`;
}
const notice = s => `<div class="notice warn">${esc(s)}</div>`;
function planView(r) {
  const p = r.plan, rv = r.review, rc = r.recall;
  let out = "";
  if (r.directions) {
    const ids = [...new Set(r.directions.match(/\bD\d+\b/g) || [])];
    out += section("研究方向",md(r.directions) + (r.choice ? pill("已选 "+r.choice.pick,"ok")+esc(r.choice.note) : r.trashed ? "" :
      `<div class="row">${join(ids.map(id=>`<button data-write="pick" data-id="${id}">选 ${id}</button>`))}<input id="picknote" placeholder="补充说明"></div>`));
  }
  if (p) {
    out += section("这一轮想弄清什么 "+pill("第 "+p.version+" 版 · "+(p.meta.author || "执笔方"),"gemini"),md(p.goal));
    if (p.disputes?.trim()) out += section("还没谈拢，等你拍板",md(p.disputes),"warn");
    out += join((r.lint.warnings||[]).map(notice));
    out += join(p.cards.map(c=>experiment(r,c)));
    out += fold("本轮合计 "+(r.lint.hours?pill("估计 "+r.lint.hours+" 小时"):""),md(p.total));
  }
  if (rv) {
    const count = rv.objections.filter(x=>x.blocking).length;
    out += fold("Codex 审稿 "+pill(count+" 条阻塞","bad")+pill((rv.objections.length-count)+" 条建议","codex"),
      md(rv.strengths)+md(rv.verify)+join(rv.objections.map(x=>section(pill(x.type,x.blocking?"bad":"codex")+" "+esc(x.id+" "+x.title),md(x.text),x.blocking?"bad":"codex")))+md(rv.limits)+md(rv.facts));
  }
  out += fold("执笔方对审稿的回应",md(p?.response))+fold("执笔方亲自读过",md(p?.read))+fold("和线索库的关系",md(p?.lines));
  out += fold("检索结果 "+(rc?pill("召回 "+rc.found.length+"/"+rc.total,"codex"):""), (rc?.missed.length ? notice("未召回 · "+rc.missed.join("；")) : "")+md(r.search));
  out += fold("讲解",md(r.explain));
  for (const x of r.approval.history.filter(x=>x.state==="revised")) {
    out += fold(esc(x.exp+" 修订对比 · "+x.at),'<div class="columns"><div><h3>先前批准</h3>'+md(x.before || "旧记录缺少原文")+'</div><div><h3>重新批准</h3>'+md(x.after)+'</div></div>');
  }
  return out || empty("还没有方案");
}
function changed() {
  const d = {};
  for (const el of $$(".decide")) {
    const id = el.dataset.exp, value = [$(":checked",el)?.value || "",$("input[type=text]",el).value];
    if (JSON.stringify(value)!==JSON.stringify(original(round,id))) d[id]=value;
  }
  if (Object.keys(d).length) drafts.set(round.id,d);
  else drafts.delete(round.id);
  savebar();
}
function savebar() {
  const n = round && tab==="plan" ? Object.keys(drafts.get(round.id) || {}).length : 0;
  $("#savebar").hidden = !n;
  $("#savebar strong").textContent = `已修改 ${n} 项决定`;
}
$("#undo").onclick = () => {
  drafts.delete(round.id);
  for (const el of $$(".decide")) {
    const [state,note] = original(round,el.dataset.exp);
    $$("input[type=radio]",el).forEach(x=>x.checked=x.value===state);
    $("input[type=text]",el).value=note;
  }
  savebar();
};
window.addEventListener("beforeunload",e=>{ if (drafts.size) { e.preventDefault(); e.returnValue=""; } });
const options = values => join(values.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`));
function diagnosticStrip(id, run="") {
  return join((round.artifacts[id]||[]).filter(x=>!run||x.run===run).map(x=>thumbnail(artifactURL(x.rel),x.name,x.run)));
}
function jumpList(rows, view) {
  if (!rows.length) return "";
  return `<div class="row jump-list"><small>跳到</small>${join(rows.map(x=>
    `<a class="pill" href="${go(round.id,view,x.id)}" title="${esc(round.reply?.items[x.id]?.title || x.title)}">${x.id}</a>`))}</div>`;
}
function resultTables(ids) {
  return ids.flatMap(id => {
    const body = round.results[id]?.core_md || "";
    const heads = [...body.matchAll(/^\*\*表\s*(\d+-\d+)\s+(.+?)\*\*\s*$/gm)];
    return heads.map((m,i)=>({key:m[1], title:"表 "+m[1]+"　"+m[2],
      text:body.slice(m.index+m[0].length,heads[i+1]?.index)}));
  });
}
function tableLinks(ids) {
  const tables = resultTables(ids);
  return tables.length ? `<div class="row sources"><b>原始结果表</b>${join(tables.map(t=>
    `<button class="mini" data-table="${t.key}">${esc(t.title)}</button>`))}</div>` : "";
}
function resultsView(r) {
  const curated = Object.values(r.results).some(x => x.figures?.length);
  const charts = `<div class="gallery charts">${join(r.charts.map(c=>thumbnail(chartURL(r.id,c.name),c.name,size(c.size),c.pages)))}</div>`;
  const chart = !r.charts.length ? "" : curated ? fold(`查看本轮 charts/ 全部原始图表（${r.charts.length} 张）`, charts) :
    section("图表画廊 "+pill(r.charts.length), charts);
  const ids = [...new Set([...Object.keys(r.results), ...Object.keys(r.artifacts).filter(k=>r.artifacts[k].length)])].sort();
  const scan = r.outdated || r.scanned ? "" : '<div><button data-scan>加载各次运行的诊断图集</button> <small>下方已展示精选图表与样本</small></div>';
  return scan + jumpList(ids.map(id=>({id,title:r.results[id]?.title})), "results") + chart + join(ids.map(id => {
    const x = r.results[id] || {}, art = r.artifacts[id] || [], past = r.answers[id] || [];
    const ask = r.actions?.some(a=>a.code==="answer" && a.ids.includes(id));
    const runs = r.runs.filter(run=>run.exp===id);
    const structured = x.core_md || x.figures?.length || x.details_md;
    const diagnostics = art.length ? `${art.length === 48 ? "<p><small>看板按实验最多列出 48 个预览，完整文件保留在各次运行目录。</small></p>" : ""}
      <div class="row title"><h3>本实验诊断图集</h3>
      <select data-art="${id}" aria-label="按运行筛选"><option value="">全部运行</option>${options([...new Set(art.map(x=>x.run))])}</select></div>
      <div class="gallery strip">${diagnosticStrip(id)}</div>` : "";
    const body = structured ? `${x.summary ? `<div class="lead">${md(x.summary)}</div>` : ""}
      ${x.diff && !/^无[。.]?$/.test(x.diff) ? `<div class="notice you"><b>和方案不一样的地方</b>${md(x.diff)}</div>` : ""}
      ${x.core_md ? `<h3 class="subhead">核心结果</h3>${md(x.core_md)}` : ""}
      ${figures("精选图表与实拍样例",x.figures)}
      ${x.expect ? `<div class="notice codex"><b>对照跑前预期</b>${md(x.expect)}</div>` : ""}
      ${x.question ? `<div class="notice warn"><b>问你</b>${md(x.question)}</div>` : ""}` : md(x.text);
    return `<article class="card result" id="item-${id}"><div class="title row">${pill(id,"codex")}<h2>${inline(x.title||"诊断材料")}</h2>
      ${pill(x.state || "未记录",x.state?.startsWith("完成")?"ok":"warn")}${pill(runs.length+" 次运行")}</div>${body}
      ${join(past.map(a=>`<div class="notice you"><b>当时的问题</b> ${esc(a.question)}<br><b>你的回答 · ${esc(a.at)}</b> ${esc(a.answer)}</div>`))}
      ${join(runs.filter(run=>run.decision).map(run=>`<p>按回答实际执行 · ${esc(run.note+" · "+run.started)}</p>`))}
      ${ask ? `<div class="notice warn"><textarea placeholder="写下你对这项实验的决定"></textarea><button class="primary" data-write="answer" data-id="${id}">回答 Codex</button></div>` : ""}
      ${fold("展开工程与复现细节",md(x.details_md))}
      ${structured ? fold("查看完整结果原文",`<pre>${esc(x.text)}</pre>`) : ""}
      ${structured ? fold(`浏览本实验诊断图（${art.length} 个）`,diagnostics) : diagnostics}</article>`;
  })) || empty("还没有结果或图表");
}
function filters(map, key) {
  return `<div class="filters row">${join(Object.entries(map).map(([id,label])=>`<button data-filter="${key}" data-id="${id}" class="pill ${id==="all"?"selected":""}">${esc(label)}</button>`))}</div>`;
}
function obsView(r) {
  const reply = r.reply, note = reply?.note, baseObs = r.observations || [];
  const seenIds = new Set(baseObs.map(o => o.id));
  const promoted = Object.entries(reply?.items || {})
    .filter(([id]) => !seenIds.has(id))
    .map(([id, rep]) => ({id, title: rep.title || id, text: "", exps: rep.exps || [], sure: rep.sure || "", promoted: true}));
  const obs = [...baseObs, ...promoted];
  const hasFinal = obs.some(o => reply?.items[o.id]?.final_md);
  const author = m => ({claude:"Claude",gemini:"Gemini"}[m?.author] || "执笔方");
  const counts = {all:obs.length,pending:0,star:0,keep:0,drop:0};
  for (const o of obs) counts[r.picked[o.id]?.level || "pending"]++;
  const choices = {all:"全部",pending:"待挑",star:"⭐ 值得关注",keep:"📎 留档",drop:"🗑 不要"};
  for (const key of Object.keys(choices)) choices[key] += " " + counts[key];
  const toggle = hasFinal ? `<div class="seg-toggle" role="group" aria-label="发现视图">
    <button data-view="final" aria-pressed="true">完整终稿</button>
    <button data-view="audit" aria-pressed="false">展开核对过程</button></div>` : "";
  const missedCard = (r.check_missed || reply?.missed) ? fold("Codex 补漏候选与执笔方取舍",
    `<div class="columns comparison"><div><h3>Codex 补漏候选（备选）</h3>${r.check_missed ? md(r.check_missed) : empty("无补充候选")}</div>
    <div><h3>执笔方取舍</h3>${reply?.missed ? md(reply.missed) : empty("尚待执笔方评估")}</div></div>`) : "";
  return `<div class="row obs-tools">${toggle}${filters(choices,"obs")}</div>` +
    jumpList(obs, "obs") +
    (note ? section(author(reply.meta)+" · 本轮总结",md(note),"gemini") : "") +
    join(r.obs_notes.map(notice)) + (join(obs.map(o=>{
      const id = o.id, chk = r.check[id], rep = reply?.items[id], pk = r.picked[id], st = r.states?.[id];
      const ready = rep?.final_md;
      const status = o.promoted ? pill("补漏升格","codex") : st?.code==="check" ? pill("待补核对","warn") : check(chk?.mark);
      const revisionPill = o.promoted ? pill("采纳自 Codex 候选","gemini") : st?.code==="curate" && ready ?
        pill(["wrong","keep"].includes(rep.kind) ? "已按核对修正" : "已核对定稿","gemini") : judge(rep?.kind);
      const audit = `<div class="columns comparison">
        <div><h3>① 执笔方原始观察 ${pill(author(r.obs_meta),"gemini")}</h3>${o.promoted ? empty("本条由 Codex 核对补漏提出，经执笔方评估后升格为正式发现") : `<h4>${inline(o.title)}</h4>${md(o.text)}`}</div>
        <div><h3>② Codex 核对 ${status}</h3>${chk ? md(chk.text) : o.promoted && r.check_missed ? md(r.check_missed) : empty("还没核对")}</div>
        <div><h3>③ 执笔方回应 ${revisionPill}</h3>${rep?.title ? `<h4>${inline(rep.title)}</h4>` : ""}
          ${rep?md(rep.header ?? rep.text):empty("还没有回应")}</div></div>`;
      return `<article class="card observation" data-level="${esc(pk?.level||"pending")}" id="item-${id}">
        <div class="title row">${pill(id,"gemini")}<h2>${inline(rep?.title || o.title)}</h2></div>
        <div class="row">${ready ? pill(author(reply.meta)+" · "+(st?.code==="curate"?"终稿":"待核实"),"gemini") : status}${picked(pk?.level)}
        ${join((rep?.exps?.length ? rep.exps : o.exps || []).map(e=>`<a class="pill codex" href="${go(r.id,"results",e)}">看 ${esc(e)} 结果 →</a>`))}</div>
        ${st?.gaps.length?notice(st.gaps.join(" · ")):""}
        <div class="final-copy">
          ${ready ? md(rep.final_md) : `<p>${r.outdated ? "旧后台只能读取摘要，请按页顶提示重启。" : "完整终稿待补充。"}</p>${md(rep?.now)}`}
          ${tableLinks(rep?.exps?.length ? rep.exps : o.exps || [])}
          ${figures("关键证据图",rep?.figures)}
          ${rep?.sure ? `<p class="confidence"><b>把握</b>　${inline(rep.sure)}</p>` : ""}
          ${rep?.next ? `<div class="notice gemini"><b>下一步 · 最便宜的验证</b>${md(rep.next)}</div>` : ""}
        </div><details class="audit-drawer"><summary>查看初稿、Codex 核对和逐条回应</summary>${audit}</details>
        ${r.trashed || o.title.includes("回收站") ? "" : `<div class="curate row">${join(Object.entries(labels).map(([lv,label])=>
          `<button class="pill ${lv===pk?.level?"selected":""}" data-write="keep" data-level="${lv}" data-id="${id}">${icon(glyphs[lv])}${label}</button>`))}
          <input placeholder="挑选理由（可选）" value="${esc(pk?.why)}">${pk && pk.level!=="drop" ? dig(pk.id) : ""}</div>`}
      </article>`;
    })) || empty(r.nothing || "还没有观察")) + (r.obs_note ? fold("初稿总结",md(r.obs_note)) : "") + missedCard + '<div id="no-obs" hidden class="empty">没有符合条件的观察</div>';
}
const dig = id => `<button data-write="new" data-id="${esc(id)}">沿这条深挖 → 开新一轮</button>`;


function runTable(rows) {
  const max = Math.max(1,...rows.map(r=>r.minutes || 0));
  if (!rows.length) return empty("暂无运行记录");
  return `<div class="table-wrap"><table class="runs"><thead><tr><th>实验</th><th>运行名</th><th>状态</th><th>GPU</th><th>分钟</th><th>开始时间</th><th>数据集</th><th>操作</th></tr></thead><tbody>${join(rows.map(r=>{
    const status = {running:"运行中",finished:"完成",failed:"失败",ended:"已结束"}[r.status] || r.status;
    const style = {running:"running",finished:"ok",failed:"bad"}[r.status] || "";
    const path = [r.round,r.exp,r.run].map(enc).join("/");
    return `<tr data-status="${esc(r.status)}" data-exp="${esc(r.exp)}"><td><a href="${go(r.round,"runs")}">${esc(r.round+" "+r.exp)}</a></td>
      <td title="${esc(r.dir)}">${esc(r.run)}</td><td>${pill(status,style)}</td><td>${r.cuda?pill("GPU "+r.cuda):"—"}</td>
      <td class="num">${esc(r.minutes ?? "—")}${bar(100*r.minutes/max)}</td><td>${esc(r.started)}</td>
      <td>${join((r.data||[]).map(d=>pill(d)))}${r.data_warning?pill("运行时曾提示核对数据","warn"):""}</td>
      <td><button class="mini" data-log="${esc(path)}">${icon("log")}查看日志</button></td></tr>`;
  }))}</tbody></table></div>`;
}
function runsView(r) {
  const ids = [...new Set(r.runs.map(x=>x.exp))].sort();
  return section("运行记录 "+pill(r.runs.length),`<div class="row"><select id="exp" aria-label="实验"><option value="">全部实验</option>${options(ids)}</select>
    ${filters({all:"全部", running:"运行中",finished:"完成",failed:"失败",ended:"已结束"},"runs")}</div>${runTable([...r.runs].reverse())}<div id="no-runs" class="empty" hidden>没有匹配记录</div>`);
}
function showLog(path) {
  dialog("运行日志 · "+decodeURIComponent(path),`<div class="row"><span id="log-info"></span><button id="reload">${icon("refresh")}刷新</button></div><pre id="terminal">读取中…</pre>`,"log-dialog");
  const pre = $("#terminal"), button = $("#reload");
  async function load() {
    clearTimeout(logTimer);
    if (document.hidden || !pre.isConnected) return;
    await busy(button, async ()=>{
      const res = await api("run-log/"+path+"?tail=200");
      if (!pre.isConnected) return;
      const bottom = pre.scrollHeight-pre.scrollTop-pre.clientHeight < 25;
      pre.textContent = res.lines || "暂无输出";
      if (bottom) pre.scrollTop=pre.scrollHeight;
      $("#log-info").textContent = [size(res.size_bytes),res.truncated?"仅显示末尾 200 行":"完整日志",res.status==="running"?"运行中 · 每 3 秒刷新":res.status].join(" · ");
      if (res.status==="running") logTimer=setTimeout(load,3000);
    });
  }
  button.onclick=load;
  load();
}
function compute(s) {
  if (!s) return empty("暂时无法读取算力");
  const cpu=s.cpu, mem=s.memory;
  const metric = (title,value,pct) => `<div class="metric"><div class="row"><span>${title}</span><b>${esc(value)}</b></div>${bar(pct)}</div>`;
  return heading("算力与运行","最近更新  /  "+s.timestamp,`<label class="row"><input id="auto" type="checkbox" ${auto?"checked":""}>每 5 秒刷新</label>`)+
    `<div class="stack"><div class="gpus">${join(s.gpus.map(g=>section(`${icon("gpu")} GPU ${g.index} ${pill(g.idle?"空闲":g.util_pct===null?"状态未知":"忙碌",g.idle?"ok":"running")}`,
      `<small>${esc(g.name)} · ${g.temp_c??"—"} °C</small>
       ${metric("显存",(g.mem_used_mb/1024).toFixed(1)+" / "+(g.mem_total_mb/1024).toFixed(1)+" GiB",100*g.mem_used_mb/g.mem_total_mb)}
       ${metric("利用率",(g.util_pct??"—")+"%",g.util_pct)}
       ${join(g.active_runs.map(r=>`<a href="${go(r.round,"runs")}">${esc(r.round+" "+r.exp+" · "+r.run)}</a>`))}`))) || empty("GPU 信息不可用")}</div>
      <div class="columns">${section(icon("cpu")+" CPU · "+cpu.cores+" 核",join([1,5,15].map(n=>{
        const v=cpu["load_"+n+"m"]; return metric(n+" 分钟负载",v??"—",100*v/cpu.cores);
      })))}${section("内存 · "+mem.total_gb+" GiB",mem.total_gb?metric("已用",mem.used_gb+" GiB",mem.used_pct)+metric("可用",mem.available_gb+" GiB",100-mem.used_pct):empty("内存信息不可用"))}</div>
      ${section("运行中 "+pill(s.active_runs.length,"live"),runTable(s.active_runs))}
      ${section("最近结束",runTable(s.recent_runs))}</div>`;
}
const verdicts = d => join(Object.entries(d.verdicts).map(([task,v])=>pill(task+" · "+(v.ok?"适合":"不适合"),v.ok?"ok":"bad")));
let dictionary = null;
function referencePanel(slug) {
  const v = dictionary?.[slug];
  if (!v) return "";
  const seg = v.segmentation;
  const labels = v.classes.map(r=>`<tr><td>${esc(r.code)} ${esc(r.alias)}</td><td>${esc(r.meaning)}</td><td>${esc(r.n ?? "—")}</td></tr>`);
  const attrs = Object.entries(v.attributes).map(([key,a])=>`<p><b>${esc(a.meaning)} · ${esc(key)}</b>　${esc(Object.entries(a.values).map(([k,n])=>k+" × "+n).join("，"))}</p>`);
  return section("取景与标注核对",`<p><b>${esc(v.specimen)} · ${esc(v.field)}</b></p>
    <p>${esc(v.annotations)} ${esc(v.summary)}</p><p>${esc(v.geometry)}</p>
    ${seg?`<h3>${esc(seg.kind)} · ${esc(seg.targets)}</h3><p>${esc(seg.encoding)} ${esc(seg.relationship)}</p><p>${esc(seg.coverage)} ${esc(seg.evidence)}</p>`:""}
    <p><b>发布任务</b>　${esc(v.task)}</p>${md(v.usage || "")}
    <p><b>同源与限制</b>　${esc(v.relations)}${esc(v.guard)}</p>
    ${labels.length?`<details><summary>类别与计数（${esc(v.label_unit)}）</summary><table><thead><tr><th>原码</th><th>通用释义</th><th>数量</th></tr></thead><tbody>${join(labels)}</tbody></table></details>`:""}
    ${attrs.length?`<details><summary>属性与原值</summary>${join(attrs)}</details>`:""}
    <p>${join(v.source.filter(u=>/^https?:\/\//.test(u)).map((u,i)=>`<a target="_blank" rel="noreferrer" href="${esc(u)}">来源 ${i+1}</a>　`))}</p>`);
}
function dataList() {
  return heading("数据集","本地资料  /  "+overview.datasets.length+" 个数据集",atlas?'<a class="primary mini" href="#/atlas">两轮实验数据核对 →</a>':"")+
    `<div class="row">${dictionary?'<a class="mini" download="Hematology_reference.md" href="/api/hematology.md">下载中文手册</a><a class="mini" download="Hematology_reference.json" href="/api/hematology.json">下载 JSON 字典</a>':""}</div>
    <div class="row search"><label>${icon("search")}<input type="search" id="query" placeholder="搜索名称、标本、取景或标签"></label>
    ${filters({all:"全部",...(atlas?{used:"两轮用过"}:{}),...(dictionary?{instance:"实例",semantic:"语义",polygon:"对象轮廓",rbc:"红细胞像素",platelet:"血小板像素"}:{}),done:"已有判断",pending:"待判断",samples:"有样图"},"data")}</div>
    <div class="datasets">${join(overview.datasets.map((d,i)=>`<a class="card dataset" data-index="${i}" href="#/data/${enc(d.slug)}">
    <div class="preview-strip">${join(d.samples.slice(0,3).map(s=>`<img loading="lazy" src="${sampleURL(d,s)}" alt="${esc(s)}">`)) || empty("暂无样图")}</div>
    <h2>${esc(d.name)} ${atlasKeys(d.slug).length?pill("已使用","codex"):""}</h2>
    ${dictionary?.[d.slug]?.segmentation?pill(dictionary[d.slug].segmentation.kind):""}
    <p>${esc(d.one)}</p><div class="row">${verdicts(d) || pill("待判断")}<small>${d.samples.length} 张样图</small></div></a>`))}</div>
    <div class="empty" id="no-data" hidden>没有匹配的数据集</div>`;
}
function detail(d) {
  const tasks = join(Object.entries(d.verdicts).map(([task,v])=>`<div class="entry">${pill(task+" · "+(v.ok?"适合":"不适合"),v.ok?"ok":"bad")} ${esc(v.why)}
    <button class="mini" data-edit="${esc(task)}">修改</button><small>${esc(v.at)}</small></div>`));
  return '<a href="#/data">← 全部数据集</a>'+heading(d.name,d.slug)+`<div class="stack">${atlasEntry(d.slug)}<div class="columns">
    ${section("研究员判断",tasks + `<div class="stack verdict"><input id="task" placeholder="任务，如分割">
      <div class="row"><label><input type="radio" name="ok" value="1" checked>适合</label><label><input type="radio" name="ok" value="0">不适合</label></div>
      <textarea id="why" placeholder="判断依据"></textarea><button class="primary" data-write="verdict">保存判断</button></div>`)}
    ${section("带标注样图 "+pill(d.samples.length),`<div class="gallery samples">${join(d.samples.map(s=>thumbnail(sampleURL(d,s),s))) || empty("还没有本地样图")}</div>`)}
    </div>${referencePanel(d.slug)}${section("数据集笔记",md(d.body))}</div>`;
}
function otherViews() {
  const o = overview;
  if (route==="lines") return heading("线索库","研究员精选")+'<div class="stack">'+join(["star","keep"].map(lv=>
    section(icon(glyphs[lv])+" "+labels[lv],join(o.lines.filter(l=>l.level===lv).map(l=>`<div class="entry">
      <a href="${go(l.round,"obs",l.obs)}">${esc(l.id+" · "+l.round+" "+l.obs)}</a> ${inline(l.title,l.round)} ${check(l.check)}
      <p>${esc(l.why)}</p>${l.note?notice(l.note):""}<small>research/leads/${esc(l.id)}.md</small> ${dig(l.id)}</div>`))||empty("暂无"))))+"</div>";
  if (route==="trash") return heading("回收站","原始运行输出仍保存在服务器") + section("已移入的轮次和实验",join(o.trash.map(t=>
    `<div class="entry"><b>${esc(t.id)}</b> ${esc(t.why)} · ${esc(t.at)} ${t.kind==="round"?`<a href="#/round/${enc(t.id)}">查看</a> <button data-write="restore" data-id="${esc(t.id)}">恢复</button>`:""}</div>`))||empty("回收站为空"));
  return heading("每一轮","研究历程  /  "+o.rounds.length+" 轮")+'<div class="stack">'+(join(o.rounds.map(r=>
    `<a class="card" href="#/round/${enc(r.id)}"><div class="row">${pill(r.id,"gemini")}<h2>${esc(r.title)}</h2><small>${esc(r.at)}</small></div>
      <div class="row">${join(r.actions.map(a=>pill(a.label,a.who)))}</div></a>`))||empty("还没有轮次"))+"</div>";
}
function applyFilter() {
  const value = $(".filters .selected")?.dataset.id || "all";
  let count = 0;
  function visible(el,match) { el.hidden = !match; if (match) count++; }
  if (route==="data" && !dataset) {
    const q=$("#query").value.toLowerCase().trim();
    $$(".dataset").forEach(el=>{
      const d=overview.datasets[el.dataset.index], done=Object.keys(d.verdicts).length>0;
      const v=dictionary?.[d.slug], tags=v?.pixel_filters || [];
      visible(el,[d.name,d.slug,d.one,...atlasKeys(d.slug),v?.specimen,v?.field,v?.task,v?.segmentation?.targets,
        v?.classes.map(r=>[r.code,r.alias,r.meaning].join(" ")).join(" ")].join(" ").toLowerCase().includes(q) &&
        (tags.includes(value) || ({all:true,used:atlasKeys(d.slug).length>0,done,pending:!done,samples:d.samples.length>0})[value]));
    });
    $("#no-data").hidden=!!count;
  } else if (tab==="obs") {
    $$(".observation").forEach(el=>visible(el,value==="all"||el.dataset.level===value));
    $$(".jump-list a").forEach(el=>el.hidden=!!document.getElementById("item-"+el.textContent)?.hidden);
    $("#no-obs").hidden=!!count||!round.observations?.length;
  } else if (tab==="runs") {
    const exp=$("#exp").value;
    $$(".runs tr[data-status]").forEach(el=>visible(el,(!exp||el.dataset.exp===exp)&&(value==="all"||el.dataset.status===value)));
    $("#no-runs").hidden=!!count||!round.runs.length;
  }
}


// Serialize writes and keep edits bound to the version the researcher actually saw.
let writing=false;
const draftHashes = new Map();
async function write(button, path, body) {
  if (writing || !requireAuth()) return;
  writing=true;
  await busy(button,async()=>{
    let result;
    try { result=await api(path,body); }
    catch (err) {
      if (err.status===403) {
        logout();
        if (modal.open) modal.close();
        $("#password").focus();
      }
      throw err;
    }
    if (modal.open) modal.close();
    if (path==="approve" || path==="trash"&&!body.exp) drafts.delete(body.round);
    toast(path==="new"?"已开 "+result.round:"已保存");
    if (path==="new") location.hash="#/round/"+result.round;
    else if (path==="trash" && !body.exp) location.hash="#/trash";
    else await refresh(true);
  });
  writing=false;
}
function request(button) {
  if (!requireAuth() || writing) return;
  const {write:path,id,level}=button.dataset;
  const rid=round?.id;
  if (path==="new" || path==="trash") {
    const fresh=path==="new";
    dialog(fresh ? (id?"沿 "+id+" 深挖":"开新一轮") : "将 "+(id||rid)+" 放进回收站",
      `<form id="entry"><p>${fresh?"用一句话写下你想弄清什么，原话会写入新一轮。":"原始输出保留，助手以后不再参考这些结果和线索。"}</p>
      <textarea autofocus placeholder="${fresh?"研究原话":"写下原因（可选）"}"></textarea>
      <div class="row end"><small>Enter 确认 · Shift + Enter 换行</small><button type="button" data-close>取消</button>
      <button type="submit" class="${fresh?"primary":"danger"}">${fresh?"开新一轮":"放进回收站"}</button></div></form>`);
    const form=$("#entry");
    form.onkeydown=e=>{
      if (e.target.tagName==="TEXTAREA" && e.key==="Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault(); form.requestSubmit();
      }
    };
    form.onsubmit=e=>{
      e.preventDefault();
      const text=$("textarea",form).value;
      if (fresh && !text.trim()) return toast("先写下你的原话");
      write($("[type=submit]",form),path,fresh?{words:text,from:id||""}:{round:rid,exp:id,why:text});
    };
    return;
  }
  let body={round:rid};
  if (path==="approve") {
    const decisions=drafts.get(rid);
    if (!decisions) return;
    const missing=Object.keys(decisions).find(k=>!decisions[k][0]);
    if (missing) return toast("请先为 "+missing+" 选择决定");
    Object.assign(body,{decisions,displayed:draftHashes.get(rid) || round.displayed});
  } else if (path==="pick") Object.assign(body,{choice:id,note:$("#picknote").value});
  else if (path==="keep") Object.assign(body,{obs:id,level,why:$("input",button.parentElement).value});
  else if (path==="restore") body.round=id||rid;
  else if (path==="answer") {
    const answer=$("textarea",button.parentElement).value;
    if (!answer.trim()) return toast("请先写下回答");
    Object.assign(body,{exp:id,answer});
  } else if (path==="verdict") {
    if (!$("#task").value.trim()) return toast("请填写任务名");
    body={slug:dataset.slug,task:$("#task").value.trim(),ok:$("[name=ok]:checked").value==="1",why:$("#why").value};
  }
  write(button,path,body);
}
document.addEventListener("click",e=>{
  if (e.target.closest(".decide label") && !requireAuth()) { e.preventDefault(); return; }
  const b=e.target.closest("button,a");
  if (!b) return;
  if (b.hasAttribute("data-scan")) {
    const snapshot = round;
    busy(b,async()=>{
      const data = await api("diagnostics/"+enc(snapshot.id));
      if (round !== snapshot || !b.isConnected) return;
      round.artifacts = data;
      round.scanned = true;
      const area = b.closest(".stack");
      const edits = $$("textarea",area).map(t=>t.value);
      area.innerHTML = resultsView(round);
      $$("textarea",area).forEach((t,i)=>t.value=edits[i]||"");
      restoreReading();
      toast("已加载 "+Object.values(data).flat().length+" 个诊断文件");
    });
  } else if (b.dataset.table) {
    const t = resultTables(Object.keys(round.results)).find(t=>t.key===b.dataset.table);
    if (!t) return toast("没有对应表格，请检查 results.md 中的表号");
    dialog(t.title,md(t.text),"table-dialog");
  } else if (b.hasAttribute("data-media")) { e.preventDefault(); lightbox(b); }
  else if (b.hasAttribute("data-copy")) copy($("code",b.parentElement).textContent);
  else if (b.dataset.write) request(b);
  else if (b.dataset.log) showLog(b.dataset.log);
  else if (b.dataset.edit) {
    const task=b.dataset.edit, v=dataset.verdicts[task];
    $("#task").value=task; $("#why").value=v.why;
    $(`[name=ok][value="${v.ok?1:0}"]`).checked=true;
    $("#task").focus();
  } else if (b.dataset.view) {
    const audit = b.dataset.view === "audit";
    $$(".seg-toggle button").forEach(el=>el.setAttribute("aria-pressed",String(el===b)));
    $$(".final-copy").forEach(el=>el.hidden=audit);
    $$(".audit-drawer").forEach(el=>{
      el.open = audit;
      $("summary",el).hidden = audit;
    });
  } else if (b.dataset.filter) {
    $(".selected",b.parentElement).classList.remove("selected");
    b.classList.add("selected");
    applyFilter();
  }
});
main.oninput=e=>{
  if (e.target.closest(".decide")) {
    if (!drafts.has(round.id)) draftHashes.set(round.id,round.displayed);
    changed();
  }
  if (e.target.id==="query") applyFilter();
};
main.onchange=e=>{
  const el=e.target;
  if (el.dataset.art) {
    el.parentElement.nextElementSibling.innerHTML=diagnosticStrip(el.dataset.art,el.value);
    watchPDF();
  } else if (el.id==="exp") applyFilter();
  else if (el.id==="auto") { auto=el.checked; schedule(); }
};
function schedule() {
  clearTimeout(timer);
  if (overview?.dashboard_version !== 2 || document.hidden || route==="compute" && !auto) return;
  const rev=revision;
  timer=setTimeout(async()=>{
    try {
      const s=await api("system");
      if (rev!==revision || document.hidden || route==="compute" && !auto) return;
      system=s;
      navigation();
      if (route==="compute") main.innerHTML=compute(s);
      else if (route==="") main.innerHTML=home();
    } catch (err) { toast(err.message); }
    finally { if (rev===revision) schedule(); }
  },route==="compute"?5000:30000);
}
document.addEventListener("visibilitychange",()=>{
  clearTimeout(logTimer);
  if (!document.hidden) $("#reload")?.click();
  schedule();
});
const loadNotes = createNotebook(main,dialog,toast);
function restoreReading() {
  const tabs = $(".tabs"), active = $(".tabs .on");
  if (active) tabs.scrollLeft = active.offsetLeft - 16;
  loadNotes(round ? round.id+"/"+tab : dataset ? "data/"+dataset.slug : route==="lines" ? "lines" : null);
  watchPDF();
}
async function refresh(preserve=false) {
  const rev=++revision;
  clearTimeout(timer);
  const [path,search]=(location.hash || "#/").slice(2).split("?");
  const [name,id]=path.split("/");
  const params=new URLSearchParams(search);
  const audit=preserve && $('[data-view="audit"][aria-pressed="true"]');
  const filter=preserve && $(".filters .selected")?.dataset.id;
  // A tab change uses the exact snapshot and card hashes already on screen.
  if (!preserve && round && name==="round" && id===round.id) {
    if (modal.open) modal.close();
    try { main.innerHTML=workspace(round,params); }
    catch (err) { main.innerHTML=notice("无法显示此页 · "+err.message); schedule(); return; }
    savebar();
    restoreReading();
    const focus=document.getElementById("item-"+params.get("focus"));
    (focus || $(".tabs"))?.scrollIntoView({block:"start"});
    schedule();
    return;
  }
  if (!preserve) {
    if (modal.open) modal.close();
    window.scrollTo(0,0);
    main.innerHTML=empty("正在读取…");
    $("#savebar").hidden=true;
  }
  try {
    const arg=id ? enc(decodeURIComponent(id)) : "";
    const more = arg && name==="round" ? api("round/"+arg+"?reading=1") : arg && name==="data" ? api("dataset/"+arg) : null;
    const [o,s,data,reference,snapshot]=await Promise.all([api("overview"),api("system").catch(()=>null),more,
      name==="data"?api("hematology.json").catch(()=>null):null,
      atlas || fetch("/static/atlas.json").then(r=>r.ok?r.json():null).catch(()=>null)]);
    if (rev!==revision) return;
    const outdated = o.dashboard_version !== 2;
    $("#restart").hidden = !outdated;
    if (outdated) {
      $("#restart").innerHTML = "页面已更新，后台仍是旧版。完整终稿、图表和保存功能需要重启。请在原终端按 Ctrl+C，运行 <code>./bin/lab dash --port " +
        (Number(location.port) || 8765) + "</code>，再打开新打印的完整链接。";
      if (name === "round" && data) {
        data.charts ??= [];
        data.artifacts ??= {};
        // Old servers return raw Markdown and the one-line response only.
        data.outdated = true;
      }
    }
    atlas=snapshot && ["R001","R002"].every(id=>o.rounds.some(r=>r.id===id)) &&
      Object.values(snapshot.sets).every(v=>o.datasets.some(d=>d.slug===v.slug)) ? snapshot : null;
    overview=o; system=s; route=name; tab=null;
    dictionary=reference?.datasets || null;
    dataset=name==="data"?data:null;
    round=name==="round"?data:null;
    navigation();
    permission();
    validate(token);
    if (round && drafts.has(round.id)) {
      const hashes=draftHashes.get(round.id);
      if (Object.keys(drafts.get(round.id)).some(k=>hashes[k]!==round.displayed?.[k])) {
        drafts.delete(round.id);
        toast("方案有更新，旧决定已失效，请重新核对");
      }
    }
    main.innerHTML=round ? workspace(round,params) : route==="data" ? dataset?detail(dataset):dataList() :
      route==="atlas" ? atlasView(params) : route==="compute" ? compute(s) : route ? otherViews() : home();
    if (audit) $('[data-view="audit"]')?.click();
    if (filter) $$("[data-filter]").find(b=>b.dataset.id===filter)?.click();
    savebar();
    restoreReading();
    if (!preserve && params.has("focus")) document.getElementById("item-"+params.get("focus"))?.scrollIntoView();
    schedule();
  } catch (err) {
    if (rev===revision) main.innerHTML=notice("读取失败 · "+err.message);
  }
}
$("#refresh").onclick=()=>busy($("#refresh"),()=>refresh(true));
window.addEventListener("hashchange",()=>refresh());
refresh();
