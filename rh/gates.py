"""Executable gates: turn research principles into PASS/FAIL checks."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import ledger, records
from .util import RHError, as_list, read_doc

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"
SHELL_PHRASES = re.compile(r"首次将|首次把|第一个将|first to (apply|introduce|use)|we are the first|introduce .* into|搬到|迁移到医学", re.I)


class Report:
    def __init__(self, name: str):
        self.name = name
        self.items: List[Dict[str, str]] = []

    def add(self, level: str, msg: str) -> None:
        self.items.append({"level": level, "msg": msg})

    def ok(self, cond: bool, msg_ok: str, msg_fail: str, level: str = FAIL) -> bool:
        self.add(PASS if cond else level, msg_ok if cond else msg_fail)
        return cond

    @property
    def passed(self) -> bool:
        return not any(i["level"] == FAIL for i in self.items)

    def as_dict(self) -> Dict[str, Any]:
        return {"gate": self.name, "passed": self.passed, "items": self.items}


def _exists(project: Path, rid: str) -> bool:
    if rid.startswith("CARD:"):
        from . import cards

        try:
            cards.card_path(rid)
            return True
        except RHError:
            return False
    try:
        if rid.startswith("EXP-"):
            ledger.find_exp(project, rid)
        else:
            records.find_record(project, rid)
        return True
    except RHError:
        return False


def _decided(project: Path, did: Optional[str]) -> bool:
    if not did or not str(did).startswith("D"):
        return False
    try:
        meta, _, _ = records.load(project, str(did))
    except RHError:
        return False
    return meta.get("status") == "decided"


def _decisions_about(project: Path, rid: str) -> List[str]:
    """Decided human decisions whose `related` field names this record."""
    return [d["id"] for d in records.list_records(project, "decision", status="decided")
            if rid in as_list(d.get("related"))]


# ─── charter ───────────────────────────────────────────────────────────────

def gate_charter(project: Path) -> Report:
    r = Report("charter")
    p = Path(project) / "research" / "project.md"
    if not r.ok(p.is_file(), "research/project.md 存在", "缺少 research/project.md"):
        return r
    m, _ = read_doc(p)
    exploring = str(m.get("stage_mode") or "focused").strip() == "exploring"
    s = lambda k: str(m.get(k) or "").strip()  # noqa: E731
    has_dir = bool(s("task") or s("current_direction") or s("rough_idea") or as_list(m.get("interests")))
    if exploring:
        r.ok(has_dir, "探索期：已有方向线索（task/current_direction/rough_idea/interests）",
             "探索期也需要一个起点：在 interests / rough_idea / current_direction 中至少写一句大白话")
    else:
        r.ok(bool(s("task")), "已写明任务", "task 为空：用一句话写清楚要解决的任务")
    rq = as_list(m.get("research_questions"))
    if exploring and not rq:
        r.add(WARN, "探索期：研究问题暂缺（正常）。进入方法设计前需收敛到 1–2 条，并把 stage_mode 改为 focused")
    else:
        r.ok(1 <= len(rq) <= 2, "研究问题 %d 条（≤2）" % len(rq),
             "research_questions 应为 1–2 条可证伪问题（当前 %d 条）" % len(rq))
    r.ok(bool(as_list(m.get("target_venues"))), "目标会议已设定", "target_venues 为空")
    ct = m.get("contribution_type")
    if exploring and ct in (None, "", "undecided"):
        r.add(WARN, "贡献类型未定（探索期允许）：method / dataset / benchmark / analysis 越早定越好")
    else:
        r.ok(ct in ("method", "dataset", "benchmark", "analysis"), "贡献类型：%s" % ct,
             "contribution_type 需为 method/dataset/benchmark/analysis")
    r.ok(bool(s("compute")), "算力约束已写", "compute 为空：写清算力，Agent 才不会设计跑不动的实验", WARN)
    r.ok(bool(s("advisor_requirements") or s("graduation_requirements")), "导师/毕业要求已写",
         "advisor_requirements / graduation_requirements 为空：写下来，避免方向白做", WARN)
    r.ok(bool(as_list(m.get("datasets"))), "数据集已列出", "datasets 为空", WARN)
    r.ok(bool(as_list(m.get("metrics"))), "指标已列出", "metrics 为空", WARN)
    return r


# ─── baseline ──────────────────────────────────────────────────────────────

ALIGN_STATES = ("一致", "必要适配", "不一致", "未知")


def parse_alignment_table(body: str) -> List[Dict[str, str]]:
    rows = []
    header = None
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            header = None  # a table ends at the first non-table line
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if "一致性" in cells:
                header = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append(dict(zip(header, cells)))
    return rows


def gate_baseline(project: Path, name: str) -> Report:
    r = Report("baseline:%s" % name)
    p = Path(project) / "research" / "baselines" / name / "config_alignment.md"
    if not r.ok(p.is_file(), "config_alignment.md 存在", "缺少 research/baselines/%s/config_alignment.md" % name):
        return r
    m, body = read_doc(p)
    rows = parse_alignment_table(body)
    r.ok(len(rows) >= 6, "对齐表 %d 项" % len(rows), "对齐表少于 6 项（至少：分辨率、预处理、归一化、数据划分、评价协议、学习率策略）")
    unknown = [x.get("项目", "?") for x in rows if x.get("一致性") == "未知"]
    bad = [x.get("项目", "?") for x in rows if x.get("一致性") == "不一致"]
    adapt = [x.get("项目", "?") for x in rows if x.get("一致性") == "必要适配"]
    invalid = [x.get("项目", "?") for x in rows if x.get("一致性") not in ALIGN_STATES]
    r.ok(not invalid, "一致性取值合法", "一致性取值必须是 %s：%s" % ("/".join(ALIGN_STATES), ", ".join(invalid)))
    r.ok(not unknown, "无“未知”项", "仍有未核对项：%s" % ", ".join(unknown))
    r.ok(not bad, "无“不一致”项", "存在配置漂移（会制造假痛点）：%s" % ", ".join(bad))
    if adapt:
        r.ok(_decided(project, m.get("adaptations_ack")), "必要适配已由人类确认（%s）" % m.get("adaptations_ack"),
             "必要适配 %s 需要人类确认：rh decide new … 后在 frontmatter 写 adaptations_ack: Dxxx" % ", ".join(adapt))
    verdict = m.get("verdict")
    r.ok(verdict in ("REPRODUCED", "PARTIAL", "FAILED", "PENDING"), "复现判定：%s" % verdict,
         "frontmatter.verdict 需为 REPRODUCED/PARTIAL/FAILED/PENDING")
    exps = as_list(m.get("repro_exps"))
    ok_exps = []
    for e in exps:
        try:
            em = ledger.load_meta(project, e)
            if em.get("status") == "succeeded":
                ok_exps.append(e)
        except RHError:
            pass
    r.ok(bool(ok_exps), "复现实验已登记：%s" % ", ".join(ok_exps), "repro_exps 中没有成功的已登记实验（rh exp …）")
    pm, om, tol = m.get("paper_metric"), m.get("our_metric"), m.get("tolerance")
    if verdict == "REPRODUCED":
        if all(isinstance(x, (int, float)) for x in (pm, om, tol)):
            r.ok(abs(float(om) - float(pm)) <= float(tol), "复现差距 %.4g 在容差 %.4g 内" % (abs(om - pm), tol),
                 "复现差距 %.4g 超出容差 %.4g，不能判 REPRODUCED" % (abs(om - pm), tol))
        else:
            r.add(FAIL, "REPRODUCED 需要数值型 paper_metric / our_metric / tolerance")
    elif verdict == "PARTIAL":
        r.ok(_decided(project, m.get("accepted_by")), "PARTIAL 已由人类接受（%s）" % m.get("accepted_by"),
             "PARTIAL 复现只有经人类决策接受（accepted_by: Dxxx）才能作为对比基准")
    else:
        r.add(FAIL, "判定为 %s：不得作为对比基准" % verdict)
    return r


# ─── idea ──────────────────────────────────────────────────────────────────

def gate_idea(project: Path, idea_id: str) -> Report:
    r = Report("idea:%s" % idea_id)
    m, body, _ = records.load(project, idea_id)
    pain = as_list(m.get("pain"))
    r.ok(bool(pain) and all(_exists(project, x) for x in pain) and all(x.startswith(("OBS-", "EXP-")) for x in pain),
         "痛点锚定在已存在的诊断证据：%s" % ", ".join(pain),
         "pain 必须引用已存在的 OBS/EXP（禁止凭空痛点）")
    hs = as_list(m.get("grounded_by"))
    r.ok(bool(hs) and all(_exists(project, x) for x in hs), "关联假设：%s" % ", ".join(hs),
         "grounded_by 必须引用至少一个已存在的假设 H")
    supported = []
    for h in hs:
        try:
            hm, _, _ = records.load(project, h)
            if hm.get("status") == "supported":
                supported.append(h)
        except RHError:
            pass
    for field, label in (("assumption", "被打破的隐含假设"), ("mechanism", "核心机制"),
                         ("abstraction", "去术语化抽象"), ("why_naive_fails", "为什么直接套用现有方法必然失效"),
                         ("transferable_insight", "可迁移洞察")):
        r.ok(len(str(m.get(field) or "").strip()) >= 10, "%s 已写明" % label, "%s 缺失或过于空泛（%s）" % (label, field))
    nw = as_list(m.get("nearest_work"))
    lit = as_list(m.get("lit_logs"))
    lit_dir = Path(project) / "research" / "lit"
    missing_lit = [x for x in lit if not (lit_dir.is_dir() and any(p.name == x or p.name.startswith(str(x) + "-") for p in lit_dir.iterdir()))]
    r.ok(bool(nw) or (bool(lit) and not missing_lit), "已对照最近工作 / 检索日志",
         "nearest_work 为空且检索日志不存在%s：没查文献不能过门禁" % ((" (" + ", ".join(missing_lit) + ")") if missing_lit else ""))
    if lit and not missing_lit:
        from .lit.search import coverage

        cov = coverage(project, idea_id)
        for it in cov.items:  # lazy search blocks PURSUE; earlier verdicts only get a warning
            if it["level"] == FAIL:
                r.add(FAIL if m.get("verdict") == "PURSUE" else WARN, "检索覆盖：" + it["msg"])
    text = " ".join(str(m.get(k) or "") for k in ("title", "mechanism")) + " " + body[:2000]
    if SHELL_PHRASES.search(text):
        r.add(WARN, "检测到“首次将 X 用于 Y”式表述：请确认贡献不是纯套壳，而是揭示了直接套用为何失效")
    if str(m.get("mechanism") or "").count("+") >= 2:
        r.add(WARN, "机制里出现 ≥3 个模块相加：请确认存在递进因果链，而不是 A+B+C 缝合")
    v = m.get("verdict")
    r.ok(v in ("pending", "PURSUE", "REFINE", "PROBE", "ABANDON"), "判定：%s" % v, "verdict 取值非法")
    if v == "PURSUE":
        r.ok(bool(supported), "PURSUE 有 supported 假设支撑：%s" % ", ".join(supported),
             "PURSUE 需要至少一个 status=supported 的假设（先跑最小探针）")
    if v in ("PURSUE", "ABANDON"):
        ds = _decisions_about(project, idea_id)
        r.ok(bool(ds), "判定 %s 由人类拍板：%s" % (v, ", ".join(ds)),
             "%s 必须由人类拍板：rh decide new … --related %s，然后 rh decide resolve" % (v, idea_id),
             FAIL if v == "PURSUE" else WARN)
    if v == "ABANDON":
        r.ok(bool(str(m.get("equivalent_work") or "").strip()), "ABANDON 给出了等价已发表工作",
             "ABANDON 必须给出已核验的完全等价已发表工作（equivalent_work）；相近方向不构成否决理由")
    return r


# ─── method ────────────────────────────────────────────────────────────────

def gate_method(project: Path) -> Report:
    r = Report("method")
    d = Path(project) / "research" / "method"
    p = d / "METHOD.md"
    if not r.ok(p.is_file(), "METHOD.md 存在", "缺少 research/method/METHOD.md"):
        return r
    m, _ = read_doc(p)
    idea = m.get("idea")
    if r.ok(bool(idea) and _exists(project, str(idea)), "基于 Idea %s" % idea, "frontmatter.idea 必须指向已存在的 I 记录"):
        im, _, _ = records.load(project, str(idea))
        r.ok(im.get("verdict") == "PURSUE", "Idea 判定为 PURSUE", "Idea %s 判定为 %s，未通过 idea-gate" % (idea, im.get("verdict")))
    mods = m.get("modules") or []
    r.ok(isinstance(mods, list) and 1 <= len(mods) <= 4, "模块数 %d（1–4）" % len(mods) if isinstance(mods, list) else "",
         "modules 需为 1–4 个（模块越多越要证明每个都必要）")
    names = []
    for i, mod in enumerate(mods if isinstance(mods, list) else []):
        if not isinstance(mod, dict):
            r.add(FAIL, "modules[%d] 格式错误" % i)
            continue
        n = mod.get("name", "modules[%d]" % i)
        names.append(n)
        addr = as_list(mod.get("addresses"))
        r.ok(bool(addr) and all(_exists(project, a) for a in addr), "%s → 针对 %s" % (n, ", ".join(addr)),
             "%s 没有对应已存在的 OBS/H/EXP 短板（addresses）" % n)
        if i > 0:
            r.ok(bool(str(mod.get("builds_on") or "").strip()), "%s 承接：%s" % (n, mod.get("builds_on")),
                 "%s 缺少 builds_on：说明它针对前一步暴露的哪个短板（禁止平铺缝合）" % n)
        r.ok(bool(str(mod.get("expected_effect") or "").strip()), "%s 预期效果已写" % n, "%s 缺少 expected_effect" % n, WARN)
    fw = d / str(m.get("framework") or "framework.mmd")
    if r.ok(fw.is_file(), "逻辑闭环图 %s 存在" % fw.name, "缺少逻辑闭环图（research/method/framework.mmd）"):
        t = fw.read_text(encoding="utf-8")
        for n in names:
            r.ok(n in t, "图中包含模块 %s" % n, "图中缺少模块 %s：图画不进去说明逻辑没闭环" % n, WARN)
    plan = d / "EXPERIMENT_PLAN.md"
    if r.ok(plan.is_file(), "EXPERIMENT_PLAN.md 存在", "缺少 EXPERIMENT_PLAN.md"):
        t = plan.read_text(encoding="utf-8")
        for n in names:
            r.ok(re.search(r"(w/o|without|去掉|移除)\s*`?%s" % re.escape(n), t, re.I) is not None,
                 "包含移除 %s 的消融" % n, "缺少“去掉 %s”的减法消融" % n)
    rev = as_list(m.get("reviews"))
    r.ok(bool(rev), "已有审稿记录：%s" % ", ".join(rev), "缺少 codex_critic 审稿 handoff（reviews 字段）", WARN)
    return r


# ─── ledger ────────────────────────────────────────────────────────────────

def gate_ledger(project: Path) -> Report:
    r = Report("ledger")
    ledger.refresh_all(project)
    exps = ledger.list_exps(project)
    debt = ledger.review_debt(project)
    r.ok(not debt, "无复盘债", "复盘债 %d 个：%s" % (len(debt), ", ".join(d["id"] for d in debt)))
    lost = [m["id"] for m in exps if m.get("status") == "lost"]
    r.ok(not lost, "无丢失运行", "丢失运行：%s（确认原因后 rh exp run 重跑或 close）" % ", ".join(lost), WARN)
    nohyp = [m["id"] for m in exps if m.get("kind") in ("probe", "ablation") and not m.get("hypothesis")]
    r.ok(not nohyp, "probe/ablation 均关联假设", "未关联假设的 probe/ablation：%s" % ", ".join(nohyp), WARN)
    return r


GATES = {"charter": gate_charter, "ledger": gate_ledger, "method": gate_method}


def run_gate(project: Path, name: str, arg: Optional[str] = None) -> Report:
    if name == "baseline":
        if not arg:
            raise RHError("usage: rh gate baseline <name>")
        return gate_baseline(project, arg)
    if name == "idea":
        if not arg:
            raise RHError("usage: rh gate idea <I00x>")
        return gate_idea(project, arg)
    if name not in GATES:
        raise RHError("unknown gate %r (charter, baseline, idea, method, ledger)" % name)
    return GATES[name](project)


def render(rep: Report) -> str:
    sym = {PASS: "✅", WARN: "⚠️ ", FAIL: "❌"}
    lines = ["[gate %s] %s" % (rep.name, "PASS" if rep.passed else "FAIL")]
    lines += ["  %s %s" % (sym[i["level"]], i["msg"]) for i in rep.items if i["msg"]]
    return "\n".join(lines)
