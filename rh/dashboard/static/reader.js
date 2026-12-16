"use strict";
/* Reader-facing components. Only derived views are edited. The ledger holds the evidence. */
let shownExperiments = [];
const charts = new Map();
const displayTitle = e => e.human?.display?.title || e.title || e.id;
const dateLabel = e => (e.ended || e.created || e.at || "").slice(0,10).replaceAll("-", ".");
const button = (label, onclick, classes="btn", attrs={}) => h("button",{type:"button",class:classes,onclick,...attrs},label);
const marker = (label, extra="") => h("span",{class:"eyebrow "+extra},label);

// Browser privacy settings can block storage. Keep the controls usable in this tab.
function readPreference(key){
  try {return localStorage.getItem(key)} catch {return null}
}
function savePreference(key,value){
  try {localStorage.setItem(key,value)} catch {}
}

function briefText(text,classes="abstract",limit=150){
  if(!text)return null;
  const chars=Array.from(text);
  if(chars.length<=limit&&text.split("\n").length<=4)return h("p",{class:classes},text);
  const preview=chars.slice(0,limit).join("").split("\n").slice(0,4).join("\n").trimEnd();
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

function planBriefing(task){
  const info=task.briefing;
  const note=h("div",{class:"small muted","aria-live":"polite"});
  const manual=h("textarea",{readonly:true,hidden:true,"aria-label":"手动复制提示词",rows:5});
  const opinion=h("textarea",{rows:3,placeholder:"粘贴 Gemini 的复核意见或完整回复"});
  const request=h("textarea",{rows:2,placeholder:"另写你的要求或疑问，两栏可只填一栏"});
  async function copy(key){
    manual.hidden=true;
    try{
      if(key==="then"&&!opinion.value.trim()&&!request.value.trim()){
        note.textContent="请填入 Gemini 的意见或你的要求。";opinion.focus();return;
      }
      const data=await api("/api/relay/"+encodeURIComponent(task.id)+"?version="+encodeURIComponent(task.review_version));
      if(data.version!==task.review_version)throw new Error("方案已更新，请刷新看板后再复制。");
      let text=data[key];
      if(!text)throw new Error("尚未确认 GitHub 上的版本，请用完整提示词。");
      if(key==="then"){
        const tag=opinion.value.match(/T\d{3,}@[a-f0-9]{12}\b/i)?.[0];
        if(tag&&tag!==info.tag)throw new Error("意见对应 "+tag+"，当前方案是 "+info.tag+"。请先核对版本。");
        text+="\n\n【Gemini 的意见】\n"+(opinion.value.trim()?opinion.value:"未提供")+
              "\n\n【我自己的要求或疑问】\n"+(request.value.trim()?request.value:"未补充");
      }
      const copied=await copyText(text);
      note.textContent=key==="then"?"粘贴到 GPT 对话即可。方案和勾选未变。":data.how;
      if(!copied){manual.value=text;manual.hidden=false;manual.select();note.textContent="请手动复制下方文字。"}
    }catch(e){note.textContent=e.message}
  }
  const sync=info.published?"已同步到 GitHub · "+info.branch:info.repo?"尚未确认 GitHub 版本，完整提示词已附方案":"完整提示词已附方案";
  return h("section",{class:"plan-briefing","aria-label":"拍板前讲解与复核"},
    h("div",{class:"row"},marker("拍板前，先听 Gemini 讲一遍","teal"),h("span",{class:"id"},info.tag)),
    h("p",{},"每项用哪些数据、为什么做、怎么比、什么情况可能白跑。讲完再独立复核 GPT 的方案。"),
    h("div",{class:"small muted"},sync),
    h("div",{class:"row"},
      button("复制给 Gemini 讲解并复核",()=>copy("message"),"btn primary small"),
      info.published?button("已导入仓库，复制短版",()=>copy("short"),"link"):null),
    h("details",{class:"reveal"},h("summary",{},"带回意见给 GPT 评估"),
      h("label",{},"Gemini 的意见",opinion),h("label",{},"我的要求或疑问",request),
      h("div",{class:"small muted"},"只在本页拼成消息，离开前请复制。不会提交修改或批准实验。"),
      button("复制给 GPT 评估",()=>copy("then"),"btn small")),
    note,manual);
}

async function askRevision(t, title=""){
  const brief=title?"调整「"+title+"」":"调整研究主线";
  const fb=prompt(brief+"。修改后需重新确认，已运行的任务不会被中断。","");
  if(!fb?.trim())return;
  try{
    await post("/api/tasks/"+encodeURIComponent(t.id)+"/feedback",{text:brief+"　"+fb.trim()});
    SUMMARY=null;
    await load(current);
    toast("已记下修改意见");
  }catch(e){alert(e.message)}
}
async function skipRound(task){
  if(!confirm("略过 "+task.id+" 的全部实验？这轮不会授权任何一项，主线和方案仍会保留。"))return;
  try{
    await post("/api/tasks/"+encodeURIComponent(task.id)+"/skip",{review_version:task.review_version});
    SUMMARY=null;
    await load(current);
    toast(task.id+" 本轮已略过");
  }catch(e){alert(e.message)}
}
function batchReview(plan, task){
  const tree=plan?.review?.outline;
  const current=(tree?.branches||[]).filter(b=>b.scope==="now"&&b.runs?.length);
  if(!current.length)return null;
  const choice=plan.review.selection, selected=task.dispatch?.selected;
  const picking=!!choice&&task.dispatch?.stage==="plan_ready";
  const count=current.reduce((n,b)=>n+b.runs.length,0);
  const later=tree.branches.filter(b=>b.scope!=="now");
  const indicator=h("span",{class:"eyebrow teal"},"已选 0 项");
  function update(){
    const n=indicator.closest(".batch-plan").querySelectorAll("input:checked").length;
    indicator.textContent="已选 "+n+" 项";
  }
  const terms=plan.review.glossary||{};
  function row(r){
    const flag=selected?.includes(r.title);
    const basis=r.depends_on?.length?" · 依据 "+r.depends_on.join("、"):"";
    const results=(task.experiments||[]).filter(e=>(e.run_title||e.title)===r.title);
    return h("li",{class:r.plain?"run-card":""},
      h("div",{class:"row"},h("label",{class:"run-label"},
        picking?h("input",{type:"checkbox",value:r.title,disabled:!WRITABLE,onchange:update}):null,
        h("strong",{},glossed(r.title,terms))),
        r.lane?marker(LANE_LABEL[r.lane]||r.lane,"lane lane-"+r.lane):null,
        r.from_advisor?marker("执笔方建议 "+r.from_advisor.replace("#"," · "),"lane advisor"):null,
        selected?marker(flag?"已选":"未选 · 不执行",flag?"teal":""):null,
        WRITABLE&&(picking||task.dispatch?.stage==="approved")?
          button("改这一项",()=>askRevision(task,r.title),"link push"):null),
      r.plain?runFacts(r,terms):[h("div",{class:"small"},r.test),h("div",{class:"small muted"},"已有输入　",r.inputs,basis)],
      r.plain?h("details",{class:"reveal tech"},h("summary",{},"技术细节（判据与输入）"),
        h("div",{class:"small"},"判据　",r.test),h("div",{class:"small muted"},"已有输入　",r.inputs,basis)):null,
      results.length?runResults(results):null);
  }
  return h("section",{class:"batch-plan"},
    h("div",{class:"row"},marker("本轮 "+count+" 项 · "+current.length+" 个子问题","teal"),picking?indicator:null),
    h("div",{class:"batch-goal"},tree.goal),
    choice?h("div",{class:"batch-choice small"},
      h("strong",{},"为什么选这一轮　"),choice.reason,
      choice.lanes?h("div",{class:"lane-notes"},Object.entries(LANE_LABEL).map(([k,label])=>
        h("div",{},marker(label,"lane lane-"+k),"　",choice.lanes[k]||""))):null,
      h("div",{},"其他角度　",choice.alternative),h("div",{},"未完成项　",choice.unfinished)):null,
    Object.keys(terms).length?h("details",{class:"reveal glossary"},h("summary",{},"术语小抄 · "+Object.keys(terms).length+" 条"),
      h("dl",{},Object.entries(terms).flatMap(([k,v])=>[h("dt",{},k),h("dd",{},v)]))):null,
    picking?h("div",{class:"row small muted"},"各项可独立执行。只勾选想做的，未选项不启动。",
      WRITABLE?button("这轮都不做",()=>skipRound(task),"link push"):null):null,
    current.map(b=>h("div",{class:"batch-target"},
      h("strong",{},b.question),h("div",{},b.contrast),
      h("ol",{},b.runs.map(row)))),
    h("div",{class:"small"},h("strong",{},"判断与停止条件　"),plan.review.criteria),
    later.length?h("details",{class:"reveal"}, h("summary",{},"暂不执行的子问题 · "+later.length),
      later.map(b=>h("div",{},b.question))):null);
}

const LANE_LABEL={human:"你点名的想法",gradient:"顺着往轮结果",bold:"大胆尝试"};
const STANCE_LABEL={adopt:"采用",adapt:"小改后采用",defer:"暂缓",disagree:"有分歧 · 等你裁决"};
const LOOK_CHOICE={unusual:"看到了反常",normal:"看起来正常",unsure:"说不准"};
const VERDICT_WORD={supports:"支持",refutes:"反驳",inconclusive:"未定","n/a":"未判定"};

/* Glossary terms get a dotted underline and a plain-language tooltip. */
function glossed(text,terms){
  if(!text)return "";
  const keys=Object.keys(terms||{}).filter(Boolean).sort((a,b)=>b.length-a.length);
  if(!keys.length)return text;
  const pattern=new RegExp("("+keys.map(k=>k.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("|")+")","gi");
  return text.split(pattern).map((part,i)=>{
    if(i%2===0)return part;
    const key=keys.find(k=>k.toLowerCase()===part.toLowerCase());
    return h("abbr",{class:"term",title:key+"：" +terms[key],tabindex:0},part);
  });
}

function runFacts(r,terms){
  return [h("p",{class:"run-plain"},glossed(r.plain,terms)),
    h("dl",{class:"run-facts"},
      h("dt",{},"为什么做"),h("dd",{},glossed(r.why,terms)),
      h("dt",{},"怎么做"),h("dd",{},h("ol",{class:"run-steps"},(r.steps||[]).map(x=>h("li",{},glossed(x,terms))))),
      h("dt",{},"看什么"),h("dd",{},glossed(r.look_for,terms)),
      r.cost?h("dt",{},"代价"):null,r.cost?h("dd",{},r.cost):null,
      r.from_advisor?h("dt",{},"来自执笔方"):null,
      r.from_advisor?h("dd",{},"本地助手的改动：",r.changes||"未说明"):null)];
}

/* What a run actually produced, next to what was planned. */
function runResults(exps){
  const looks=DISPATCHES?.looks||[];
  return exps.map(e=>h("div",{class:"run-result"},
    h("div",{class:"row"},marker("结果","teal"),h("span",{class:"id"},e.id),
      e.status==="succeeded"?marker(VERDICT_WORD[e.verdict]||"待复盘",e.verdict==="supports"?"teal":""):pill(e.status),
      button("打开实验",()=>navigate("exps",e.id),"link push")),
    e.how?h("div",{class:"small"},h("strong",{},"实际怎么做的　"),e.how):null,
    e.expect?h("div",{class:"small muted"},"跑之前的预期　",e.expect):null,
    h("p",{class:"result-takeaway"},e.takeaway||"还没有人话结论。"),
    experimentInsights(e.id,DISPATCHES),
    looks.filter(x=>x.exp===e.id).map(x=>h("div",{class:"small"},marker("看图 "+x.id),"　",x.ask,"　",
      x.answer?"你的判断："+LOOK_CHOICE[x.answer.choice]:"等你看"))));
}

/* ── Relay: an author writes, the local assistant checks and runs, the researcher carries every message ── */
const LOCAL_NAME="Codex（本地助手）";
const CHANNELS_FALLBACK={gemini:"Gemini 网页版",claude:"Claude 云端",agy:"Agy（本机 Antigravity）"};
const DISPUTE_KIND={hard_line:"碰了硬线",fact:"事实有误",uninterpretable:"结果将无法解释",budget:"超出算力或时间",value:"值不值得做"};
async function copyRelay(id,key="message"){
  try{
    const b=await api("/api/relay/"+encodeURIComponent(id));
    if(!b[key]){toast("这一步不需要转发");return;}
    copyText(b[key]);
  }catch(e){alert(e.message)}
}
async function copyPrompt(id){
  try{copyText((await api("/api/consult/"+encodeURIComponent(id))).prompt);}catch(e){alert(e.message)}
}
function relaySteps(b){
  return h("ol",{class:"relay-steps","aria-label":"接力进度"},b.steps.map((s,i)=>
    h("li",{class:i<b.step||(i===b.step&&!b.holder)?"done":i===b.step?"now":""},s)));
}
function relayBox(c,b,onChange){
  if(!b)return null;
  const refresh=onChange||loadDispatches;
  const toAuthor=!b.briefing&&b.holder==="研究员"&&b.send_to===b.author;
  const channels=DISPATCHES?.channels||CHANNELS_FALLBACK;
  const pick=h("select",{"aria-label":"换执笔方"},Object.entries(channels).map(([k,v])=>h("option",{value:k,selected:k===b.channel},v)));
  pick.onchange=async()=>{
    try{await post("/api/relay/"+encodeURIComponent(c.id)+"/to",{channel:pick.value});
      toast("改由 "+channels[pick.value]+" 执笔，请重新复制消息");await refresh();}
    catch(e){alert(e.message);pick.value=b.channel;}
  };
  // Pasting works for web chats; Agy and Claude with a public repository hand back a file instead.
  const pasteable=toAuthor&&!/--inbox|--from-branch/.test(b.then||"");
  const reply=h("textarea",{rows:4,placeholder:"把 "+b.author+" 的完整回复粘贴到这里，补做稿和修改稿也贴这里"});
  const save=button("保存回复",async()=>{
    if(!reply.value.trim()){reply.focus();return;}
    save.disabled=true;
    try{
      const r=await post("/api/consult/"+encodeURIComponent(c.id)+"/reply",{text:reply.value});
      reply.value="";
      toast(r.issues?.length?"已保存，回复还有 "+r.issues.length+" 处不足":"已保存"+(r.n_items!=null?"，解析到 "+r.n_items+" 条":""));
      await refresh();
    }catch(e){alert(e.message)}finally{save.disabled=false;}
  },"btn small primary");
  const who=b.holder==="研究员"?"你":b.holder;
  return h("div",{class:"relay"},
    relaySteps(b),
    h("div",{class:"relay-now"},marker(b.holder?"轮到"+who:"已完成",b.holder==="研究员"?"":"teal"),h("span",{},b.todo)),
    b.issues?.length?h("ul",{class:"small consult-issues"},b.issues.map(x=>h("li",{},x))):null,
    b.lint?.length?h("div",{class:"small consult-issues"},"这份消息可能缺：",b.lint.join("；"),"。",b.lint_fix||""):null,
    b.how&&b.send_to?h("div",{class:"small relay-how"},h("strong",{},"怎么发　"),b.how):null,
    b.send_to?h("div",{class:"row relay-copy"},
      button(b.send_to===LOCAL_NAME?"复制给本地助手的话":"复制给 "+b.send_to+"（新对话用）",()=>copyRelay(c.id),"btn small primary"),
      b.short?button(b.issues?.length?"只复制补做清单":"只复制链接版",()=>copyRelay(c.id,"short"),"btn small",
        {title:b.issues?.length?"原对话还开着、仓库也没更新时，只发缺的几条":"新对话里已导入最新仓库时用这句，更短"}):null,
      toAuthor&&WRITABLE?h("label",{class:"small muted relay-pick"},"换人执笔 ",pick):null):null,
    b.ask_author?h("div",{class:"row relay-copy"},
      button("拿不准？复制问题给 "+b.author,()=>copyRelay(c.id,"ask_author"),"btn small"),
      h("span",{class:"small muted"},"原对话或新对话都行。再把它的回答和你的想法告诉本地助手")):null,
    toAuthor&&b.then?h("div",{class:"small relay-then"},
      pasteable?"拿到回复后贴在下面保存。也可以直接交给本地助手：":"对方写好后，对本地助手说：",
      button("复制这句",()=>copyText(b.then),"link"),h("div",{class:"muted"},b.then)):null,
    pasteable&&WRITABLE?h("div",{class:"consult-reply"},reply,save):null);
}
function relaySlot(c,onChange){
  const slot=h("div",{class:"relay-slot"});
  api("/api/relay/"+encodeURIComponent(c.id)).then(b=>put(slot,relayBox(c,b,onChange))).catch(()=>{});
  return slot;
}
function firstReview(c){
  const r=c.first_review;
  if(!r||!c.returns)return null;
  const disputes=(r.items||[]).filter(i=>i.stance==="disagree");
  return h("details",{class:"reveal"},h("summary",{},"本地助手第一轮审稿（已退回执笔方回应）"),
    r.researcher?h("p",{},h("strong",{},"你插的话　"),r.researcher):null,
    h("p",{},h("strong",{},"值得做的地方　"),r.strengths||""),
    h("p",{},h("strong",{},"整体看法　"),r.summary||""),
    disputes.map(i=>h("div",{class:"small"},marker(i.id+" · "+(DISPUTE_KIND[i.kind]||"分歧")),"　",i.local_view||"")));
}
const itemOrder=(a,b)=>a.id[0]===b.id[0]?Number(a.id.slice(1))-Number(b.id.slice(1)):a.id<b.id?-1:1;
function consultBlock(c){
  const pending=!c.review&&c.first_review;  // with the author or awaiting the final review
  const review=Object.fromEntries(((c.review||c.first_review)?.items||[]).map(i=>[i.id,i]));
  const items=Object.values(c.parsed?.items||{}).sort(itemOrder);
  const stance=r=>!r?"未表态":pending&&r.stance==="disagree"?"有分歧 · 已请执笔方回应":(pending?"初审：":"")+STANCE_LABEL[r.stance];
  const answers=c.parsed?.responses||{};
  const glossary=Object.entries(c.parsed?.glossary||{});
  const p=c.parsed;
  const counts=Object.entries(p?.lane_counts||{});
  const other=(p?.searches||0)-counts.reduce((total,[,n])=>total+n,0);
  const lanes=counts.map(([name,n])=>name+" "+n).concat(other>0?["未归类 "+other]:[]).join(" · ");
  const searched=p?h("div",{class:"small muted consult-stats"},
    "本版记录 "+p.searches+" 条查询"+(lanes?"（按新五路识别　"+lanes+"）":"")+
    "　自报读原文 "+p.read+" · 只看摘要 "+p.abstract+(p.memory?" · 凭记忆 "+p.memory:"")+
    "　累计链接 "+p.urls+(p.refs?" · 参考 "+p.refs+" 条":"")):null;
  return h("section",{class:"consult"},
    h("div",{class:"row"},marker(c.id,"teal"),h("strong",{},"执笔："+c.advisor)),
    relayBox(c,DISPATCHES?.batons?.[c.id]),
    promptPreview(c.id),
    firstReview(c),
    c.review?.strengths?h("p",{class:"consult-summary"},h("strong",{},"本地助手认为值得做　"),c.review.strengths):null,
    c.review?.summary?h("p",{class:"consult-summary"},h("strong",{},"本地助手的整体看法　"),c.review.summary):null,
    searched,
    items.length?h("div",{class:"consult-items"},items.map(i=>{
      const r=review[i.id];
      return h("div",{class:"consult-item"},
        h("div",{class:"row"},h("span",{class:"id"},i.id),h("strong",{},i.title),i.bold?marker("大胆","lane lane-bold"):null,
          marker(stance(r),"stance stance-"+(r?.stance||"none")),i.absent?marker("新版未再列出","muted"):null),
        i.fields?.plain?h("div",{},i.fields.plain):null,
        i.fields?.precedent?h("div",{class:"small"},h("strong",{},"参照　"),i.fields.precedent):null,
        i.fields?.cost?h("div",{class:"small muted"},"代价　",i.fields.cost):null,
        answers[i.id]?h("div",{class:"small"},h("strong",{},c.advisor+"的回应　"),answers[i.id]):null,
        r?.change?h("div",{class:"small"},h("strong",{},"改了什么　"),r.change):null,
        r?.note?h("div",{class:"small muted"},"本地助手　",r.note):null,
        r?.local_view?h("div",{class:"small"},h("strong",{},"本地助手的看法　"),r.local_view):null,
        r?.decision?h("div",{class:"small"},"已交你拍板　",button(r.decision,()=>navigate("overview"),"link")):null,
        h("details",{class:"reveal"},h("summary",{},"执笔方原文"),h("pre",{class:"consult-raw"},i.text)));
    })):null,
    glossary.length?h("details",{class:"reveal"},h("summary",{},"术语小抄 · "+glossary.length+" 条"),
      h("dl",{class:"glossary"},glossary.flatMap(([k,v])=>[h("dt",{},k),h("dd",{},v)]))):null);
}
function authorPicker(){
  const channels=DISPATCHES?.channels||CHANNELS_FALLBACK;
  const current=DISPATCHES?.relay_default||"gemini";
  const pick=h("select",{"aria-label":"这次由谁执笔"},Object.entries(channels).map(([k,v])=>h("option",{value:k,selected:k===current},v)));
  const keep=button("设为默认",async()=>{
    try{await post("/api/relay/author",{channel:pick.value});toast("以后默认由 "+channels[pick.value]+" 执笔");await loadDispatches();}
    catch(e){alert(e.message)}
  },"link");
  return {pick,node:h("label",{class:"small relay-pick"},"这次由 ",pick," 执笔　",WRITABLE?keep:null)};
}
function advisorPanel(t){
  const rows=(DISPATCHES?.consults||[]).filter(c=>c.task===t.id);
  const canAsk=WRITABLE&&!["done","cancelled"].includes(t.status)&&!t.withdrawn;
  if(!rows.length&&!canAsk)return null;
  const extra=h("textarea",{rows:2,placeholder:"想对执笔方多说的话（可选），会原样放进提示词"});
  const author=authorPicker();
  const build=async()=>{
    try{
      const r=await post("/api/consult/build",{task:t.id,extra:extra.value,to:author.pick.value});
      toast(r.id+" 已生成，点“复制给 "+r.advisor+"”");
      await loadDispatches();
    }catch(e){alert(e.message)}
  };
  return h("details",{class:"advisor-panel",open:rows.some(c=>DISPATCHES?.batons?.[c.id]?.holder)},
    h("summary",{},h("strong",{},"出方案 · 接力"),h("span",{class:"small muted"},rows.length?"　"+rows.length+" 次":"　先请执笔方出方向和点子")),
    h("p",{class:"small muted"},"执笔方（Gemini 网页版、Claude 云端或本机 Agy，由你选）先出方案，本地助手核实和审稿。"+
      "有分歧时退回执笔方回应一次，仍有分歧并排交你拍板。每一步要转发的原话都已备好，你只负责复制和粘贴。"),
    rows.map(consultBlock),
    canAsk?h("div",{class:"advisor-ask"},extra,h("div",{class:"row"},author.node,
      button(rows.length?"再请执笔方出一版":"生成给执笔方的提示词",build,"btn small"))):null);
}

/* ── Look requests: the AI says what normal and unusual look like, the researcher judges ── */
function lookCard(x,onDone){
  const a=x.answer, text=h("textarea",{rows:2,placeholder:"你看到了什么（可选，一句话就行）"});
  const send=async choice=>{
    try{await post("/api/looks/"+encodeURIComponent(x.id)+"/answer",{choice,text:text.value});toast("已记下你的判断");onDone&&onDone();}
    catch(e){alert(e.message)}
  };
  return h("section",{class:"look-card"},
    h("div",{class:"row"},marker("请你看图 · "+x.id,"teal"),button(x.exp,()=>navigate("exps",x.exp),"link push")),
    h("p",{class:"look-ask"},x.ask),
    h("img",{class:"look-figure",src:fileUrl(x.path),alt:x.ask,title:"点击放大",onclick:()=>openLightbox(fileUrl(x.path),x.ask)}),
    h("div",{class:"look-compare"},
      h("div",{class:"look-normal"},h("strong",{},"正常的样子"),h("div",{},x.normal)),
      h("div",{class:"look-unusual"},h("strong",{},"什么算反常"),h("div",{},x.unusual),
        x.meaning?h("div",{class:"small"},"如果反常，可能说明：",x.meaning):null)),
    a?h("div",{class:"look-answer"},h("strong",{},"你的判断　"),LOOK_CHOICE[a.choice],a.text?"　"+a.text:"")
     :WRITABLE?h("div",{class:"look-form"},text,h("div",{class:"row"},
        button("我看到了反常",()=>send("unusual"),"btn small primary"),button("看起来正常",()=>send("normal"),"btn small"),
        button("说不准",()=>send("unsure"),"btn small")))
     :h("div",{class:"small muted"},"只读模式下不能作答。"),
    x.ai_view||x.has_ai_view?(a?h("details",{class:"reveal"},h("summary",{},"AI 自己的看法"),h("p",{},x.ai_view))
      :h("div",{class:"small muted"},"AI 也写了自己的看法，你回答后才展开，免得被带偏。")):null);
}

/* ── Research story of a line: why each round, what ran, what came out ── */
function storySection(root){
  const box=h("div",{class:"story-body"},h("span",{class:"small muted"},"正在读取…"));
  const el=h("details",{class:"reveal line-story"},h("summary",{},"研究脉络：每一轮为什么做、做了什么、结果如何"),box);
  el.addEventListener("toggle",async()=>{
    if(!el.open||el.dataset.loaded)return;
    el.dataset.loaded="1";
    try{put(box,...renderStory(await api("/api/linestory/"+encodeURIComponent(root))));}
    catch(e){put(box,h("p",{class:"muted"},"读取失败："+e.message));el.dataset.loaded="";}
  });
  return el;
}
function renderStory(s){
  const quote=(who,text)=>h("blockquote",{class:"story-words"},h("span",{class:"small muted"},who),text);
  return [
    ...s.notes.map(n=>quote("你的笔记 "+n.at,n.text)),
    s.rounds.length?h("ol",{class:"story-rounds"},s.rounds.map(r=>h("li",{},
      h("div",{class:"row"},h("strong",{},"第 "+r.number+" 轮"),h("span",{class:"id"},r.id),
        h("span",{class:"small muted"},r.date),pill(roundStatus({status:r.status,dispatch:{stage:r.stage}}))),
      quote("你当时说",r.prompt),
      r.feedback.map(f=>quote("你对方案的意见",f)),
      r.reason?h("div",{},h("strong",{},"为什么这样设计　"),r.reason):null,
      r.consults.map(c=>h("div",{class:"small"},marker((c.mode==="results"?"收获 ":"方案接力 ")+c.id),"　",c.state,
        c.summary?h("p",{},c.summary):null,
        c.story?h("p",{},h("strong",{},"对论文的意义（执笔方推测）　"),c.story):null)),
      r.runs.length?h("ul",{class:"story-runs"},r.runs.map(run=>h("li",{class:run.chosen===false?"skipped":""},
        h("div",{class:"row"},h("strong",{},glossed(run.title,r.glossary)),
          run.lane?marker(LANE_LABEL[run.lane],"lane lane-"+run.lane):null,
          run.chosen===false?marker("你没选，没做"):null),
        h("div",{class:"small"},glossed(run.plain,r.glossary)),
        run.exps.map(x=>h("div",{class:"story-result"},
          x.status==="succeeded"?marker(VERDICT_WORD[x.verdict]||"待复盘","teal"):pill(x.status),"　",
          x.takeaway||"还没有人话结论","　",button("打开",()=>navigate("exps",x.id),"link")))))):
        h("p",{class:"small muted"},"本轮还没有具体实验。"),
      r.other_exps.map(x=>h("div",{class:"small"},"其他实验 ",button(x.title,()=>navigate("exps",x.id),"link"),"　",x.takeaway||"")),
      r.findings.map(f=>h("div",{class:"small"},marker(f.starred?"发现 · 你标红了":"发现"),"　",f.title,
        f.notes.map(n=>quote("你的批注",n)))),
      r.looks.map(x=>h("div",{class:"small"},marker("看图 "+x.id),"　",x.ask,"　→　",x.answer||"还没看",x.text?"，"+x.text:"")),
      r.notes.map(n=>quote("你的笔记 "+n.at,n.text)),
      r.delivery?h("div",{class:"small"},h("strong",{},"本轮交付　"),r.delivery):null))):
      h("p",{class:"muted"},"还没有开始任何一轮。")];
}

function picks(panel){
  if(!panel?.querySelector("input"))return undefined;
  const selected=Array.from(panel.querySelectorAll("input:checked"),x=>x.value);
  if(!selected.length)throw new Error("请勾选要做的实验，或点「改这一项」「这轮都不做」。");
  return selected;
}

function roundStatus(t){
  const stage=t.dispatch?.stage;
  return ["plan_ready","awaiting_plan","changes_requested","skipped"].includes(stage)?stage:t.status;
}

function mainlineCard(t, line, rounds){
  const d=t.dispatch, f=d.frame;
  const angles=(line?.angles||[]).map(a=>h("div",{class:"angle-row"},
    h("span",{},a.question),h("span",{class:"small muted"},
      [a.reviewed?"已复盘 "+a.reviewed+" 项":"",a.pending.length?"未完成 "+a.pending.length+" 项":"",
       a.skipped.length?"未选 "+a.skipped.length+" 项":""].filter(Boolean).join(" · ")||"尚未覆盖")));
  return h("section",{class:"dispatch-card mainline-card","data-task-id":t.id,tabindex:-1},
    h("div",{class:"row"},marker("研究主线 "+t.id,"teal"),marker(rounds.length+" 轮"),
      d.stage==="framed"?null:marker(d.stage==="changes_requested"?"等待调整":"待定调")),
    h("h3",{},f?.goal||t.title),
    f?h("div",{},h("div",{},h("strong",{},"要判断　"),f.decision),
      h("div",{class:"small muted"},"范围　",f.boundary),
      h("details",{class:"reveal"},h("summary",{},"问题全貌 · "+angles.length+" 个角度"),angles)):null,
    h("details",{class:"reveal"},h("summary",{},"最初的原话与补充"),h("div",{},d.prompt),
        (d.feedback||[]).map(fb=>h("p",{},fb.text))),
    rounds.length?storySection(t.id):null,
    gradientPanel(t.id,DISPATCHES),
    d.stage==="framed"?advisorPanel(t):null,
    h("div",{class:"row mainline-tools"},
      d.stage==="framed"&&WRITABLE?button("设计一轮",()=>openDispatchModal("","",t.id),"btn primary small"):null,
      WRITABLE?button("调整主线",()=>askRevision(t),"link"):null,
      button("复制给助手",()=>copyText(d.stage==="framed"?
        "先读 rh task tree "+t.id+" --overview，还原主线和所有角度。等我指定本轮需求。":
        "请给 "+t.id+" 定调。用 rh task frame 记录总问题、判断、边界和不同角度，暂不安排实验。"),"link"),
      !rounds.length&&WRITABLE?button("移入回收站",()=>confirmItems([t],"records","archive"),"link remove push"):null),
    rounds.map(x=>h("details",{class:"round-entry"},
      h("summary",{},h("span",{class:"id"},x.id),"　",x.title,"　",pill(roundStatus(x))),
      renderTaskCard(x))));
}

function groupedDispatches(data){
  const rows=data.dispatches, roots=new Set(rows.filter(t=>t.dispatch.mode==="mainline").map(t=>t.id));
  const key=t=>t.dispatch.root||data.outlines?.[t.id]?.outline?.root;
  return rows.filter(t=>!roots.has(key(t))).map(t=>{
    if(roots.has(t.id))return mainlineCard(t,data.lines?.find(l=>l.root===t.id),rows.filter(x=>key(x)===t.id));
    if(t.withdrawn&&!t.experiments?.length&&["review","done"].includes(t.status)){
      return h("details",{class:"round-entry"},h("summary",{},marker("结果已收起"),"　",t.title),renderTaskCard(t));
    }
    return renderTaskCard(t);
  });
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
    h("summary",{},h("span",{class:"row"},marker(labels[a.kind]||a.kind),h("span",{class:"id"},a.id)),
      h("span",{class:"short-title"},a.title)),
    attnRow(a),
    WRITABLE && (a.kind==="review"||a.kind==="courier"||a.kind==="ingest")?
      button("移入回收站",()=>confirmItems([a],"records","archive"),"link remove"):null);
}

function compactNote(n){
  return h("details",{class:"todo-line"},h("summary",{},marker(n.pinned?"置顶":"待办"),h("span",{class:"short-title"},n.text)),noteView(n));
}

function drawMaterials(box, packs){
  const source = item => /^https:\/\//i.test(item.url || "") ?
    h("a",{href:item.url,rel:"noopener noreferrer",target:"_blank",class:"small"},"查原文 ↗") : null;
  function draft(row) {
    const old = $("#dm-prompt").value.trim();
    const context = [row.title,row.text,row.detail].filter(Boolean).join("\n");
    if (old && !old.includes(context) && !confirm("把这条材料追加到已有派活草稿？原文会保留。")) return;
    if (!old) $("#dm-mode").value="plan_first";
    openDispatchModal(old ? $("#dm-about").value : "", old.includes(context) ? old : [old,context].filter(Boolean).join("\n\n"));
  }
  function readingSection(section) {
    const rows=section.rows.filter(r=>r && typeof r.title==="string");
    const long=rows.length>6;
    const items=rows.map(row=>{
      const inner=h("div",{class:"reading-content"},h("div",{},row.text),
        row.detail?h("div",{class:"small muted"},row.detail):null,
        h("div",{class:"row"},source(row),WRITABLE?button("填入派活草稿",()=>draft(row),"link small"):null));
      return long ? h("details",{class:"reading-item"},h("summary",{},row.title),inner)
        : h("div",{class:"reading-item"},h("b",{},row.title),inner);
    });
    const empty=h("div",{class:"small muted",hidden:true},"没有匹配项，清空关键词可查看全部。");
    const search=long?h("input",{type:"search","aria-label":"搜索"+section.title,placeholder:"输入关键词筛选这组材料",
      oninput:e=>{
        const query=e.target.value.trim().toLowerCase();
        items.forEach((el,i)=>{el.hidden=![rows[i].title,rows[i].text,rows[i].detail].join(" ").toLowerCase().includes(query);});
        empty.hidden=items.some(el=>!el.hidden);
      }}):null;
    return h("details",{class:"reading-section"},h("summary",{},section.title,
      h("span",{class:"small muted"},section.caption || "")),
      section.description?h("p",{class:"small muted"},section.description):null, search,empty,items);
  }
  put(box,packs.map(pack=>h("div",{},
    h("h2",{},pack.title),h("p",{class:"small muted"},pack.description),
    pack.sections.filter(section=>Array.isArray(section?.rows)).map(readingSection))));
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
    const topic=s.direction || s.meta?.task;
    put(box,marker(topic?"当前研究方向":"研究记录","teal"),
      h("h2",{class:"result-title"},s.meta?.task || (topic?"探索中的问题":"还没有研究结果")),
      topic && topic!==s.meta?.task ? h("details",{class:"focus-background"},
        h("summary",{class:"small"},"展开研究背景"),h("p",{class:"abstract"},topic)) : null,
      h("div",{class:"card-links"},
        h("span",{class:"small muted"},"完成实验后，这里会显示主要结论与对照。"),
        button("查看实验",()=>selectTab("exps"),"link push")));
  }
  const materials=$("#materials");
  materials.hidden=!s.materials?.length;
  if(!materials.hidden) drawMaterials(materials,s.materials);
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

const expandedGroups=new Set();
const eligibleExp=r=>!["running","malformed"].includes(r.status);
function groupActions(rows,label){
  const eligible=rows.filter(eligibleExp);
  if(!WRITABLE||!eligible.length)return null;
  return button("删除"+label+"（"+eligible.length+"）",
    ()=>confirmItems(eligible,"experiments","archive"),"link remove",
    {title:"仅移出当前筛选中可回收的实验，保留任务与原问题"});
}

function experimentLines(rows, byId, scope, base, query){
  const lines=new Map();
  for(const r of rows){
    const infra=r.human?.category==="infra";
    const line=r.line||{};
    const root=infra?"infra":line.root||r.task||"loose";
    const key=infra?r.task||"loose":line.key||r.task||r.question_ref||r.kind;
    const goal=infra?"准备与自测":line.goal||r.task||"未关联主线";
    const topic=infra?(line.goal||r.task||"其他准备"):
      line.key?line.question:r.task?"待归类":r.question_ref||KIND_CN[r.kind]||"其他";
    if(!lines.has(root))lines.set(root,{goal,topics:new Map(),rows:[]});
    const group=lines.get(root);
    if(!group.topics.has(key))group.topics.set(key,{title:topic,rows:[]});
    group.rows.push(r);
    group.topics.get(key).rows.push(r);
  }
  const fold=(id,classes,heading,content,auto=false)=>{
    const el=h("details",{class:classes,"data-group":id,open:auto||expandedGroups.has(id)},heading,content);
    el.addEventListener("toggle",()=>{
      if(!query) {
        if(el.open)expandedGroups.add(id);else expandedGroups.delete(id);
      }
    });
    return el;
  };
  function entry(r){
    const panel=h("div",{class:"result-panel"});
    const info=h("summary",{},h("span",{class:"id"},r.id),
      h("span",{class:"entry-title"},displayTitle(r)),
      h("span",{class:"small muted"},dateLabel(r)),pill(r.status));
    const item=fold("entry/"+r.id,"exp-entry",info,panel);
    function populate(){
      if(item.open&&!panel.firstChild)panel.append(renderExpCard(r,byId,scope,base));
    }
    item.addEventListener("toggle",populate);
    populate();
    return h("div",{class:"exp-entry-wrap"},item,
      WRITABLE&&eligibleExp(r)?button("删除",()=>confirmItems([r],"experiments","archive"),
        "link remove",{"aria-label":"删除 "+r.id}):null);
  }
  return Array.from(lines,([root,line])=>{
    const running=line.rows.filter(x=>x.status==="running").length;
    const rounds=new Set(line.rows.map(r=>r.task).filter(Boolean));
    const label=root==="infra"?"辅助记录":root==="loose"?"独立实验":"主线 "+root;
    const meta=[line.topics.size+(root==="infra"?" 组":" 个子问题"),line.rows.length+" 项实验"];
    if(rounds.size>1&&root!=="infra")meta.unshift(rounds.size+" 批");
    if(running)meta.push(running+" 项运行中");
    const head=h("summary",{},h("span",{class:"line-tag"},label),
      h("strong",{},line.goal),h("span",{class:"small muted"},meta.join(" · ")));
    const body=h("div",{class:"exp-line-body"},
      root!=="infra" && root!=="loose" ? gradientPanel(root,EXPS) : null,
      root!=="infra" ? Array.from(rounds,tid=>resultPanel(tid,EXPS)) : null,
      h("div",{class:"row exp-line-tools"},
        /^T\d+$/.test(root)?button("查看原话与方案",()=>jump(root),"link"):null,
        h("span",{class:"small muted"},query?"仅显示搜索命中的实验":"展开子问题查看实验"),
        groupActions(line.rows,"所列实验")),
      Array.from(line.topics,([key,topic])=>{
        const groupId=root+"/"+key;
        const title=h("summary",{},h("strong",{},topic.title),
          h("span",{class:"small muted"},topic.rows.length+" 项"));
        const body=h("div",{class:"topic-content"},
          topic.rows.map(entry),topic.rows.length>1&&line.topics.size>1?
            h("div",{class:"topic-tools"},groupActions(topic.rows,"本组实验")):null);
        return fold(groupId,"exp-topic",title,body,!!query&&rows.length<=5);
      }));
    return fold(root,"exp-line",head,body,!!query&&lines.size<=3);
  });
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
    experimentInsights(r.id,EXPS),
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
    exp?"移出看板、AI 检索和时间线。相关的旧交付和专属批注一并收起，原问题保留。含权重、数组或链接的实验保留原文件，可从回收站恢复。":"从日常记录和检索中移出，保留原始档案和审批事实。";
  dialog.append(h("p",{class:irreversible?"danger-copy":""},info),
    h("div",{class:"confirm-list"},rows.map(r=>h("div",{},h("span",{class:"id"},r.id),"  ",displayTitle(r)))),
    ...(irreversible?[h("label",{class:"check-label"},"请完整输入「永久删除 "+rows[0].id+"」",input)]:[]),
    h("div",{role:"alert"}),h("div",{class:"dialog-bottom"},
      exp&&op==="archive"&&rows.length===1?button("永久删除…",()=>{
        dialog.close();confirmItems(rows,type,"purge",source);
      },"link remove"):null,button("取消",()=>dialog.close(),"btn push"),submit));
  dialog.showModal();
}

function managerList(rows,type,deleted){
  const exp=type==="experiments", target=deleted?"bin":"active", action=deleted?"restore":"archive";
  const root=h("div",{class:"collection"}), list=h("div",{class:"collection-list"});
  const search=h("input",{type:"search",placeholder:"按标题或编号搜索","aria-label":"搜索整理列表"});
  const filter=h("select",{"aria-label":"按类型筛选"},h("option",{value:""},"全部类型"));
  const kind=r=>exp?((r.human?.category||r.category)==="infra"?"准备与自测":"研究实验"):(itemKinds[r.kind]||"记录");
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
        h("label",{},WRITABLE?check:null,h("span",{},h("small",{class:"muted"},r.id,r.kept?" · 受保护文件保留在原位":exp&&deleted?" · "+r.files+" 个文件 · "+Math.ceil(r.bytes/1024)+" KB":" · "+kind(r)),
          h("span",{},displayTitle(r)))),
        WRITABLE&&deleted?button("恢复",()=>confirmItems([r],type,action,target),"link"):null,
        WRITABLE&&exp&&!r.kept?button("永久删除",()=>confirmItems([r],type,"purge",target),"link remove"):null);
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
function setupOverviewSplitter(){
  const handle=$("#overview-splitter"), grid=handle.parentElement;
  const key="rh-overview-left-percent";
  const stored=Number(readPreference(key));
  let preferred=stored>0 && stored<100 ? stored : 50;
  let value=50, min=0, max=100, width=0, drag=null;

  function show(percent){
    value=Math.max(min,Math.min(max,percent));
    grid.style.setProperty("--overview-left",String(value/100));
    const left=Math.round(value);
    handle.setAttribute("aria-valuenow",left);
    handle.setAttribute("aria-valuetext","左栏 "+left+"%，右栏 "+(100-left)+"%");
  }
  function save(percent){
    show(percent);
    preferred=value;
    savePreference(key,String(value));
  }
  function resize(){
    // Ignore height changes while opening a long review. Keep the preferred ratio on wider screens.
    const available=handle.offsetWidth ? grid.clientWidth-handle.offsetWidth : 0;
    if(width===available)return;
    width=available;
    if(!width)return;
    min=Math.min(50,Math.ceil(320/width*100));
    max=Math.max(50,Math.floor(100-340/width*100));
    handle.setAttribute("aria-valuemin",min);
    handle.setAttribute("aria-valuemax",max);
    show(preferred);
  }
  resize();
  new ResizeObserver(resize).observe(grid);

  handle.addEventListener("pointerdown",e=>{
    if(e.button!==0 || !e.isPrimary || !width)return;
    e.preventDefault();
    handle.focus({preventScroll:true});
    handle.setPointerCapture(e.pointerId);
    drag={id:e.pointerId,x:e.clientX,start:value};
    grid.classList.add("resizing");
  });
  handle.addEventListener("pointermove",e=>{
    if(drag?.id===e.pointerId && width)show(drag.start+(e.clientX-drag.x)*100/width);
  });
  function finish(e){
    if(drag?.id!==e.pointerId)return;
    drag=null;
    grid.classList.remove("resizing");
    if(e.type==="pointerup")save(value);
    else show(preferred);
  }
  for(const type of ["pointerup","pointercancel","lostpointercapture"])handle.addEventListener(type,finish);
  handle.addEventListener("dblclick",()=>save(50));
  handle.addEventListener("keydown",e=>{
    const step=e.shiftKey?10:2;
    const target={ArrowLeft:value-step,ArrowRight:value+step,Home:min,End:max,Enter:50};
    if(!Object.hasOwn(target,e.key))return;
    e.preventDefault();
    save(target[e.key]);
  });
}

function bootReader(){
  setupOverviewSplitter();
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

/* A result packet can only add commentary. It has no proposal or approval controls. */
function promptPreview(id){
  const text=h("pre",{class:"consult-raw"},"正在读取…");
  const box=h("details",{class:"reveal"},h("summary",{},"预览提示词 · 转交前请核对隐私"),text);
  box.addEventListener("toggle",async()=>{
    if(!box.open)return;
    try{text.textContent=(await api("/api/consult/"+encodeURIComponent(id))).prompt;}
    catch(e){text.textContent=e.message;}
  });
  return box;
}

function reflectionWidget(draw,data){
  const node=h("div",{"data-reflection":"true"});
  node.redraw=fresh=>{
    const open=node.firstElementChild?.open;
    put(node,draw(fresh));
    if(open&&node.firstElementChild)node.firstElementChild.open=true;
  };
  node.redraw(data);
  return node;
}

async function refreshReflections(){
  const fresh=await api("/api/reflections");
  for(const data of [EXPS,DISPATCHES])if(data)Object.assign(data,fresh);
  for(const node of document.querySelectorAll("[data-reflection]")){
    if(![...node.querySelectorAll("textarea")].some(el=>el.value.trim()))node.redraw(fresh);
  }
  SUMMARY=null;
}

/* The local assistant checks facts only: small slips are fixed in the author's words, the original kept. */
function checkNotes(c,eid){
  const fixes=(c.corrections||[]).filter(r=>r.exp===eid);
  const notes=(c.checks||[]).flatMap(k=>(k.items||[]).filter(r=>r.exp===eid&&(r.kind==="note"||(r.kind==="fact"&&!k.returned))));
  if(!fixes.length&&!notes.length)return null;
  return h("div",{class:"check-notes small"},
    fixes.map(r=>h("div",{},marker("本地助手更正","teal"),"　原文「",h("del",{},r.find),"」改为「",h("ins",{},r.replace),"」　",
      h("span",{class:"muted"},r.text))),
    notes.map(r=>h("div",{},marker(r.kind==="note"?"本地助手的不同看法":"本地助手：与记录不符"),"　",r.text)));
}
const checkLabel=c=>c.status==="checked"?"执笔方解读 · 本地助手已核对事实":c.status==="returned"?"执笔方解读 · 有读错，已退回更正":"执笔方解读 · 事实待核对";
function interpretation(c,eid){
  const row=c.analysis.items[eid];
  return h("section",{class:"interpretation"},
    c.titles?.[eid]?h("strong",{},c.titles[eid]):null,
    h("div",{class:"row"},marker(c.advisor,"teal"),h("span",{class:"small muted"},c.id+" · "+checkLabel(c)),
      button(eid,()=>navigate("exps",eid),"link push")),
    h("p",{},row.explanation),
    h("p",{},h("strong",{},"与预期相比　"),row.surprise),
    row.gradient?h("p",{class:"signal"},h("strong",{},"潜在线索　"),row.gradient):null,
    h("p",{class:"small muted"},"还不能确定　",row.limit),
    checkNotes(c,eid));
}

function resultPacket(c){
  if(c.analysis)return h("section",{class:"result-imported"},
    h("div",{class:"row"},marker("收获与小结","teal"),h("strong",{},c.advisor),h("span",{class:"small muted"},c.id+" · "+checkLabel(c))),
    h("p",{},c.analysis.summary),
    c.analysis.story?h("p",{},h("strong",{},"对论文的意义（执笔方推测）　"),c.analysis.story):null,
    checkNotes(c,"summary"),
    c.status!=="checked"?relaySlot(c,refreshReflections):null,
    h("details",{class:"reveal"},h("summary",{},"逐项查看 · "+c.experiments.length+" 项"),
      c.experiments.map(eid=>interpretation(c,eid))));
  return h("section",{class:"result-import"},
    h("div",{class:"row"},marker(c.id),h("strong",{},"执笔："+c.advisor),h("span",{class:"small"},c.experiments.join(" · "))),
    relaySlot(c,refreshReflections),promptPreview(c.id));
}

function resultPanel(tid,data){
  if(!data?.completed?.[tid]?.length)return null;
  return reflectionWidget(fresh=>{
    const packets=fresh.result_packets.filter(c=>c.task===tid).reverse();
    const size=fresh.completed[tid]?.length||0;
    const author=authorPicker();
    const make=button(packets.length?"另请一份":"请执笔方做收获与小结",async()=>{
      make.disabled=true;
      try{
        const r=await post("/api/consult/build",{task:tid,results:true,to:author.pick.value});
        await refreshReflections();
        toast(r.id+" 已生成。复制给 "+r.advisor+"，拿回整份回复即可。");
      }catch(e){alert(e.message);}finally{make.disabled=false;}
    },"btn small");
    return h("details",{class:"reflection-panel result-review"},
      h("summary",{},h("strong",{},"收获与小结"),"　"+tid+" · "+size+" 项",
        packets.length?marker(packets.some(c=>!c.analysis)?"待回贴":packets.some(c=>c.status!=="checked")?"待核对":"已核对","teal"):null),
      h("p",{class:"small muted"},"执笔方汇总本轮全部已结束的研究实验，含不符合预期和运行失败的情况，讲清发现了什么、对论文意味着什么。"+
        "本地助手只核对数字和方向：小处读错按原话就地更正，原文留档；解读不同并排给你看。"),
      packets.map(resultPacket),WRITABLE?h("div",{class:"row"},author.node,make):null);
  },data);
}

function gradientEditor(subject,waiting){
  if(!WRITABLE)return null;
  const note=h("textarea",{rows:2,maxlength:1200,placeholder:"哪一点出乎你的预料？也可留空，直接让本地 GPT 归纳。"});
  const save=async request=>{
    if(!request&&!note.value.trim()){note.focus();return;}
    write.disabled=mark.disabled=true;
    try{
      await post("/api/gradients",{subject,text:note.value.trim(),request});
      note.value="";
      await refreshReflections();
      toast(request?"已标记，本地 GPT 下次接手时归纳":"线索已归入主线");
    }catch(e){alert(e.message);}
    finally{write.disabled=false;mark.disabled=waiting;}
  };
  const write=button("保存我的线索",()=>save(false),"btn small");
  const mark=button(waiting?"已标给 GPT":"请 GPT 归纳",()=>save(true),"btn small",{disabled:waiting});
  return h("div",{class:"gradient-editor"},note,h("div",{class:"row"},write,mark,
    h("span",{class:"small muted"},"标记后等本地助手接手，无需手动抄写。")));
}

function gradientRow(g){
  return h("div",{class:"gradient-row"},
    h("div",{class:"row"},marker(g.status==="pending"?"待 GPT 归纳":g.source,"teal"),
      h("span",{class:"small muted"},g.task+" · "+g.at.slice(0,10)),
      g.exp?button(g.exp,()=>navigate("exps",g.exp),"link push"):null),
    g.title?h("strong",{},g.title):null,
    g.hint?h("div",{class:"small muted"},"标记时写下　",g.hint):null,
    g.text?h("p",{},g.text):null,g.limit?h("div",{class:"small muted"},"局限　",g.limit):null);
}

function gradientPanel(root,data){
  return reflectionWidget(fresh=>{
    const rows=(fresh.gradients||[]).filter(x=>x.line===root);
    const pending=rows.filter(g=>g.status==="pending").length;
    return h("details",{class:"reflection-panel gradient-panel"},
      h("summary",{},h("strong",{},"主线线索"),"　"+(rows.length-pending)+" 条",
        pending?marker(pending+" 条待 GPT 归纳"):null),
      h("p",{class:"small muted"},"把反常的成功、失败和没变化的结果放在一起。以下是可能的解释，尚未验证。"),
      rows.map(gradientRow),gradientEditor(root,rows.some(x=>!x.exp&&x.task===root&&x.status==="pending")));
  },data);
}

function experimentInsights(eid,data){
  if(!data||!Object.values(data.completed||{}).some(ids=>ids.includes(eid)))return null;
  return reflectionWidget(fresh=>{
    const packets=fresh.result_packets.filter(c=>c.analysis?.items?.[eid]);
    const notes=fresh.gradients.filter(g=>g.exp===eid&&!g.id.includes("#"));
    if(!WRITABLE&&!packets.length&&!notes.length)return null;
    return h("details",{class:"reflection-panel experiment-insights"},
      h("summary",{},packets.length?"顾问解读 · "+packets.length+" 份":"记录意外线索",
        notes.length?"　"+notes.length+" 条记录":null,WRITABLE?"　/　请 GPT 归纳":null),
      packets.map(c=>interpretation(c,eid)),notes.map(gradientRow),
      gradientEditor(eid,notes.some(g=>g.status==="pending")));
  },data);
}
