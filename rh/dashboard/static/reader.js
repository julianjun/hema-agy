"use strict";
/* Reader-facing components. Only derived views are edited. The ledger holds the evidence. */
let shownExperiments = [];
const charts = new Map();
const displayTitle = e => e.human?.display?.title || e.title || e.id;
const dateLabel = e => (e.ended || e.created || e.at || "").slice(0,10).replaceAll("-", ".");
const button = (label, onclick, classes="btn", attrs={}) => h("button",{type:"button",class:classes,onclick,...attrs},label);
const marker = (label, extra="") => h("span",{class:"eyebrow "+extra},label);

function briefText(text,classes="abstract",limit=150){
  if(!text)return null;
  if(text.length<=limit&&text.split("\n").length<=4)return h("p",{class:classes},text);
  const preview=text.slice(0,limit).split("\n").slice(0,4).join("\n").trimEnd();
  const line=h("p",{class:classes},preview+"…");
  const toggle=button("展开全文",()=>{
    const show=toggle.getAttribute("aria-expanded")!=="true";
    line.textContent=show?text:preview+"…";
    toggle.textContent=show?"收起":"展开全文";
    toggle.setAttribute("aria-expanded",String(show));
  },"link",{"aria-expanded":"false"});
  return h("div",{class:"long-summary"},line,toggle);
}

function planBasis(plan){
  const review=plan?.review;
  if(!review)return null;
  const entries=[["如何分析",review.analysis],["判断和停止条件",review.criteria],["可能的反例与限制",review.challenge]];
  return h("details",{class:"reveal plan-basis"},
    h("summary",{},"判断标准与依据"),
    entries.map(([k,v])=>h("div",{},marker(k,"teal"),h("div",{},v))),
    h("ul",{},(review.sources||[]).map(r=>h("li",{},h("strong",{},r.label),"　",r.use))));
}

function resultChart(exp) {
  const d=exp.human?.display || {};
  if(!d.rows?.length) return null;
  const panel=h("div",{class:"chart-box"});
  const key=exp.id;
  const state=charts.get(key) || {index:0,table:false};
  if(state.index>=d.columns.length) state.index=0;
  charts.set(key,state);
  const percent=["%","百分点"].includes(d.unit);
  const formatter=new Intl.NumberFormat("zh-CN",{minimumFractionDigits:percent?2:0,maximumFractionDigits:percent?2:3});
  const number=v=>v==null?"—":formatter.format(v);
  function draw() {
    const view = h("div",{class:"chart-view","aria-live":"polite"});
    const tabs=d.columns.map((col,i)=>button(col,()=>{
      state.index=i; state.table=false; draw(); panel.querySelectorAll(".dataset")[i].focus();
    },"dataset",{"aria-pressed":String(!state.table&&i===state.index)}));
    const toggle=button(state.table?"返回图形":"完整表格",()=>{
      state.table=!state.table; draw();panel.querySelector(".view-toggle").focus();
    },"link view-toggle");
    put(panel,h("div",{class:"chart-bar"},h("strong",{},d.label||"实测结果"),
      d.unit?h("span",{class:"muted small"},"（"+d.unit+"）"):null,toggle),
      !state.table && d.columns.length>1?h("div",{class:"datasets"},tabs):null,view);
    if(state.table){
      view.append(h("div",{class:"scroll"},h("table",{class:"score-table"},
        h("thead",{},h("tr",{},h("th",{},"对照"),d.columns.map(x=>h("th",{class:"num"},x)))),
        h("tbody",{},d.rows.map(([name,...values])=>h("tr",{},h("th",{scope:"row"},name),values.map(v=>h("td",{class:"num"},number(v)))))))));
      return;
    }
    const all=d.rows.flatMap(r=>r.slice(1)).filter(Number.isFinite);
    const min=Math.min(0,...all),max=Math.max(0,...all);
    const lim=d.unit==="%" && min>=0 && max<=100?100:max;
    const span=lim-min || 1,zero=-min/span*100;
    view.append(h("div",{class:"bars",role:"group","aria-label":d.columns[state.index]},d.rows.map((r,i)=>{
      const v=r[1+state.index],w=v==null?0:Math.abs(v)*100/span;
      const start=v<0?zero-w:zero;
      return h("div",{class:"bar-line"},
        h("span",{class:"axis-name"},r[0]),
        h("div",{class:"bar-track","aria-hidden":"true"},
          h("span",{class:"bar-fill color-"+i%5,style:"left:"+start+"%;width:"+w+"%"}),
          min<0?h("span",{class:"zero-line",style:"left:"+zero+"%"}):null),
        h("strong",{class:"bar-value"},number(v)));
    })));
  }
  draw();
  return panel;
}

function digestContent(hv){
  const entries = [["研究问题",hv.why_human],["如何比较",hv.how_brief]];
  if(hv.guardrails?.length) entries.push(["关键条件",h("ul",{},hv.guardrails.slice(0,4).map(g=>h("li",{},g)))]);
  if(hv.takeaway) entries.push(["主要结果",hv.takeaway]);
  if(!entries.some(x=>x[1])) return null;
  return h("div",{class:"digest-content"},entries.filter(x=>x[1]).map(([k,v])=>
    h("div",{},h("strong",{},k),h("div",{},v))));
}

function compactAction(a, labels){
  const priority=a.kind==="approval"||a.kind==="decision";
  return h("details",{class:"todo-line"+(priority?" urgent":"")},
    h("summary",{},marker(labels[a.kind]||a.kind),h("span",{class:"short-title"},a.title)),
    attnRow(a,labels),
    WRITABLE && (a.kind==="review"||a.kind==="courier"||a.kind==="ingest")?
      button("移入回收站",()=>confirmItems([a],"records","archive"),"link remove"):null);
}

function compactNote(n){
  return h("details",{class:"todo-line"},h("summary",{},marker(n.pinned?"置顶":"待办"),h("span",{class:"short-title"},n.text)),noteView(n));
}

function drawHome(s){
  const box=$("#feature"), e=s.featured;
  if(e){
    const d=e.human.display||{};
    put(box,h("div",{class:"row feature-meta"},marker(d.priority==="main"?"主要结果":"实验结果","teal"),
        h("span",{class:"small muted"},dateLabel(e)),h("span",{class:"id push"},e.id)),
      h("h2",{class:"result-title"},displayTitle(e)),
      briefText(e.human.takeaway),
      resultChart(e), renderVisualGallery(e.dir||"",e.human.figures?.slice(0,2),[],[]),
      d.caption?h("p",{class:"small muted chart-caption"},d.caption):null,
      h("div",{class:"card-links"},
        button("实验详情",()=>navigate("exps",e.id),"link strong-link"),
        d.report?h("a",{href:"/reports/"+e.id,target:"_blank",rel:"noopener noreferrer"},"交互报告 ↗"):null,
        WRITABLE?button("编辑摘要",()=>editDigest(e),"link push"):null,
        WRITABLE?button("移入回收站",()=>confirmItems([e],"experiments","archive"),"link remove"):null));
  } else {
    put(box,marker("研究记录","teal"), h("h2",{class:"result-title"},"暂无研究结果"),
      h("p",{class:"muted"},"已完成的实验会在这里显示主要结论和对照图表。"),
      button("查看实验",()=>selectTab("exps")));
  }
  const feed=$("#recent-exps"), entries=s.recent_exps||[];
  feed.parentElement.hidden=!entries.length;
  put(feed,entries.map(x=>h("article",{class:"result-row"},
    button([h("span",{class:"result-name"},displayTitle(x)),h("span",{class:"id"},x.id)],()=>navigate("exps",x.id),"open-row"),
    briefText(x.human.takeaway,"short-result",110),
    h("div",{class:"row small muted"}, dateLabel(x),x.n_notes?" · "+x.n_notes+" 条批注":null,
      WRITABLE?button("编辑摘要",()=>editDigest(x),"link push"):null,
      WRITABLE?button("移入回收站",()=>confirmItems([x],"experiments","archive"),"link remove"):null)
  )));
}

function readerActions(r) {
  if (!WRITABLE) return null;
  return h("div",{class:"row reader-tools"},
    button("编辑摘要",()=>editDigest(r),"link"),
    button("关联派活",()=>openDispatchModal(r.id),"link"),
    r.status!=="running"?button("移入回收站",()=>confirmItems([r],"experiments","archive"),"link remove"):null);
}

function renderExpCard(r, byId, scope, baseId) {
  const v=r.human||{}, d=v.display||{};
  const notes=r.human_notes||[];
  const primary=r.status==="succeeded" && v.takeaway;
  const ref=baseId && baseId!==r.id?byId[baseId]:null;
  const values=scope?Object.keys(r.metrics?.slices?.[scope]||{}):v.headline_metrics||[];
  const changes=values.filter(k=>metricOf(r,scope,k)!=null && (!ref || metricOf(ref,scope,k)!=null));
  return h("article",{class:"exp-card"+(openExp._id===r.id?" selected":""),"data-card-id":r.id},
    h("div",{class:"exp-head"},marker(r.id,"teal"),h("span",{class:"small muted"},dateLabel(r)),
      !primary?pill(r.status):null, v.personal?marker("已编辑"):null,
      v.task?button("关联 "+v.task,()=>jump(v.task),"link push"):null),
    h("h3",{class:"result-name"},displayTitle(r)),
    briefText(v.takeaway),
    (scope||ref)&&changes.length?h("div",{class:"small muted"},
      (scope?scope+" · ":"")+(ref?"与 "+ref.id+" 的差值  ":""),changes.slice(0,4).map(k=>
        k+"  "+fmt(metricOf(r,scope,k)-(ref?metricOf(ref,scope,k):0))).join(" · ")):null,
    d.rows?.length?h("details",{class:"reveal"}, h("summary",{},"查看"+(d.label||"对照图表")),resultChart(r),
      d.caption?h("p",{class:"small muted"},d.caption):null):null,
    renderVisualGallery(r.dir, v.figures?.slice(0,3),v.badcases?.slice(0,2),v.tables?.slice(0,2)),
    (v.why_human||v.how_brief||v.guardrails?.length)?h("details",{class:"reveal"},h("summary",{},"问题、做法与关键条件"),
      digestContent({...v,takeaway:""})):null,
    (notes.length||WRITABLE)?h("details",{class:"reveal"},h("summary",{},notes.length?"批注 · "+notes.length:"写批注"),
      renderInlineExpNotes(r.id,notes,loadExps)):null,
    h("div",{class:"card-links"},button("实验详情",()=>openExp(r.id),"link strong-link"),
      d.report?h("a",{href:"/reports/"+r.id,target:"_blank",rel:"noopener noreferrer"},"交互报告 ↗"):null,
      readerActions(r)));
}

function readableTable(rows){
  put($("#exp-table thead"),h("tr",{},["实验","主要结果","批注"].map(x=>h("th",{},x))));
  put($("#exp-table tbody"),rows.map(r=>h("tr",{"data-id":r.id},
    h("td",{},button(displayTitle(r),()=>openExp(r.id),"link"),h("div",{class:"id"},r.id)),
    h("td",{},r.human?.takeaway||pill(r.status)),
    h("td",{class:"num"},r.human_notes?.length||"—"))));
}

function drawDays(milestones){
  const q=$("#mile-search").value.trim().toLowerCase(),kind=$("#mile-kind").value;
  const days=new Map();
  for(const m of milestones){
    if((kind && m.kind!==kind)||(q && !JSON.stringify(m).toLowerCase().includes(q)))continue;
    const key=m.at.slice(0,10);
    if(!days.has(key)) days.set(key,[]);
    days.get(key).push(m);
  }
  $("#mile-hint").textContent=days.size+" 个研究日 · 按日期展开";
  const box=$("#milestones");put(box);
  const earlier=$("#earlier");
  earlier.hidden=MILESTONES.total<=milestones.length;
  earlier.textContent="加载更早的记录（还剩 "+(MILESTONES.total-milestones.length)+" 条）";
  earlier.onclick=()=>loadJournal(MILESTONES.total);
  for(const [day,items] of days) {
    const group=h("details",{class:"day-group",open:!!q||!box.childElementCount},
      h("summary",{},day,h("span",{class:"count"},items.length)));
    for(const m of items) {
      const action=m.kind==="exp"?()=>navigate("exps",m.id):m.kind==="dispatch"?()=>selectTab("dispatch"):
        m.kind==="direction"||m.kind==="insight"?null:()=>jump(m.id);
      group.append(h("div",{class:"day-row"},marker((m.badge||"").replace(/^[^\u4e00-\u9fa5]+/,"")||"记录"),
        action?button(m.title,action,"link result-name"):h("strong",{},m.title),
        m.learned?h("p",{},m.learned):m.kind==="decision"&&m.summary?h("p",{},m.summary):null,
        m.human_notes?.length?h("p",{class:"muted"},m.human_notes[0]):null,
        WRITABLE?dayRemove(m):null));
    }
    box.append(group);
  }
  if(!days.size) put(box,h("p",{class:"muted"},"没有匹配的记录。"));
}
function dayRemove(m){
  if(m.kind==="direction")return button("移入回收站",()=>directionChange(m,"delete"),"link remove");
  if(["hyp","idea","insight"].includes(m.kind))return removeButton(m);
  if(m.status==="open"&&m.kind==="decision"||
     ["approved","running","in_progress"].includes(m.status))return null;
  return button("移入回收站",()=>confirmItems([m],m.kind==="exp"?"experiments":"records","archive"),"link remove");
}

function directionChange(row,op){
  const action=op==="delete"?"移入回收站":"恢复";
  const dlg=readerDialog(action+" · 课题方向");
  dlg.append(h("p",{},row.title),
    h("p",{class:"danger-copy"},"这会更新方向历史。当前方向取保留记录中最新的一条。移走全部记录后，课题方向会留空。"),
    h("div",{role:"alert"}),h("div",{class:"dialog-bottom"},
      button("取消",()=>dlg.close(),"btn push"),
      button(action,()=>finishChange(dlg,"/api/notes/"+row.id,{op,direction_confirmed:true},"方向历史已更新"),"btn primary")));
  dlg.showModal();
}

/* Reusable native dialogs keep focus and Escape handling inside the current action. */
function readerDialog(title){
  const dlg=h("dialog",{class:"reader-dialog","aria-label":title});
  $(".viz-root").append(dlg);
  dlg.append(h("div",{class:"dialog-top"},h("h2",{},title),button("关闭",()=>dlg.close(),"link")));
  dlg.addEventListener("close",()=>dlg.remove());
  dlg.addEventListener("cancel",ev=>{if(dlg.inert)ev.preventDefault()});
  return dlg;
}

let readerVersion=0;
function resetReader(){
  ++readerVersion;
  openExp._id="";
  $("#exp-detail").hidden=true;
  shownExperiments=[];
  EXPS=null;SUMMARY=null;MILESTONES=null;NOTES=null;RAW_TL=null;DISPATCHES=null;
  for(const id of ["feature","recent-exps","attention","running","pinned","exp-cards","exp-detail","bin-list",
    "exp-table tbody","dispatch-list","ai-task-cards","milestones","timeline","j-list","trail-detail","ho-detail"]){
    const el=$("#"+id);
    if(el&&!el.querySelector("textarea:not(:placeholder-shown)"))put(el);
  }
}
async function finishChange(dialog, url, body, text){
  const error=dialog.querySelector("[role=alert]");
  dialog.inert=true;
  try {
    await post(url,body);
    for(const d of document.querySelectorAll("dialog.reader-dialog[open]")) d.close();
    resetReader();
    if(body.op==="purge")for(const id of body.ids)charts.delete(id);
    await load(current);
    toast(text);
  } catch(e){error.textContent=e.message;}
  finally{dialog.inert=false;}
}

function editDigest(e){
  const dialog=readerDialog("编辑实验摘要");
  const v=e.human;
  const title=h("input",{type:"text","aria-label":"标题",maxlength:120});
  title.value=displayTitle(e);
  const form=h("div",{class:"editor-body"},h("label",{},"标题",title),
    h("p",{class:"muted small"},"可单独清空每一项。你保存的版本优先显示，后续 AI 补写不会覆盖。原始实验记录与个人批注保留。"));
  const areas={};
  for(const [key,name] of [["takeaway","主要结果"],["why_human","研究问题"],["how_brief","如何比较"],["guardrails","关键条件（每行一条，最多四条）"]]){
    const ta=h("textarea",{rows:2,maxlength:2000,"aria-label":name});
    ta.value=key==="guardrails"?(v.guardrails||[]).join("\n"):v[key]||"";
    areas[key]=ta;
    form.append(h("label",{},name,ta));
  }
  const noChart=h("input",{type:"checkbox",checked:v.no_chart});
  const offHome=h("input",{type:"checkbox",checked:v.off_home});
  form.append(h("label",{class:"row"},noChart,"隐藏图表、附件和报告链接"),
    h("label",{class:"row"},offHome,"从总览移除，保留在实验结果中"));
  function save(reset=false){
    const fields={};
    if(!reset){
      for(const [k,ta] of Object.entries(areas)) fields[k]=ta.value.trim();
      fields.guardrails=fields.guardrails.split("\n").map(x=>x.trim()).filter(Boolean);
      fields.title=title.value.trim();
      fields.no_chart=noChart.checked;
      fields.off_home=offHome.checked;
    }
    return finishChange(dialog,"/api/collection/summary",{id:e.id,fields},reset?"已恢复原摘要":"摘要已保存");
  }
  dialog.append(form,h("div",{role:"alert"}),h("div",{class:"dialog-bottom"},
    button("清空摘要",()=>{Object.values(areas).forEach(a=>a.value="");areas.takeaway.focus()},"link remove"),
    v.personal?button("恢复原摘要",()=>save(true),"link"):null,
    button("取消",()=>dialog.close(),"btn push"),button("保存",()=>save(),"btn primary")));
  dialog.showModal();
}

const itemKinds={task:"任务与派活",decision:"已决事项",obs:"现象归纳",web:"调研包",handoff:"交接"};
function confirmItems(rows,type,op,source="active"){
  if(!WRITABLE||!rows.length)return;
  const irreversible=op==="purge", exp=type==="experiments";
  const verb={archive:"移入回收站",restore:"恢复",purge:"永久删除"}[op];
  const dialog=readerDialog(verb+" · "+rows.length+" 项");
  const input=h("input",{type:"text",autocomplete:"off",placeholder:"永久删除 "+rows[0].id,"aria-label":"输入确认语"});
  const submit=button(verb,()=>finishChange(dialog,"/api/collection/"+type,
    {ids:rows.map(r=>r.id),op,source,confirm:input.value},"已"+verb+" "+rows.length+" 项"),
    irreversible?"btn danger":"btn primary",{disabled:irreversible});
  input.oninput=()=>{submit.disabled=input.value!=="永久删除 "+rows[0].id};
  const info=irreversible?
    "永久删除本地实验目录及其日志、指标、配置快照、展示摘要和目录内附件，无法恢复。不会追删外部文件、独立报告、引用、人工笔记或备份。含权重、数据目录或链接时会拒绝操作。":
    op==="restore"?"恢复到原来的位置，重新加入常规检索。":
    exp?"移出日常看板、AI 检索和时间线。专属批注随实验收起，原文件可恢复。":"从日常记录和检索中移出，保留原始档案和审批事实。";
  dialog.append(h("p",{class:irreversible?"danger-copy":""},info),
    h("div",{class:"confirm-list"},rows.map(r=>h("div",{},h("span",{class:"id"},r.id),"  ",displayTitle(r)))),
    ...(irreversible?[h("label",{class:"check-label"},"请完整输入「永久删除 "+rows[0].id+"」",input)]:[]),
    h("div",{role:"alert"}),h("div",{class:"dialog-bottom"},button("取消",()=>dialog.close(),"btn push"),submit));
  dialog.showModal();
}

function managerList(rows,type,deleted){
  const exp=type==="experiments", target=deleted?"bin":"active", action=deleted?"restore":"archive";
  const root=h("div",{class:"collection"}), list=h("div",{class:"collection-list"});
  const search=h("input",{type:"search",placeholder:"按标题或编号搜索","aria-label":"搜索整理列表"});
  const filter=h("select",{"aria-label":"按类型筛选"},h("option",{value:""},"全部类型"));
  const kind=r=>exp?(r.human?.category==="infra"?"准备与自测":"研究实验"):(itemKinds[r.kind]||"记录");
  for(const k of new Set(rows.map(kind))) filter.append(h("option",{value:k},k));
  const all=h("input",{type:"checkbox","aria-label":"全选当前列表"});
  const chosen=new Set();
  let visible=[];
  const run=button(deleted?"恢复所选":"移入回收站",()=>confirmItems(visible.filter(x=>chosen.has(x.id)),type,action,target),"btn primary push");
  const info=h("span",{class:"muted small","aria-live":"polite"});
  function state(){
    run.disabled=!chosen.size;
    all.checked=visible.length>0&&chosen.size===visible.length;
    all.indeterminate=chosen.size>0&&!all.checked;
    all.disabled=!visible.length;
    info.textContent="已选 "+chosen.size+" / "+visible.length;
  }
  function draw(){
    const q=search.value.trim().toLowerCase();
    visible=rows.filter(r=>(!filter.value||kind(r)===filter.value)&&(r.id+" "+r.title+" "+displayTitle(r)).toLowerCase().includes(q));
    put(list,visible.length?visible.map(r=>{
      const check=h("input",{type:"checkbox",checked:chosen.has(r.id),onchange:()=>{
        if(check.checked)chosen.add(r.id);else chosen.delete(r.id);
        state();
      }});
      return h("div",{class:"collection-line"},
        h("label",{},WRITABLE?check:null,h("span",{},h("small",{class:"muted"},r.id,exp&&deleted?" · "+r.files+" 个文件 · "+Math.ceil(r.bytes/1024)+" KB":" · "+kind(r)),
          h("span",{},displayTitle(r)))),
        WRITABLE&&deleted?button("恢复",()=>confirmItems([r],type,action,target),"link"):null,
        WRITABLE&&exp?button("永久删除",()=>confirmItems([r],type,"purge",target),"link remove"):null);
    }):h("p",{class:"empty"},rows.length?"未找到匹配记录。":"这里是空的。"));
    state();
  }
  search.oninput=filter.onchange=()=>{chosen.clear();draw()};
  all.onchange=()=>{chosen.clear();if(all.checked)visible.forEach(r=>chosen.add(r.id));draw()};
  root.append(h("div",{class:"row collection-filters"},search,filter),list);
  if(WRITABLE) root.append(h("div",{class:"dialog-bottom"},h("label",{class:"row"},all,"全选"),info,run));
  draw();
  return root;
}

function openManager(limited=false){
  const dialog=readerDialog("整理记录");
  const tab=h("div",{class:"chips manage-tabs"}),content=h("div",{class:"manager-body"});
  const menu=limited?[["experiments","当前筛选"]]:[["experiments","实验"],["records","归纳与任务"],["ideas","想法与笔记"],["bin","回收站"]];
  let seq=0;
  async function go(id){
    const v=++seq;
    if(id==="bin"){dialog.close();selectTab("bin");return}
    if(id==="ideas"){dialog.close();$("#organize").click();return}
    put(tab,menu.map(([k,label])=>button(label,()=>go(k),"chip",{"aria-pressed":String(id===k)})));
    put(content,h("p",{class:"muted"},"正在读取…"));
    try {
      const exp=id==="experiments";
      const rows=exp?(limited?shownExperiments:(await api("/api/experiments")).rows.slice().reverse()):await api("/api/collection/records");
      if(v!==seq)return;
      const eligible=rows.filter(x=>!x.deleted_at&&!["running","malformed"].includes(x.status));
      put(content,h("p",{class:"small muted"},exp?"回收后可恢复。永久删除只处理该实验目录，需逐项确认。":"可整理已归纳的现象、任务、调研包和交接等。执行中的任务与待拍板事项受到保护。"),
        managerList(eligible,id,false));
    }catch(e){put(content,h("p",{role:"alert"},e.message))}
  }
  dialog.append(tab,content);
  dialog.showModal();go("experiments");
}

async function loadBin(){
  const version=readerVersion;
  const [exps,items,notes]=await Promise.all([api("/api/collection/bin"),api("/api/collection/records"),api("/api/thoughts")]);
  if(version!==readerVersion)return;
  const others=items.filter(x=>x.deleted_at), forgotten=notes.filter(x=>x.deleted_at);
  const dest=$("#bin-list");
  put(dest,h("h3",{},"实验 · "+exps.length),managerList(exps,"experiments",true),
    h("details",{class:"reveal"},h("summary",{},"归纳与任务 · "+others.length),managerList(others,"records",true)),
    h("details",{class:"reveal"},h("summary",{},"想法与笔记 · "+forgotten.length),forgotten.length?forgotten.map(n=>h("div",{class:"collection-line"},
      h("span",{},n.title),WRITABLE?button("恢复",()=>n.note_type==="direction"?directionChange(n,"restore"):applyThoughts([n],"restore"),"link"):null)):h("p",{class:"empty"},"这里是空的。")));
}
function bootReader(){
  $("#manage").onclick=()=>openManager();
  $("#batch").onclick=()=>openManager(true);
  $("#expand-filters").onclick=()=>{
    const el=$("#more-filters");
    el.hidden=!el.hidden;$("#expand-filters").setAttribute("aria-expanded",String(!el.hidden));
  };
  $("#reset-filters").onclick=()=>{
    for(const sel of ["#f-text","#f-kind","#f-status","#f-base","#f-scope"]) $(sel).value="";
    $("#order").value="new";renderExps();
  };
}
