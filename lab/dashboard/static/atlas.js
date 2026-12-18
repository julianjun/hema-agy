"use strict";
// Local sample images are fetched only when displayed. The snapshot contains counts and row indices.
let atlas;
const atlasViews = {list:"用途总表",seg:"分割对照",cls:"分类与设备",free:"自由对照",pool:"续训池"};
const atlasKeys = slug => Object.keys(atlas?.sets || {}).filter(k=>!slug || atlas.sets[k].slug===slug);
const atlasName = k => overview.datasets.find(d=>d.slug===atlas.sets[k].slug)?.name || k;
const atlasURL = (view="list",params={}) => "#/atlas?"+new URLSearchParams({view,...params});
const atlasImg = (k,e,part) => `/api/artifact/runs/_samples/${enc(atlas.sets[k].slug)}/atlas/${enc(k)}/${e.i}-${part}.png`;
const fmtCount = n=>n.toLocaleString("en-US");
const splitNames = {train:"训练",val:"验证",test:"测试",testb:"TestB"};
const taskNames = {tri:"三类 · 背景 / 胞质 / 核",bin:"二类 · 背景 / 合并前景",five:"共同五类",label:"设备原始 14 类",two:"淋巴 / 中性粒"};
const classesZh = {basophil:"嗜碱",eosinophil:"嗜酸",lymphocyte:"淋巴",monocyte:"单核",neutrophil:"中性粒"};
const atlasOption = (value,label,selected)=>`<option value="${esc(value)}" ${selected?"selected":""}>${esc(label)}</option>`;
const atlasLink = (view,title,params={})=>`<a class="mini" href="${atlasURL(view,params)}">${esc(title)} ${icon("arrow")}</a>`;
const atlasTable = (labels,body)=>`<div class="table-wrap"><table><thead><tr>${join(labels.map(s=>`<th>${esc(s)}</th>`))}</tr></thead><tbody>${body}</tbody></table></div>`;
const atlasTotal = (a)=>Object.values(a).reduce((x,y)=>x+y,0);
const atlasSplit = (k,s)=>k==="Ra" && s==="test"?"TestA":splitNames[s];

function atlasEntry(slug) {
  const keys=atlasKeys(slug);
  if(!keys.length) return "";
  return section("两轮实际用法",`<div class="row">${join(keys.map(k=>atlasLink("one",k+" · "+atlas.sets[k].form,{k})))}
    ${atlasLink("list","用途总表")}</div><small>查看各版本的分组、输入图、处理步骤和跨域方向。</small>`);
}

function atlasIndex(pool) {
  const keys=atlasKeys().filter(k=>!pool||atlas.sets[k].pool);
  if(pool) keys.sort((a,b)=>atlas.sets[b].pool-atlas.sets[a].pool);
  const tags=["全部","分割","分类","按框裁图","视野","仅续训","开发验证","重染模板","属性"];
  const info=pool?
    `<b>13 个来源 · 100,023 张</b>　B0、M1–M4 共用同一批图。训练按整池随机打乱后依次取图。M1 重染先在其他来源中等概率选库，再选该库的有效供体，供体机会与库大小不成比例。<p>单细胞与整幅视野都先变成 224²。D1、Nu、KRD 从 512² 缩小，其余复用 224² 或从发布图缩放。随后随机取面积 32%–100% 的两幅视图，缩回 224²，随机翻转、旋转和调色。图中展示随机增强之前的输入。</p>`:
    `<b>23 个数据集 · ${keys.length} 个输入版本</b>　同库不同用法分行列出。选简称看同一样本处理前后，选跨域方向对照两侧。${atlasLink("seg","查看分割对照")}`;
  return `<div class="stack"><div class="card atlas-info">${info}</div>
    ${pool?"":atlasMatrix()}<div class="row"><input type="search" id="atlas-search" placeholder="搜库名、简称、轮次、任务或处理，例如 R001 E2、FOV、裁图">
    ${pool?"":`<select id="atlas-tag" aria-label="按用途筛选">${join(tags.map(t=>atlasOption(t,t,false)))}</select>`}
    <small id="atlas-count">${keys.length} 个版本</small></div><div class="atlas-list">${join(keys.map(k=>{
      const v=atlas.sets[k], t=v.splits.train, e=t.examples[0];
      const tags=[v.form,v.kind,v.pool?"续训":"",v.form.includes("视野")||v.form==="多细胞图块"?"FOV":"",v.roles.some(r=>r.includes("E1–E3"))?"R002 E2 R002 E3":""].filter(Boolean);
      const search=[k,atlasName(k),v.slug,v.process,v.note,...tags,...v.roles].join(" ");
      const n=v.pool;
      return `<article class="card atlas-row" data-atlas-search="${esc(search)}" data-kind="${v.kind}">
        <a class="atlas-pic" href="${atlasURL("one",{k})}"><img loading="lazy" src="${atlasImg(k,e,t.area?"mask":"cache")}" alt="${esc(k)} 样本"></a>
        <div><a href="${atlasURL("one",{k})}"><h3>${esc(k)} · ${esc(atlasName(k))}</h3></a>
        <div class="row">${pill(v.form,"gemini")}${pill(v.kind,"codex")}${n?pill("续训 "+fmtCount(n),"running"):""}</div>
        <small>${pool?`供体 ${fmtCount(v.donors)} 张 · 池占比 ${(100*n/100023).toFixed(2)}%`:join(Object.entries(v.splits).map(([s,g])=>`${atlasSplit(k,s)} ${fmtCount(g.n)}　`))+(t.width?"框":"")}</small>
        ${pool?bar(100*n/100023):""}</div>
        <div>${pool?esc(v.note):join(v.roles.map(s=>`<div>${esc(s)}</div>`))}<small>${esc(v.process)}</small></div>
        <div class="row">${atlasLink("one","看处理",{k})}${atlasDirectionLink(k)}</div></article>`;
    }))}</div></div>`;
}
function atlasDirectionLink(k) {
  const e=atlas.edges.find(e=>e.src===k||e.dst===k);
  return e?atlasLink(e.table==="dense"?"seg":"cls","看跨域",{k}):atlasLink("free","并排看",{k});
}
function atlasStats(k,s,task) {
  const v=atlas.sets[k],g=v.splits[s], n=g.n;
  const percent=x=>`${(100*x/n).toFixed(1)}%`;
  const size=`最常见原尺寸 ${g.size}（${fmtCount(g.common)} 条）`;
  if(g.area) return `<div class="atlas-stats"><strong>前景占比中位数 ${g.area[1]}%</strong> · 中间 80% 为 ${g.area[0]}%–${g.area[2]}%
    ${bar(g.area[1])}<small>触边 ${g.edge}/${n}（${percent(g.edge)}） · 多块 ${g.multi}/${n} · 空标 ${g.blank} 张
    ${g.nucleus[1]>0?` · 核占图中位数 ${g.nucleus[1]}%`:""}<br>${size}</small></div>`;
  let str=g.width?`${fmtCount(g.parents)} 张母图 · 裁图宽高中位数 ${g.width[1]} × ${g.height[1]} 像素<br>`:"";
  if(g.labels){
    const mapped=task==="two"?Object.fromEntries(Object.entries(g.five).filter(([l])=>["lymphocyte","neutrophil"].includes(l))):g.five;
    const five=atlasTotal(mapped);
    str+=`原标签 ${Object.keys(g.labels).length} 类${five?` · ${task==="two"?"两类":"共同五类"} ${fmtCount(five)} / ${fmtCount(n)}`:""}`;
    str+=fold("逐类数量与映射",atlasTable(["原标签","数量","对应类别"],join(Object.entries(g.labels).map(([l,num])=>{
      const target=g.mapping[l];
      return `<tr><td>${esc(l)}</td><td>${fmtCount(num)}</td><td>${esc(k.includes("X_")?"原类保留":mapped[target]?classesZh[target]:"不入此映射")}</td></tr>`;
    }))));
  }
  return `<div class="atlas-stats"><small>${size}</small><div>${str}</div></div>`;
}
function atlasExample(k,s,task,index=0) {
  const g=atlas.sets[k].splits[s];
  let examples=g.examples;
  if(task==="five") examples=examples.filter(e=>e.five);
  if(task==="two") examples=examples.filter(e=>["lymphocyte","neutrophil"].includes(e.five));
  const e=examples[index] || examples[0];
  const opts=examples.map((a,j)=>atlasOption(j,g.area?`${["中位附近","较小 · P10","较大 · P90","最小","最大"][j]} · ${a.area}%`:
    a.label?`${a.label} ${classesZh[a.five]||""}`:`样本 ${j+1}`,a===e));
  const pics=[["raw",e.box.length?"原图与裁剪范围":"发布图"],["cache",g.area?"512² 缓存":"224² 输入"]];
  const tri=["D1","D2","RG","WB"].includes(k);
  if(g.area){
    const mode=task==="bin"&&tri?"bin":"mask";
    pics.push([mode,"真值叠加"],[mode+"Only","真值"]);
  }
  const gallery=arr=>`<div class="gallery atlas-gallery">${join(arr.map(([part,title])=>thumbnail(atlasImg(k,e,part),title,`${k} · #${e.i}`)))}</div>`;
  const [l,t,r,b]=e.box;
  return `<div class="atlas-example" data-key="${enc(k)}" data-split="${s}" data-task="${task}">
    <div class="row"><select aria-label="${esc(k)} 更换样本" class="atlas-sample">${join(opts)}</select>
    <small>#${e.i}　${e.size}${e.box.length?` → ${r-l}×${b-t} → 224²`:""}</small></div>
    ${gallery(pics)}
    ${e.box.length?`<small>绿框为实际裁区，左上 (${l}, ${t}) 至右下 (${r}, ${b})，不含右、下端点。</small>`:""}
    ${g.area?`<small>${tri&&task!=="bin"?"橙色为胞质，蓝色为核":"橙色为前景"}，深色为背景。图按显示区域缩放，点图放大。</small>`:""}
    ${k==="WB"?fold("看原六类标签",gallery([["six","六类叠加"],["sixOnly","六类真值"]])+"<small>橙色胞质、蓝色核、绿色血小板、红色红细胞、米色空泡、深色背景。</small>"):""}
    ${tri&&task==="bin"?fold("看合并前的核与胞质",gallery([["mask","三类叠加"],["maskOnly","三类真值"]])):""}
    </div>`;
}
function atlasPanel(k,s,title,task="all") {
  const v=atlas.sets[k],g=v.splits[s];
  return `<article class="card atlas-panel"><div class="row">${pill(title,"codex")}${pill(v.form)}
    <small>${atlasSplit(k,s)} ${fmtCount(g.n)} ${g.width?"框":"张"}</small></div>
    <h2><a href="${atlasURL("one",{k,s})}">${esc(k)} · ${esc(atlasName(k))}</a></h2>
    ${atlasExample(k,s,task)}${atlasStats(k,s,task)}
    <p>${esc(v.process)}</p><p>${esc(v.note)}</p>
    ${k==="BM49"?notice("4 张训练图、1 张测试图在清单中没有多边形。选「最小」可查全背景真值，不能据此认定图里没有细胞。"):""}
    ${k==="RG"?notice("R002 续训用的 Ra 分类图与这里的分割图有同名样本。跨任务的两组分数不能当成彼此独立的证据。"):""}
    ${v.pool?pill(`R002 续训用过该版本 ${fmtCount(v.pool)} 张`,"warn"):pill("此版本未直接进 R002 续训池")}
    ${v.group?`<small>按${v.group}核对，训练侧 ${fmtCount(v.trainGroups)} 组，留出侧 ${fmtCount(v.heldGroups)} 组，未发现同组跨侧。未证明患者独立。</small>`:""}
    <div><a href="#/data/${enc(v.slug)}">数据集笔记与研究员判断 →</a></div></article>`;
}
function atlasPicker(id,k,keys=atlasKeys()) {
  return `<select id="${id}" aria-label="选择输入版本">${join(keys.map(x=>atlasOption(x,`${x} · ${atlasName(x)}`,x===k)))}</select>`;
}
function atlasSplitPicker(k,s,id) {
  return `<select id="${id}" aria-label="选择划分">${join(Object.entries(atlas.sets[k].splits).map(([x,g])=>atlasOption(x,`${atlasSplit(k,x)} ${fmtCount(g.n)}`,x===s)))}</select>`;
}
function atlasScores(e) {
  const seg=e.table==="dense", tri=e.task==="tri";
  const labels=seg?["模型","mIoU","背景 IoU",...(tri?["胞质 IoU","核 IoU"]:["前景 IoU"]),"低分样例"]:["模型","宏平均 F1"];
  const rows=join(Object.entries(e.scores).map(([m,metrics])=>{
    const dir=["B0","M1","M2","M3","M4"].includes(m)?`${atlas.night}/${m}/dense`:`${atlas.dense}/${m}`;
    const file=`/api/artifact/${dir}/${e.src}_${e.dst}_${e.task}_full_0_worst.png`;
    return `<tr><td>${esc(m)}</td>${join(metrics.map(x=>`<td>${x.toFixed(2)}</td>`))}
      ${seg?`<td><a data-media href="${esc(file)}" title="${esc(m)} · ${esc(e.src)} → ${esc(e.dst)} · 输入、真值、预测">看预测</a></td>`:""}</tr>`;
  }));
  return section(`同一方向的九模型结果　${pill("测试 "+fmtCount(e.n),"running")}`,`<p>${seg?"mIoU 含背景，分列显示各类重叠率。样例从左到右是输入、真值、预测，按各模型自身的前景 Dice 从低到高选取。":"仅列原色、线性分类头的宏平均 F1，类别等权。"} 单位为 %。前四行沿用 R001，后五行来自 R002。</p>${atlasTable(labels,rows)}
    <small>表源　${esc(atlas.verified)}/${e.table}.csv</small>`);
}
function atlasGuide(){
  return fold("如何读这些统计与样图",`<p>原图指库里发布的文件，长边超过 1,050 像素时预览缩小。右侧或下方的缓存来自当次运行，保留缩放后的像素，未画入随机增强与归一化。所有方形缩放均直接拉伸，未补边。分割模型中 DINOv3 和 ResNet50 用 512，Red224 用 224，其他用 448。图像用双三次，掩膜用最近邻。没有像素到微米的统一标定。</p>
    <p>分割统计用每张 512² 真值，三类先合并核和胞质。前景占比取逐图中位数与第 10、90 百分位。触边指至少一个前景像素在图边。多块指至少两块各 ≥256 像素的八连通前景，斜角相连也算连通。块数不能当细胞数。样本按占比分位取近邻，与模型分数无关。轮廓粗细需结合原分辨率与真值看，未复标，无法单独量化标注误差。</p>
    <p>分类按类别取清单中的首例，最多八个类别。续训专用库取池中前三张。# 为清单从零开始的行号。库内少样本分类每类取 5 张，分割共取 5 张非空图覆盖前景，种子 17、37、57。缺验证集时一般从训练母图预留约 12% 选参。没有患者标识时不能保证患者隔离。</p>
    <p>另按 512² RGB 缓存的完整像素哈希核对，28 个分割方向均未发现源训练与目标留出完全相同。分类方向按原图像素哈希或相同设备体系的视野号核对。RG 用文件名、BM49 用目录分组。这些检查不能排除近重复或患者重叠。</p>
    <p>零样本指分类头或分割头只在源侧拟合，基础模型可能见过目标来源。续训标记只覆盖 R002 自建池。Ace 与 WB 共享母图，D1 和 D2 来自同一仓库。结果不能单凭掉点归因给染色、标注或模型。</p>
    <small>核对脚本　exp/R001/{data,sources,full,dense,classify,matrix}.py　exp/R002/{pool,stream,exam,atlas}.py</small>`);
}
function atlasView(params) {
  if(!atlas) return empty("当前课题没有这两轮的数据集记录");
  const view=Object.hasOwn(atlasViews,params.get("view"))?params.get("view"):params.get("view")==="one"?"one":"list";
  const k=atlasKeys().includes(params.get("k"))?params.get("k"):"WB";
  const v=atlas.sets[k];
  let html=heading("实验数据核对","R001  /  R002　·　2026-12-18",'<a href="#/data">全部数据集 →</a>')+
    `<div class="tabs">${join(Object.entries(atlasViews).map(([key,label])=>`<a class="${view===key?"on":""}" href="${atlasURL(key)}">${label}</a>`))}
    ${view==="one"?`<a class="on" href="${atlasURL("one",{k})}">${esc(k)}</a>`:""}</div>`;
  if(view==="list"||view==="pool") return html+atlasIndex(view==="pool");
  const pick=(k,s)=>Object.hasOwn(atlas.sets[k].splits,s)?s:"train";
  const s=pick(k,params.get("s"));
  const edges=atlas.edges;
  const controls=(k,s,side)=>`<div class="row">${atlasPicker("atlas-k"+side,k)}${atlasSplitPicker(k,s,"atlas-s"+side)}</div>`;
  if(view==="one"){
    const related=edges.filter(e=>e.src===k||e.dst===k);
    const refs=join(related.map(e=>atlasLink(e.table==="dense"?"seg":"cls",atlasPairName(e),{pair:edges.indexOf(e)})));
    return html+`<div class="stack">${controls(k,s,"")}<div class="columns">${atlasPanel(k,s,"输入版本")}
    <div class="stack">${section("承担的任务",join(v.roles.map(r=>`<div class="entry">${esc(r)}</div>`))+
      (v.pool?`<p>续训 ${fmtCount(v.pool)} 张，M1 可选供体 ${fmtCount(v.donors)} 张。${atlasLink("pool","看抽样")}</p>`:"")+
      `<small>清单　${esc(v.path)}</small>`)}
      ${section("实测方向",`<div class="row">${refs||"未列入跨域评测表"}${atlasLink("free","自由对照",{k,s})}</div>`)}
      ${atlasGuide()}</div></div></div>`;
  }
  if(view==="free"){
    const t=atlasKeys().includes(params.get("t"))?params.get("t"):"KRD",u=pick(t,params.get("u")||"test");
    const direct=edges.filter(e=>e.src===k&&e.dst===t&&e.split===u&&s==="train");
    return html+`<div class="stack"><div class="columns">${controls(k,s,"")}${controls(t,u,"2")}</div>
      <div class="row">${pill("仅并排查看","warn")}${direct.length?join(direct.map(e=>atlasLink(e.table==="dense"?"seg":"cls",atlasPairName(e),{pair:edges.indexOf(e)}))):"此组合未匹配到这三张跨域表中的有向记录。"}<small>核对范围为分割、迁移矩阵和分类基线。自由对照保留各自标签。</small></div>
      <div class="columns">${atlasPanel(k,s,"左侧")}${atlasPanel(t,u,"右侧")}</div>${atlasGuide()}</div>`;
  }
  const seg=view==="seg";
  const available=edges.filter(e=>(e.table==="dense")===seg);
  const chosen=edges[Number(params.get("pair"))];
  const e=params.has("pair")&&available.includes(chosen)?chosen:
    (params.has("k")&&available.find(e=>e.src===k||e.dst===k))||available.find(e=>seg?e.src==="WB"&&e.dst==="KRD":e.dst==="Cyto");
  const reverse=available.find(x=>x.src===e.dst&&x.dst===e.src&&x.table===e.table&&x.task===e.task&&x!==e&&e.src!==e.dst);
  const a=atlas.sets[e.src], b=atlas.sets[e.dst], train=a.splits.train, test=b.splits[e.split];
  const intro=seg?"三类只在 WB、RG、D1、D2 之间互测。二类只在这四个版本与 Nu、KRD 之间双向测。BM49 和 BBBC 只做库内。":
    "矩阵为六库互测、设备与倍率、Ra 两类专项。基线是另外一张结果表。同一方向可在两张表中出现，TestA 是库内参照。";
  const compare=seg?`前景占比中位数 ${train.area[1]}% → ${test.area[1]}%，触边 ${train.edge}/${train.n} → ${test.edge}/${test.n}。${e.task==="bin"?"两侧都只判前景和背景，不能从该分数判断核与胞质分界。":"两侧都分核与胞质，原始像素尺度和画法可能不同。"}`:
    `${a.form} → ${b.form}。${e.task==="five"?"只计能映射到共同五类的样本。":e.task==="two"?"训练只取淋巴和中性粒，测试也按两类计。":"按框分类，保留 none 类。"}${train.width||test.width?"框外扩的像素数相同，保留的相对背景比例会随框尺寸变化。":""}`;
  return html+`<div class="stack"><div class="card atlas-info"><div class="row">
    <select id="atlas-pair" aria-label="已测方向">${join(available.map(x=>atlasOption(edges.indexOf(x),atlasPairName(x),x===e)))}</select>
    ${reverse?atlasLink(view,"反向",{pair:edges.indexOf(reverse)}):pill("此表未测反向")}
    ${pill(taskNames[e.task],"gemini")}${pill("目标计分 "+fmtCount(e.n)+(test.width?" 框":" 张"),"codex")}</div>
    <p>${compare}</p><small>${intro}</small></div>
    <div class="columns">${atlasPanel(e.src,"train","源侧 · 拟合",e.task)}${atlasPanel(e.dst,e.split,"目标侧 · 评估",e.task)}</div>
    ${seg?atlasMatrix():""}${atlasScores(e)}${atlasGuide()}</div>`;
}
function atlasPairName(e){
  const group=e.table==="dense"?(e.task==="tri"?"三类":"二类"):e.table==="transfer"?"矩阵":"基线";
  return `${group}　${e.src} → ${e.task==="two"?atlasSplit(e.dst,e.split):e.dst}`;
}
document.addEventListener("input",e=>{
  if(!["atlas-search","atlas-tag"].includes(e.target.id)) return;
  const q=$("#atlas-search").value.trim().toLowerCase(),tag=$("#atlas-tag")?.value;
  let n=0;
  for(const el of $$("[data-atlas-search]")){
    const data=el.dataset.atlasSearch;
    el.hidden=!data.toLowerCase().includes(q)||!!(tag&&tag!=="全部"&&!(["分类","分割","仅续训"].includes(tag)?el.dataset.kind===tag:data.includes(tag)));
    if(!el.hidden)n++;
  }
  $("#atlas-count").textContent=n?n+" 个版本":"没有匹配的版本";
});
document.addEventListener("change",e=>{
  const el=e.target;
  if(el.classList.contains("atlas-sample")){
    const box=el.closest(".atlas-example"),d=box.dataset;
    box.outerHTML=atlasExample(d.key,d.split,d.task,Number(el.value));
  } else if(el.id==="atlas-pair"){
    location.hash=atlasURL(atlas.edges[el.value].table==="dense"?"seg":"cls",{pair:el.value});
  } else if(/^atlas-[ks]2?$/.test(el.id)){
    const free=!!$("#atlas-k2");
    const next={k:$("#atlas-k").value,s:$("#atlas-s").value};
    if(free) Object.assign(next,{t:$("#atlas-k2").value,u:$("#atlas-s2").value});
    location.hash=atlasURL(free?"free":"one",next);
  }
});
function atlasMatrix(){
  const keys=atlasKeys().filter(k=>atlas.sets[k].kind==="分割");
  const body=join(keys.map(k=>{
    const v=atlas.sets[k],t=v.splits.test;
    const cells=join(keys.map(dst=>{
      const i=atlas.edges.findIndex(e=>e.table==="dense"&&e.src===k&&e.dst===dst);
      if(i<0) return `<td>${k===dst?`<a href="${atlasURL("one",{k})}">库内</a>`:"—"}</td>`;
      const label=atlas.edges[i].task==="tri"?"三类":"二类";
      return `<td><a href="${atlasURL("seg",{pair:i})}" title="${k} → ${dst}">${pill(label,label==="三类"?"gemini":"codex")}</a></td>`;
    }));
    return `<tr><td><a href="${atlasURL("one",{k})}">${k}</a></td>${cells}
      <td>${t.area[1]}%${bar(t.area[1])}</td><td>${t.edge}/${t.n}</td><td>${t.multi}/${t.n}</td></tr>`;
  }));
  return fold("分割全表 · 点格子看 28 个实测方向",`<small>行是拟合来源，列是测试目标。横线表示没有该方向的零样本记录。最右三列统计行名所指版本的测试图，前景占比取中位数。</small><div class="atlas-matrix">${atlasTable(["源 ↓ / 目标 →",...keys,"前景","触边","多块"],body)}</div>`);
}
