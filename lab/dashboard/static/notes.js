"use strict";

// A note stores plain text and its context. Never persist HTML or edit source Markdown.
function createNotebook(main, dialog, toast) {
  const toolbar = document.getElementById("pens"), open = document.getElementById("notes");
  const styles = {bold:"加粗", red:"红字", blue:"蓝字", wave:"波浪线", yellow:"荧光黄", mint:"荧光绿"};
  let key, notes = [], selected, history = [];
  const rootOf = n => {
    const root = n.id ? document.getElementById(n.id) : main;
    if (n.section === "final") return root?.querySelector(".final-copy");
    if (n.section === "audit") return root?.querySelector(".audit-drawer");
    return root;
  };
  const containerOf = node => (node.nodeType===Node.ELEMENT_NODE ? node : node.parentElement)
    ?.closest(".final-copy,.audit-drawer,article[id]") || main;
  const count = () => { open.textContent = "笔记" + (notes.length ? " · " + notes.length : ""); };
  const read = () => {
    try {
      const rows = JSON.parse(localStorage.getItem(key) || "[]");
      return rows.filter(n => n && typeof n.quote === "string" && n.quote && Object.hasOwn(styles,n.style));
    } catch { return []; }
  };
  function locate(n, text) {
    const matches = start => text.slice(start,start+n.quote.length) === n.quote &&
      text.slice(0,start).endsWith(n.before) && text.slice(start+n.quote.length).startsWith(n.after);
    if (matches(n.start)) return n.start;
    // Move only when the surrounding words or a unique long quote identify the passage.
    let found = -1, hits = 0;
    for (let i=text.indexOf(n.quote); i>=0; i=text.indexOf(n.quote,i+1)) {
      if (matches(i)) return i;
      hits++;
      found = i;
    }
    return hits === 1 && n.quote.length >= 8 ? found : -1;
  }
  function paint() {
    for (const span of main.querySelectorAll("span[data-note]")) span.replaceWith(...span.childNodes);
    main.normalize();
    notes.forEach((n,i) => {
      const root = rootOf(n);
      if (!root || !main.contains(root)) return;
      const start = locate(n,root.textContent), end = start+n.quote.length;
      if (start < 0) return;
      const nodes = document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
      let offset = 0;
      const parts = [];
      for (let node; offset<end && (node=nodes.nextNode());) {
        const next = offset+node.length;
        if (next>start && node.length && !node.parentElement.closest("button,select,textarea,svg,script"))
          parts.push([node,Math.max(0,start-offset),Math.min(node.length,end-offset)]);
        offset = next;
      }
      for (let [node,from,to] of parts) {
        if (to<node.length) node.splitText(to);
        if (from) node = node.splitText(from);
        const span = document.createElement("span");
        span.dataset.note = i;
        span.className = "pen-"+n.style;
        node.replaceWith(span);
        span.append(node);
      }
    });
    count();
  }
  function reset() {
    selected = null;
    toolbar.hidden = true;
  }
  function load(page) {
    reset();
    open.hidden = !page;
    const next = page && "lab-notes:v1:"+page;
    if (next !== key) history = [];
    key = next;
    notes = key ? read() : [];
    if (notes.length) paint();
    else count();
  }
  function save(rows, undo=false) {
    try { localStorage.setItem(key, JSON.stringify(rows)); }
    catch { toast("笔记保存失败，请检查浏览器存储权限和剩余空间"); return false; }
    if (undo) history.pop();
    else {
      history.push(notes);
      if (history.length>40) history.shift();
    }
    notes = rows;
    paint();
    return true;
  }
  window.addEventListener("storage", e=>{
    if (key && e.key===key) { history=[]; reset(); notes=read(); paint(); }
  });
  function selection() {
    const sel = getSelection();
    if (!key || !sel.rangeCount || sel.isCollapsed || document.querySelector("dialog[open]")) return null;
    const range = sel.getRangeAt(0);
    if (!main.contains(range.commonAncestorContainer)) return null;
    const root = containerOf(range.startContainer);
    if (root !== containerOf(range.endContainer) || !root.contains(range.endContainer)) return null;
    const quote = range.toString();
    if (!quote.trim()) return null;
    const preceding = document.createRange();
    preceding.selectNodeContents(root);
    preceding.setEnd(range.startContainer,range.startOffset);
    const start = preceding.toString().length, end = start+quote.length, text = root.textContent;
    const section = root.matches(".final-copy") ? "final" : root.matches(".audit-drawer") ? "audit" : "";
    return {id:root.closest("article[id]")?.id || "",section,quote,start,before:text.slice(Math.max(0,start-24),start),after:text.slice(end,end+24)};
  }
  document.addEventListener("selectionchange",()=>{
    const s = selection();
    if (!s) return reset();
    selected = s;
    toolbar.hidden = false;
    toolbar.style.top = getSelection().getRangeAt(0).getBoundingClientRect().bottom > innerHeight-115 ?
      "calc(var(--top) + 6px)" : "";
  });
  toolbar.onmousedown = e=>e.preventDefault();
  toolbar.onclick = e=>{
    const style = e.target.closest("button")?.dataset.pen;
    if (!style || !selected) return;
    const text = rootOf(selected).textContent;
    const same = n=>n.id===selected.id && (n.section || "")===selected.section && n.quote===selected.quote && locate(n,text)===selected.start;
    const family = s=>({red:"color",blue:"color",yellow:"highlight",mint:"highlight"}[s] || s);
    const rows = notes.filter(n=>!same(n) || (style!=="erase" && family(n.style)!==family(style)));
    if (style!=="erase" && !notes.some(n=>same(n) && n.style===style)) rows.push({...selected,style});
    if (save(rows)) {
      getSelection().removeAllRanges();
      reset();
      toast("笔记已保存到本机浏览器");
    }
  };
  function review() {
    reset();
    dialog("本页笔记", '<p>选中正文或表格文字即可标记。笔记仅保存在此浏览器的当前网址，清除站点数据会删除笔记。</p><div id="clippings"></div><button id="undo-note">撤销上次操作</button>');
    const undo = document.getElementById("undo-note");
    undo.disabled = !history.length;
    undo.onclick = ()=>{ if (save(history.at(-1),true)) review(); };
    notes.forEach((n,i)=>{
      const item = document.createElement("div"), jump = document.createElement("button"), remove = document.createElement("button");
      item.className = "row entry";
      const span = main.querySelector('[data-note="'+i+'"]');
      jump.textContent = [n.id.replace("item-",""),styles[n.style],n.quote,span?"":"原文已变更"].filter(Boolean).join(" · ");
      jump.disabled = !span;
      jump.onclick = ()=>{
        document.getElementById("modal").close();
        if (span.closest(".observation[hidden]")) main.querySelector('[data-filter="obs"][data-id="all"]')?.click();
        if (span.closest(".final-copy[hidden]")) main.querySelector('[data-view="final"]')?.click();
        for (let el=span;el;el=el.parentElement) if (el.tagName==="DETAILS") el.open=true;
        span.scrollIntoView({block:"center",inline:"nearest"});
        span.animate([{outline:"2px solid var(--violet)"},{outline:"2px solid transparent"}],1600);
      };
      remove.textContent = "删除";
      remove.onclick = ()=>{ if (save(notes.filter((_,j)=>j!==i))) review(); };
      item.append(jump,remove);
      document.getElementById("clippings").prepend(item);
    });
  }
  open.onclick = review;
  return load;
}
