"""Project literature decisions and their searchable projections.

The private source ledger retains extraction evidence for reversible tier changes.
A pending ledger is replayed under the same lock after an interrupted projection.
"""
from __future__ import annotations

import json
import re
from html import unescape
from pathlib import Path
from hashlib import sha256
from contextlib import contextmanager
from urllib.parse import urlsplit

from .. import cards, records
from ..util import RHError, atomic_write, file_lock, now_iso, read_doc, read_json, write_doc, write_json
from .sources import norm_title, norm_doi, norm_arxiv, paper_key
from . import transfer, venues
from .survey import EXTRA, TRACKS

DEPTHS = ("abstract-only", "full-text", "full-text+code")
TIERS = ("full", "partial", "shallow")
FOCUSES = ("domain_data", "algo_idea", "med_data")
META = ("key","title","year","venue","url","doi","arxiv_id","authors","code","paper_category",
        "verify","gate","badge","badge_label","reason","read_depth","evidence_loc","depth_gap",
        "retention_tier","keep_focus","by","via","packet","decision_source","decision_at","note",
        "ai_reason","ai_role","ask_human")
EXTRACTION = EXTRA + ("fit","problem_and_setting","method_summary","key_findings","data_and_splits","compute",
              "limitations","takeaway_algo","takeaway_domain_data","exception_note","assumption","abstract",
              "venue_type","journal_if_est","honor","role","route","read_priority","code_inspection")
LEGACY = {"problem_and_setting":"problem","method_summary":"mechanism","key_findings":"metrics_numbers",
          "data_and_splits":"datasets","evidence_loc":"evidence"}

def root(project):
    return Path(project)/"research"/"lit"

def select(row, fields):
    return {k:row[k] for k in fields if k in row and row[k] is not None}

def clean(text):
    return str(text or "").replace("【GPT-web 提炼，待精读确认】","").removeprefix("【原文】").strip()

def canonical_fields(raw):
    # Read old records without migrating the stored evidence ledger.
    p = dict(raw)
    if "takeaway_med_data" in p:
        p.setdefault("takeaway_domain_data", p.pop("takeaway_med_data"))
    if p.get("keep_focus") == "med_data":
        p["keep_focus"] = "domain_data"
    return p


def normalize(raw):
    p = canonical_fields(raw)
    for key,alias in LEGACY.items():
        if not p.get(key) and p.get(alias):
            p[key] = clean(p[alias])
    evidence = p.get("evidence_loc","")
    if p.get("read_depth") not in DEPTHS:
        p["read_depth"] = next((d for d in reversed(DEPTHS) if evidence.lower().startswith(d)), "abstract-only")
    if p.get("paper_category") not in ("general-algo","med-algo","med-domain"):
        if p.get("role") in ("dataset","benchmark","survey"):
            p["paper_category"] = "med-domain"
        elif p.get("route")=="cross-domain":
            p["paper_category"] = "general-algo"
        else:
            p["paper_category"] = "med-algo"
    category = p["paper_category"]
    # Legacy proposals are not experimental evidence. Prefer the reported
    # mechanism or dataset over silently converting advice into a fact.
    fallback = clean(p.get("transferable"))
    if "【建议】" in fallback:
        fallback = ""
    p.setdefault("takeaway_algo", "none" if category=="med-domain" else fallback or p.get("method_summary",""))
    p.setdefault("takeaway_domain_data", "none" if category=="general-algo" else p.get("data_and_splits") or p.get("key_findings",""))
    if p.get("doi"):
        p["doi"] = norm_doi(p["doi"])
    if p.get("arxiv_id") or p.get("arxiv"):
        p["arxiv_id"] = norm_arxiv(p.get("arxiv_id") or p.get("arxiv"))
    return p

def depth_gap(p):
    tier,depth = p["retention_tier"],p["read_depth"]
    if tier not in ("full","partial"):
        return None
    if depth=="abstract-only":
        return "needs_fulltext"
    if tier=="full" and str(p.get("code","")).startswith(("https://","http://")) and depth!="full-text+code":
        return "needs_code_check"
    if tier=="full" and re.search("正文选读|未通读",p.get("evidence_loc","")):
        return "needs_fulltext"
    return None

def verification_fields(supplied, result):
    """Keep the independent match separate from claims in the imported citation."""
    match = result.get("matched") or {}
    return dict(verify=result["status"], verify_reason=result.get("reason"), warnings=result.get("warnings") or [],
                matched_title=match.get("title"), matched_year=match.get("year"), matched_venue=match.get("venue"),
                verified_url=match.get("url"), matched_doi=norm_doi(match.get("doi")),
                matched_type=match.get("publication_type"),
                claimed_title=supplied.get("title"), claimed_year=supplied.get("year"),
                claimed_venue=supplied.get("venue"), claimed_doi=norm_doi(supplied.get("doi")))


def _publication(name, project=None):
    """Match a whole booktitle or journal. A badge or a substring alone is insufficient."""
    text = re.sub(r"\b(?:19|20)\d{2}\b", "", str(name or "")).strip(" ,.-")
    text = re.sub(r"^(?:the |proceedings of (?:the )?)", "", text, flags=re.I)
    text = re.sub(r"^IEEE(?:/CVF)?\s+(?=(?:International )?Conference|CVPR|ICCV)", "", text, flags=re.I)
    text = re.sub(r"^Conference on Computer Vision and Pattern Recognition\b",
                  "Computer Vision and Pattern Recognition", text, flags=re.I)
    text = re.sub(r"^Computer Vision\s*[-–—]\s*ECCV$", "ECCV", text, flags=re.I)
    text = re.sub(r"^Advances in Neural Information Processing Systems(?: \d+)?$", "NeurIPS", text, flags=re.I)
    text = re.sub(r"^\d+(?:st|nd|rd|th)\s+", "", text, flags=re.I)
    text = re.sub(r"\s+[-–—]\s+MICCAI$", "", text, flags=re.I)
    text = re.sub(r"\s+\((CVPR|ICCV|ECCV|ICML|MICCAI|ICLR)\)$", "", text, flags=re.I)
    canonical = transfer.canonical(text) or text
    key = canonical.casefold().removeprefix("the ")
    if key in venues.admitted_journals(project):
        return "journal", key
    if canonical in transfer.CONFERENCES or canonical in ("RECOMB", "ISMB"):
        return "conference-main", key
    return None


def _top_issue(p, project=None):
    checked = p.get("source_review") or {}
    if p.get("warnings") or p.get("verify_reason") or p.get("quarantine"):
        return "书目核验存在未解决的疑点"
    title = norm_title(unescape(p.get("matched_title") or ""))
    if not title or any(norm_title(unescape(t)) != title for t in (p["title"], p.get("claimed_title")) if t):
        return "题名与核验记录不一致"
    year = checked.get("year") or p.get("matched_year")
    if not year or str(year) != str(p.get("year")) or str(p.get("claimed_year") or year) != str(year):
        return "正式发表年份待核"
    publication = _publication(checked.get("venue") or p.get("matched_venue"), project)
    if not publication:
        return "正式出处未精确匹配顶会主会或旗舰期刊名单"
    kind, _ = publication
    types = ("article", "journal-article") if kind == "journal" else ("article", "proceedings-article", "book-chapter")
    if not checked and p.get("matched_type") and p["matched_type"] not in types:
        return "索引中的出版类型与论文不符"
    if p.get("venue_type") != kind:
        return "会议轨道或期刊类型待核"
    claimed = p.get("claimed_venue")
    if claimed and not checked:
        # A supplied journal name can include volume, issue and page numbers.
        claimed = re.sub(r"\s+\d+(?:\(\d+\))?,\s*[\d–-]+$", "", claimed)
        if _publication(claimed, project) != publication:
            return "所报出处与正式发表记录不一致"
    link = checked.get("url") or p.get("verified_url") or ""
    try:
        parsed = urlsplit(link)
        host = parsed.hostname or ""
    except ValueError:
        return "正式出版链接待核"
    if (parsed.scheme != "https" or not parsed.path.strip("/") or parsed.username or
            not any(host == s or host.endswith("." + s) for s in venues.official_hosts(transfer.OFFICIAL, project))):
        return "缺少独立核实的正式出版链接"
    if re.search(r"findings|workshop|satellite|withdrawn|retract|preprint|cvprw|eccvw|iccvw|demo\b|"
                 r"extended.abstract|supplement|non.archival|arxiv\.org", link, re.I):
        return "非正式出版或主会轨道待核"
    doi = norm_doi(p.get("doi"))
    if host in ("doi.org","dx.doi.org") and (not doi or norm_doi(link) != doi):
        return "出版链接与 DOI 不一致"
    if not checked and p.get("claimed_doi") and p["claimed_doi"] != p.get("matched_doi"):
        return "所报 DOI 与核验记录不一致"
    return None


def admission(project, p):
    checked = p.get("source_review") or {}
    venue = checked.get("venue") or p.get("matched_venue") or p.get("venue","")
    url = checked.get("url") or p.get("url") or p.get("verified_url")
    auto = venues.auto_keep_top(project)
    if auto and not p.get("venue_type") and p.get("matched_venue"):
        # A single DOI usually supplies no track label. Only derive it from the
        # exact indexed journal or an explicit proceedings record.
        publication = _publication(p["matched_venue"], project)
        if publication and (publication[0] == "journal" or p.get("matched_type") == "proceedings-article"):
            p = dict(p, venue_type=publication[0])
    signals = " ".join(str(p.get(k) or "") for k in ("venue_type","publication_status"))
    # A workshop track in the supplied citation is significant even if the
    # index abbreviates its booktitle to the parent conference.
    if not checked:
        signals += " "+str(p.get("venue") or "")
    if not checked and not p.get("matched_venue") and p.get("packet"):
        venue = "出处待核"
    badge = venues.evaluate_venue(venue, p.get("doi"), url, signals, listed_in=p.get("listed_in"), project=project)
    if p.get("verify")!="verified":
        badge.update(gate="inbox",badge="uncertain",badge_label="🟡 出处待核",reason="论文出处尚未核实")
    elif badge["gate"] == "auto_accept" and auto:
        issue = _top_issue(p, project)
        if issue:
            badge.update(gate="inbox", badge="uncertain", badge_label="🟡 等你确认", reason=issue)
    return dict(p,venue=venue,url=url,**badge)

def locate(store,p):
    for key,r in store.items():
        if ((p.get("doi") and p["doi"]==r.get("doi")) or
            (p.get("arxiv_id") and p["arxiv_id"]==r.get("arxiv_id")) or
            norm_title(p["title"])==norm_title(r["title"])):
            return key
    return paper_key(p)

def gap_update(p):
    p["depth_gap"] = depth_gap(p)
    return p

def retained(p):
    p = canonical_fields(p)
    if p["retention_tier"]=="shallow":
        fields = ("key", "title", "authors", "year", "venue", "url", "code", "abstract",
                  "doi", "arxiv_id", "retention_tier", "keep_focus", "read_depth", "depth_gap",
                  "verify", "gate", "badge", "badge_label", "reason", "decision_source", "decision_at", "by", "via", "ai_reason", "ai_role")
        row = select(p, fields)
        setting = clean(p.get("problem_and_setting"))
        if setting:
            row["problem_and_setting"] = re.split(r"(?<=[。！？])|(?<=[.!?])\s+", setting, maxsplit=1)[0]
        return row
    elif p["retention_tier"]=="partial" and p["keep_focus"]=="domain_data":
        fields = ("problem_and_setting","takeaway_domain_data","key_findings","data_and_splits","limitations")
    elif p["retention_tier"]=="partial":
        fields = ("problem_and_setting","assumption","method_summary","takeaway_algo","limitations","fit","route")
    else:
        fields = EXTRACTION + ("source_review",)
    return select(p,META+EXTRA+fields+("card",))

def card_fields(p):
    p = canonical_fields(p)
    mapping = {"pain":"problem_and_setting","mechanism":"method_summary","boundary":"limitations",
               "assumption":"assumption","transferable":"takeaway_algo"}
    fields = {k:clean(p.get(v)) for k,v in mapping.items() if p.get(v)}
    if p["retention_tier"]=="full":
        fields["repro"] = "\n".join(str(p[k]) for k in ("code","compute","data_and_splits","key_findings","code_inspection") if p.get(k))
        fields["relation"] = clean(p.get("takeaway_domain_data"))
    return fields

def sync_card(project,p):
    tier = p["retention_tier"]
    keep = p.get("make_cards",True) and (tier=="full" or (tier=="partial" and p["keep_focus"]=="algo_idea"))
    slug = p.get("card") or p.get("previous_card")
    if not keep:
        if slug:
            cards.detach(project,slug)
        p.pop("card",None)
        return
    scope = "algo_full" if tier=="full" else "algo_idea"
    source = "web "+p["packet"] if p.get("packet") else "lit add"
    fields = card_fields(p)
    old_card = slug
    slug,path,_ = cards.add(p["title"],p.get("authors"),p.get("year"),p.get("venue"),p.get("doi"),
                            p.get("arxiv_id"),p.get("url"),p.get("code") if str(p.get("code")).startswith("http") else None,
                            fields=fields,source=source,verified=p.get("verify","verified"),
                            scope=scope,project=Path(project).resolve())
    if old_card and old_card.removeprefix("CARD:") != slug:
        cards.detach(project, old_card)
    meta,body = read_doc(path)
    others = set(meta.get("projects",[]))-{str(Path(project).resolve())}
    if not others and (meta.get("source","").startswith("web ") or meta.get("source")=="lit add"):
        # Preserve user notes when replacing obsolete generated section text.
        marker = "\n## 笔记\n"
        notes = body.partition(marker)[2].split("\n[来源:",1)[0].strip()
        body = cards.render_body(p["title"], fields, mechanism_only=scope == "algo_idea")
        stamp = "[来源: %s · 阅读深度: %s · 依据: %s]" % (p.get("packet","手动投喂"),p["read_depth"],p.get("evidence_loc") or "书目元数据")
        body += (notes+"\n" if notes else "")+"\n"+stamp+"\n"
        meta.update(card_scope=scope,read_depth=p["read_depth"],evidence_loc=p.get("evidence_loc",""),
                    depth_gap=p.get("depth_gap"),year=p.get("year"),venue=p.get("venue"),url=p.get("url"),
                    status="draft" if cards.completeness(body) else "complete")
        write_doc(path,meta,body)
    p["card"] = "CARD:"+slug
    p["previous_card"] = p["card"]
    cards.link(slug,project,p.get("packet") or "文献分级入库")

def render(project, library):
    st = read_json(root(project)/"reading_state.json",{}) or {}
    lines = ["# 文献阅读清单","", "出处查无此文或待核的条目可在各调研包的 SUSPECTS.md 中查看。",""]
    domain = ["# 临床、数据与评测发现（文献报告）", "",
              "> 以下数值和结论都是作者报告的，未经本课题复现，只作参考。我们自己跑出来、配置可查的结果才算证据；"
              "能用小实验核实的说法，优先设计成实验去测。", ""]
    icons = {"read":"✅","reading":"📖","reproducing":"🔁","skip":"⏭"}
    for tier,heading in (("full","完整保留"),("partial","部分保留"),("shallow","浅层备查")):
        lines.extend(["## "+heading,""])
        if tier=="shallow":
            lines.extend(["<details><summary>展开备查标题</summary>",""])
        for p in library:
            if p["retention_tier"]!=tier:
                continue
            key = norm_title(p["title"])[:80]
            state = icons.get(st.get(key,{}).get("state"),"⬜")
            line = "- %s **%s**（%s %s）" % (state,p["title"],p.get("venue",""),p.get("year",""))
            if p.get("route")=="cross-domain":
                line+=" · 跨领域灵感"
            if p.get("depth_gap"):
                line+= " · "+p["depth_gap"]
            lines.append(line)
            if p.get("keep_focus")=="domain_data":
                domain.extend(["## "+p["title"],""]+[str(p[k])+"\n" for k in ("problem_and_setting","takeaway_domain_data","key_findings","data_and_splits","limitations") if p.get(k)]+[p.get("url") or "",""])
        if tier=="shallow":
            lines.append("</details>")
        lines.append("")
    practices = ["# 惯例与反例", "", "只呈现已保留的提取。书目核验不保证内容正确，引用前核查原表与协议。"
                 "做法和想法可以借，报告的数值未经本课题复现，只作参考。", ""]
    for p in library:
        if p.get("retention_tier") == "shallow" or not (p.get("practice") or p.get("counterevidence")):
            continue
        practices += ["## " + p["title"], "", "- 来源 %s · %s · %s · %s" % (
            p.get("packet"), TRACKS.get(p.get("track"), ("未分路",))[0], p.get("read_depth"), p.get("evidence_loc") or "定位待核"),
            "- 惯例 " + str(p.get("practice") or "未知"), "- 反例与边界 " + str(p.get("counterevidence") or "未知"),
            "- 可比性 " + str(p.get("relevance") or "待核"), p.get("url") or "", ""]
    atomic_write(root(project)/"PRACTICES.md", "\n".join(practices)+"\n")
    atomic_write(root(project)/"DOUBTS.md", "\n".join(doubts(library))+"\n")
    atomic_write(root(project)/"DOMAIN_TAKEAWAYS.md","\n".join(domain)+"\n")
    atomic_write(root(project)/"READING_LIST.md","\n".join(lines)+"\n")

def _real(v):
    text = clean(v)
    return text if text and text.lower() not in ("none", "unknown", "n/a", "无", "未知") else ""


def doubts(library):
    """Literature as a target, not a teacher (DESIGN_SOUL ③): untested premises, claims and counter-evidence."""
    lines = ["# 可质疑清单（文献是地图，不是教条）", "",
             "> 每条都是“前人默认成立、但可能没测过”的前提，或带条件的主张。探索时把它们当靶子做小实验，"
             "而不是当结论照搬。很多好 idea 来自发现前人的默认前提在新条件下不成立。", "",
             "| 来源 | 默认前提（未检验） | 作者主张（条件与证据） | 已知反例 |", "|---|---|---|---|"]
    n = 0
    for p in library:
        if not isinstance(p, dict) or p.get("retention_tier") == "shallow":
            continue
        premise = _real(p.get("untested_premise")) or _real(p.get("assumption"))
        claim, counter = _real(p.get("claims")), _real(p.get("counterevidence"))
        if not (premise or claim or counter):
            continue
        n += 1
        cell = lambda t: re.sub(r"\s+", " ", t).replace("|", "/")[:300] or "—"
        lines.append("| %s（%s %s） | %s | %s | %s |" % (cell(clean(p.get("title")))[:90], cell(clean(p.get("venue"))), cell(clean(p.get("year"))),
                                                      cell(premise), cell(claim), cell(counter)))
    if not n:
        lines.append("| （入库文献尚未提取前提与主张） | | | |")
    return lines


def publish(project,store):
    library,inbox,rejected=[],[],[]
    for p in store.values():
        gap_update(p)
        # Keep the original digest on unchanged pre-0.3 records, including legacy extractions.
        stamp = sha256(json.dumps(select(p,META+EXTRACTION+("make_cards","takeaway_med_data")),sort_keys=True,
                                  ensure_ascii=False).encode()).hexdigest()
        if p.get("_rendered")!=stamp or (p.get("card") and not (cards.cards_dir()/(p["card"][5:]+".md")).exists()):
            sync_card(project,p)
            p["_rendered"]=stamp
        tier=p["retention_tier"]
        if tier=="inbox":
            inbox.append(select(canonical_fields(p),META+EXTRACTION))
        elif tier=="reject":
            rejected.append(select(p,("key","title","year","venue","doi","arxiv_id","rejected_at","by","via")))
        else:
            library.append(retained(p))
    order={"solid_venue":0,"uncertain":1,"warn_low_rep":2,"tier_a":0}
    inbox.sort(key=lambda p:(order[p["badge"]],p["title"].casefold()))
    for name,rows in (("library",library),("inbox",inbox),("rejected",rejected)):
        write_json(root(project)/(name+".json"),rows)
    render(project,library)
    cards.reindex()

@contextmanager
def transaction(project, *, preview=False):
    state=Path(project)/".research"/"lit-catalog.json"
    pending=state.with_suffix(".pending.json")
    with file_lock(Path(project)/".research/locks/literature.lock"), file_lock(cards.home()/".locks/literature.lock"):
        # A durable intent makes interrupted multi-file moves retryable.
        path=pending if pending.exists() else state
        store=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if preview:
            yield store
            return
        if pending.exists():
            publish(project,store)
            write_json(state,store)
            pending.unlink()
        yield store
        write_json(pending,store)
        publish(project,store)
        write_json(state,store)
        pending.unlink()


def _undecided(p):
    return (p.get("retention_tier") == "inbox" and p.get("by") == "pipeline"
            and p.get("decision_source") in ("inbox", "awaiting_human")
            and not p.get("rejected_at") and not p.get("decision_at"))


def can_upgrade(old, p):
    """Allow new publication evidence for a queued paper, never a manual return."""
    return (_undecided(old) and not old.get("source_review") and p["gate"] == "auto_accept"
            and norm_title(unescape(old["title"])) == norm_title(unescape(p["title"]))
            and (not old.get("doi") or old["doi"] == p.get("doi") or old["doi"].startswith("10.48550/arxiv")))


def apply_gate(p, *, via, make_cards=True):
    tier = "inbox"
    if p["gate"] == "auto_accept":
        tier = "partial" if p["paper_category"] == "med-domain" else "full"
    p.update(retention_tier=tier, keep_focus="domain_data" if tier == "partial" else None,
             by="pipeline", via=via, decision_source=p["gate"], make_cards=make_cards)
    if tier != "inbox" and not p.get("decision_at"):
        p["decision_at"] = now_iso()
    return gap_update(p)


def auto_triage(project, *, apply=False):
    """Recheck only pending, system-routed citations. Never manufacture a human decision."""
    if not venues.auto_keep_top(project):
        raise RHError("本课题未开启 auto_keep_top")
    promoted = []
    with transaction(project, preview=not apply) as store:
        for key, old in store.items():
            if not _undecided(old):
                continue
            p = admission(project, old)
            if p["gate"] != "auto_accept":
                continue
            apply_gate(p, via="policy", make_cards=not p.get("no_cards"))
            promoted.append(select(p, ("key", "title", "venue", "year", "venue_type", "retention_tier", "keep_focus")))
            store[key] = p
    return dict(applied=apply, count=len(promoted), papers=promoted)


def route(project,rows,make_cards=True,human_review=False):
    auto = venues.auto_keep_top(project)
    with transaction(project) as store:
        for raw in rows:
            p=admission(project,normalize(raw))
            key=locate(store,p)
            old=store.get(key,{})
            if old and (auto or human_review) and not (auto and can_upgrade(old, p)):
                continue
            if p.get("verify")!="verified" and not old:
                continue
            if old.get("verify")=="verified" and p.get("verify")!="verified":
                continue
            p = dict(old,**p)
            p["key"]=key
            if raw.get("card"):
                p["previous_card"]=raw["card"]
            if auto:
                p["no_cards"] = not make_cards or bool(old.get("no_cards"))
                apply_gate(p, via="web", make_cards=not p["no_cards"])
            elif human_review:
                p.update(retention_tier="inbox", keep_focus=None, by="pipeline", via="web", decision_source="awaiting_human")
            elif old.get("decision_source") not in ("human","manual","awaiting_human","ai_triage"):
                apply_gate(p, via="web", make_cards=make_cards)
            else:
                p.update(select(old,("retention_tier","keep_focus","decision_source","decision_at","by","via","rejected_at",
                                     "ai_reason","ai_role","ask_human")))
            if old and "card" not in old:
                p.pop("card",None)
            for field in old.get("deepened_fields",[]):
                p[field]=old[field]
            if not auto:
                p["make_cards"]=make_cards or bool(old.get("card") and p["retention_tier"] in TIERS)
            store[key]=p
    return store

def hub(project):
    with file_lock(Path(project)/".research/locks/literature.lock"):
        pending=Path(project)/".research/lit-catalog.pending.json"
        if pending.is_file():
            # Never expose a mixture of old/new JSON projections after a crash.
            store=json.loads(pending.read_text(encoding="utf-8"))
            rows=[retained(gap_update(p)) for p in store.values() if p["retention_tier"] in TIERS]
            inbox=[select(canonical_fields(p),META+EXTRACTION) for p in store.values() if p["retention_tier"]=="inbox"]
            rejected=[select(p,("key","title","venue","year","doi","arxiv_id","rejected_at","by","via")) for p in store.values() if p["retention_tier"]=="reject"]
            inbox.sort(key=lambda p:({"solid_venue":0,"tier_a":0,"uncertain":1,"warn_low_rep":2}[p["badge"]],p["title"]))
            return dict(inbox=[canonical_fields(p) for p in inbox],library={t:[canonical_fields(p) for p in rows if p["retention_tier"]==t] for t in TIERS},
                        rejected=rejected,rejected_count=len(rejected),n_inbox=len(inbox))
        rows=read_json(root(project)/"library.json",[]) or []
        inbox=read_json(root(project)/"inbox.json",[]) or []
        rejected=read_json(root(project)/"rejected.json",[]) or []
    return dict(inbox=[canonical_fields(p) for p in inbox],library={t:[canonical_fields(p) for p in rows if p["retention_tier"]==t] for t in TIERS},
                rejected=rejected,rejected_count=len(rejected),n_inbox=len(inbox))

def set_tier(p,tier,focus,via):
    focus = "domain_data" if focus == "med_data" else focus
    if tier not in TIERS+("inbox","reject") or (tier=="partial" and focus not in FOCUSES):
        raise RHError("无效档位或部分保留焦点")
    if tier in TIERS and p.get("verify")!="verified":
        raise RHError("文献出处尚未核实")
    p.update(retention_tier=tier,keep_focus=focus if tier=="partial" else None,
             by="human",via=via,decision_at=now_iso(),decision_source="human",make_cards=True,ask_human=False)
    if tier=="reject":
        p["rejected_at"]=p["decision_at"]
    return gap_update(p)

def decide(project,key=None,tier=None,focus="domain_data",op=None,via="cli"):
    if via!="dashboard":
        records.require_human("文献入库裁决")
    with transaction(project) as store:
        if op=="reject_all_warn":
            targets=[p for p in store.values() if p["retention_tier"]=="inbox" and p["badge"]=="warn_low_rep"]
            tier="reject"
        else:
            if key not in store:
                raise RHError("找不到文献")
            targets=[store[key]]
            if op=="restore":
                tier="inbox"
            elif op:
                raise RHError("未知操作")
        for p in targets:
            set_tier(p,tier,focus,via)
    return {"count":len(targets),"keys":[p["key"] for p in targets]}

ROLES = {"pain": "痛点与场景（领域/临床资料：只取事实，不借算法）",
         "method": "方法与 motivation（顶会顶刊：看怎样从现象抓到问题、怎样设计）",
         "baseline": "同类 baseline（做了什么、怎么评测、没测什么）",
         "map": "版图（谁从什么角度做过）"}


def ai_triage(project, decisions, *, apply=False):
    """AI grades the inbox itself (the human has not read these papers, so a venue-only human gate is a formality).

    Only undecided papers are touched; a human decision is never overridden. "ask_human" keeps a paper in the
    inbox with the AI's question, and must stay rare: the researcher does not want a pile to sort.
    """
    if not isinstance(decisions, list) or not decisions:
        raise RHError("decisions 应为非空列表")
    asks = [d for d in decisions if isinstance(d, dict) and d.get("tier") == "ask_human"]
    if len(asks) > max(3, len(decisions) // 10):
        raise RHError("拿不准的有 %d 篇，太多了。请先自己核实原文、按用途分级，只把真正需要研究员判断的留下（≤10%%，至少可留 3 篇）" % len(asks))
    done, skipped = [], []
    with transaction(project, preview=not apply) as store:
        by_title, touched = {}, set()
        for k, row in store.items():
            by_title.setdefault(norm_title(row.get("title", "")), []).append(k)
        for d in decisions:
            if not isinstance(d, dict):
                raise RHError("每条决定应为对象：{key|title, tier, focus, role, reason}")
            if not all(isinstance(d.get(k, ""), str) for k in ("key", "title", "reason", "tier", "role")):
                raise RHError("题名、标识、档位、角色和理由需是文字")
            title = norm_title(d.get("title", ""))
            matches = by_title.get(title, []) if title else []
            key = d.get("key") or (matches[0] if len(matches) == 1 else None)
            if key not in store or (title and key not in matches) or key in touched:
                skipped.append({"title": d.get("title") or d.get("key"), "why": "找不到唯一匹配、编号与题名冲突或重复提交"})
                continue
            touched.add(key)
            p = store[key]
            if p.get("decision_source") in ("human", "manual") or p.get("by") == "human":
                skipped.append({"title": p["title"], "why": "研究员已决定，AI 不覆盖"})
                continue
            if p.get("retention_tier") != "inbox":
                skipped.append({"title": p["title"], "why": "已有保留范围，仅对待分级文献操作"})
                continue
            tier, reason, role = d.get("tier"), str(d.get("reason") or "").strip(), d.get("role")
            if len(reason) < 8:
                raise RHError("《%s》缺少分级理由（≥8 字）" % p["title"][:40])
            if role not in ROLES:
                raise RHError("role 可选：" + ", ".join(ROLES))
            if tier == "ask_human":
                p.update(retention_tier="inbox", keep_focus=None, ask_human=True, ai_reason=reason, ai_role=role,
                         decision_source="awaiting_human", by="ai", via="ai_triage")
            else:
                focus = d.get("focus") or ("domain_data" if role == "pain" else "algo_idea")
                if focus == "med_data":
                    focus = "domain_data"
                if tier not in TIERS + ("reject",) or (tier == "partial" and focus not in FOCUSES):
                    raise RHError("tier 可选 full / partial / shallow / reject / ask_human；partial 需 focus")
                if tier in TIERS and p.get("verify") != "verified":
                    skipped.append({"title": p["title"], "why": "书目未核实，不能保留"})
                    continue
                p.update(retention_tier=tier, keep_focus=focus if tier == "partial" else None, by="ai", via="ai_triage",
                         decision_source="ai_triage", decision_at=now_iso(), ai_reason=reason, ai_role=role,
                         ask_human=False, make_cards=tier in ("full", "partial"))
                if tier == "reject":
                    p["rejected_at"] = p["decision_at"]
                gap_update(p)
            done.append({"key": key, "title": p["title"], "tier": tier, "role": role})
        if sum(x["tier"] == "ask_human" for x in done) > max(3, len(done) // 10):
            raise RHError("请减少本批有效文献中留给研究员判断的篇数")
    return {"applied": apply, "count": len(done), "papers": done, "skipped": skipped,
            "ask_human": [x for x in done if x["tier"] == "ask_human"]}


def takeaways(project,focus=None):
    focus = "domain_data" if focus == "med_data" else focus
    result=[]
    for tier,rows in hub(project)["library"].items():
        if tier=="shallow":
            continue
        for p in rows:
            fields={"algo_idea":"takeaway_algo","domain_data":"takeaway_domain_data"}
            values={k:p[v] for k,v in fields.items() if (not focus or k==focus) and p.get(v)
                    and not str(p[v]).lower().startswith("none")}
            if values:
                result.append(dict(key=p["key"],title=p["title"],**values))
    return result
