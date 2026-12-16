"""Venue classification: top venue / workshop / preprint / not-accepted, plus oral/spotlight/award flags.

`top` is a curated list of venues that matter for CV / ML / Medical AI papers (edit TOP or set
RH_TOP_VENUES="regex1;regex2"). CCF ranks are *not* guessed here: they are taken verbatim from
OpenAlex `source.listed_in` when a source provides them.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import re
from typing import Dict, List, Optional

from ..util import RHError, find_project

TOP: Dict[str, str] = {
    "CVPR": r"\bCVPR\b|Computer Vision and Pattern Recognition",
    "ICCV": r"\bICCV\b|International Conference on Computer Vision(?! Theory)",
    "ECCV": r"\bECCV\b|European Conference on Computer Vision",
    "NeurIPS": r"\bNeurIPS\b|\bNIPS\b|Neural Information Processing Systems",
    "ICML": r"\bICML\b|International Conference on Machine Learning(?!\s+and\b)",
    "ICLR": r"\bICLR\b|International Conference on Learning Representations",
    "AAAI": r"\bAAAI\b(?!.*Symposi)|AAAI Conference on Artificial Intelligence",
    "IJCAI": r"\bIJCAI\b|International Joint Conference on Artificial Intelligence",
    "ACL": r"^\s*ACL\b|Annual Meeting of the Association for Computational Linguistics",
    "EMNLP": r"\bEMNLP\b|Empirical Methods in Natural Language Processing",
    "KDD": r"\bKDD\b|Knowledge Discovery and Data Mining",
    "ACM MM": r"ACM Multimedia|\bACM MM\b|ACM International Conference on Multimedia",
    "MICCAI": r"\bMICCAI\b|Medical Image Computing and Computer[- ]Assisted Intervention",
    "BIBM": r"\bBIBM\b|Bioinformatics and Biomedicine",
    "IPMI": r"\bIPMI\b|Information Processing in Medical Imaging",
    "TPAMI": r"\bTPAMI\b|Pattern Analysis and Machine Intelligence",
    "IJCV": r"\bIJCV\b|International Journal of Computer Vision",
    "TIP": r"Transactions on Image Processing",
    "TMI": r"Transactions on Medical Imaging",
    "MedIA": r"^\s*Medical Image Analysis\s*$|\bMedIA\b",
    "JMLR": r"\bJMLR\b|Journal of Machine Learning Research",
    "Nature family": r"^\s*Nature(\s+[A-Z][A-Za-z]+){0,3}\s*$",
    "Science": r"^\s*Science( Advances| Robotics| Translational Medicine)?\s*$",
    "Lancet Digit Health": r"Lancet Digital Health",
    "NEJM AI": r"\bNEJM AI\b",
    "Radiology": r"^\s*Radiology(: Artificial Intelligence)?\s*$",
}

WORKSHOP = re.compile(r"workshop|\b(CVPR|ICCV|ECCV|ICML|NeurIPS)W\b|\bW\d*\)\s*$", re.I)
NOT_ACCEPTED = re.compile(r"submitted to|rejected|withdrawn|under review|desk[- ]rejected|\bsubmission\b", re.I)
AWARD = re.compile(r"\b(best (student )?paper( award)?( candidate| honou?rable mention)?|outstanding paper|"
                   r"oral|spotlight|highlight|award candidate|test of time)\b", re.I)


def _award(venue: str, extra: str) -> Optional[str]:
    # only trust award words in decision-like strings ("ICLR 2025 Oral") or acceptance comments,
    # so journals such as "Oral Oncology" are not mistaken for oral presentations
    year = re.compile(r"\b(19|20)\d{2}\b")
    for text in (venue, extra):
        m = AWARD.search(text or "")
        if m and year.search(text) and (text is venue or re.search(r"accept|conference|present|award", text, re.I)):
            return m.group(0).lower()
    return None


def _patterns() -> Dict[str, "re.Pattern[str]"]:
    pats = {k: re.compile(v, re.I) for k, v in TOP.items()}
    extra = os.environ.get("RH_TOP_VENUES")
    if extra:
        for i, rx in enumerate(x for x in extra.split(";") if x.strip()):
            pats["custom%d" % i] = re.compile(rx, re.I)
    return pats


def top_venue(venue: Optional[str]) -> Optional[str]:
    if not venue:
        return None
    for name, pat in _patterns().items():
        if pat.search(venue):
            return name
    return None


def classify(venue: Optional[str], source: str = "", extra_text: str = "",
             listed_in: Optional[List[str]] = None) -> Dict[str, Optional[str]]:
    """Return {"tier", "top", "award", "ccf"} for a venue string (+ arXiv comment / OpenReview decision)."""
    v = (venue or "").strip()
    ccf = None
    for x in listed_in or []:
        if str(x).lower().startswith("ccf-"):
            ccf = str(x).upper()
    award = _award(v, extra_text or "")
    if v and NOT_ACCEPTED.search(v):
        return {"tier": "not-accepted", "top": None, "award": None, "ccf": ccf}
    if v and WORKSHOP.search(v):
        return {"tier": "workshop", "top": None, "award": award, "ccf": ccf}
    if not v or v.lower() in ("arxiv", "arxiv.org", "corr", "arxiv (cornell university)"):
        # an arXiv comment such as "Accepted to CVPR 2024 (Oral)" is a self-claim → hint only
        hint = top_venue(extra_text) if extra_text and re.search(r"accept|to appear|published", extra_text, re.I) else None
        return {"tier": "preprint", "top": None, "award": award, "ccf": ccf, "claimed": hint}
    t = top_venue(v)
    return {"tier": "top" if t else "other", "top": t, "award": award, "ccf": ccf}


# Admission is independent of atlas ranking. Exact journal names avoid promoting
# a different journal merely because its title mentions Cell or Nature.
# Domain-specific journals (one disease, one organ, one cell type) do NOT belong here:
# a domain pack adds them to the project's venue_policy.json whitelist (see packs/).

def _names(names):
    return {s.strip().casefold() for s in names.split("|")}

FLAGSHIP = _names(
    "Nature|Nature Medicine|Nature Methods|Nature Machine Intelligence|Nature Biomedical Engineering|"
    "Nature Biotechnology|Nature Communications|Nature Cancer|Nature Computational Science|Nature Cell Biology|"
    "Nature Genetics|Nature Aging|Nature Human Behaviour|Nature Immunology|Nature Neuroscience|Nature Materials|"
    "Nature Physics|Nature Chemistry|Nature Microbiology|Nature Nanotechnology|Nature Photonics|Nature Metabolism|"
    "Nature Electronics|Nature Communications|Nature Chemical Biology|Nature Structural & Molecular Biology|"
    "npj Digital Medicine|npj Precision Oncology|npj Genomic Medicine|Science|Science Advances|"
    "Science Translational Medicine|Science Robotics|Science Immunology|Cell|Cancer Cell|Cell Systems|"
    "Cell Reports Medicine|Immunity|Med|Lancet|Lancet Digital Health|Lancet Oncology|"
    "Lancet Respiratory Medicine|eBioMedicine|NEJM|New England Journal of Medicine|NEJM AI|IEEE TPAMI|"
    "IEEE TMI|TMI|IEEE TIP|TIP|IJCV|JMLR|Information Fusion|IEEE Transactions on Cybernetics|Radiology|"
    "Radiology: Artificial Intelligence|Journal of Clinical Oncology|Annals of Oncology|JAMA|JAMA Oncology|"
    "JAMA Network Open|BMJ|Medical Image Analysis|MedIA|TPAMI|PAMI")
SOLID = _names("Scientific Data|IEEE JBHI|IEEE TBME|IEEE Journal of Biomedical and Health Informatics|"
               "IEEE Transactions on Biomedical Engineering|Pattern Recognition|Computers in Biology and Medicine|"
               "Computerized Medical Imaging and Graphics|Artificial Intelligence in Medicine|Bioinformatics|"
               "Briefings in Bioinformatics|PLOS Medicine|PLOS Biology")
MDPI = _names("Diagnostics|Applied Sciences|Journal of Imaging|Sensors|Cancers|Cells|Bioengineering|IJMS|"
              "International Journal of Molecular Sciences|Electronics|Mathematics|Healthcare|Tomography|Biomedicines")
WARN = _names("Scientific Reports|Sci. Rep.|Sci Rep|PLOS ONE|PLOS Digital Health|IEEE Access|Cureus|Heliyon|"
              "PeerJ|CMC|Computers, Materials & Continua|Machine Learning with Applications|"
              "Multimedia Tools and Applications|Egyptian Journal of Internal Medicine")
# Approximate historical bands (lower bounds, not current JCR measurements).
JOURNAL_IF_TABLE = {"Nature": 10.0, "Science": 10.0, "Cell": 10.0}
BADGES = {"tier_a":"🟢 顶会主会 / 旗舰期刊", "solid_venue":"🟢 合格会议/期刊（按需保留）",
          "uncertain":"🟡 普通刊 / 待确认", "warn_low_rep":"🔴 水刊/低声誉预警（默认建议丢弃）"}
SPECIALTY = re.compile(r"\b(MIDL|ISBI|WACV|BMVC|BIBM|ICASSP|ICIP|EMBC)\b|International Symposium on Biomedical Imaging|"
                       r"Medical Imaging with Deep Learning|Winter Conference on Applications of Computer Vision|"
                       r"International Conference on Acoustics, Speech and Signal Processing|British Machine Vision Conference", re.I)
SATELLITE = re.compile(r"workshops?|satellite|工作坊|卫星会|\b(?:cvpr|iccv|eccv|neurips|icml)w\b|"
                       r"miccai-\d+-sat|\b(?:challenges?|demo|tutorial)s?\b", re.I)


def project_policy(project):
    path = Path(project)/"research/lit/venue_policy.json" if project else None
    if not path or not path.is_file():
        return {}
    try:
        policy = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(policy, dict) or not isinstance(policy.get("auto_keep_top", False), bool):
            raise ValueError("expected an object with optional boolean auto_keep_top")
        return policy
    except ValueError as exc:
        raise RHError("invalid venue_policy.json: %s" % exc)


def auto_keep_top(project):
    return project_policy(project).get("auto_keep_top", False)


def evaluate_venue(venue, doi=None, url=None, extra_text="", listed_in=None, journal_if=None, *, project=None):
    def result(badge, reason, label=None):
        return dict(gate="auto_accept" if badge == "tier_a" else "inbox", badge=badge,
                    badge_label=label or BADGES[badge], reason=reason)

    name = str(venue or "").strip()
    short = re.sub(r"\b(?:19|20)\d{2}\b", "", name).strip(" ,.-")
    canonical = short.casefold().removeprefix("the ")
    identifier = re.sub(r"^https?://(?:dx\.)?doi\.org/|^doi:", "", str(doi or "").lower())
    parts = urlsplit(str(url or ""))
    host = (parts.hostname or "").lower()
    if host in ("doi.org", "dx.doi.org") and not identifier:
        identifier = parts.path.lower().lstrip("/")
    signal = " ".join((name,str(extra_text or "")))
    if NOT_ACCEPTED.search(signal) or re.search(r"retract(?:ed|ion)|撤稿|拒稿|在投",signal,re.I):
        return result("warn_low_rep","未录用或已撤稿","🔴 未录用/撤稿")
    if SATELLITE.search(signal+" "+parts.path) or (not SPECIALTY.search(name) and re.search(r"\bsymposi(?:um|a)\b",signal,re.I)):
        return result("uncertain","工作坊、卫星会或非主会轨道","🟡 Workshop / 卫星会")
    if project is None:
        try:
            project = find_project()
        except RHError:
            pass
    policy = project_policy(project)
    def listed(key):
        return canonical in {str(v).casefold().removeprefix("the ") for v in policy.get(key, [])}
    if listed("blacklist"):
        return result("warn_low_rep","课题预警名单: "+name)
    if canonical in MDPI or identifier.startswith("10.3390/") or host=="mdpi.com" or host.endswith(".mdpi.com"):
        return result("warn_low_rep","MDPI 出版源: "+(identifier or name))
    if canonical.rstrip(".") in {x.rstrip(".") for x in WARN} or canonical.startswith("frontiers in ") or identifier.startswith(("10.1038/s41598","10.3389/","10.1155/")) or host in ("frontiersin.org","www.frontiersin.org","hindawi.com","www.hindawi.com"):
        return result("warn_low_rep","期刊名、DOI 或出版域名命中预警: "+name)
    if identifier.startswith("10.1371/") or canonical.startswith("plos "):
        flagship = identifier.startswith(("10.1371/journal.pbio","10.1371/journal.pmed")) if identifier else canonical in ("plos biology","plos medicine")
        return result("solid_venue" if flagship else "warn_low_rep","PLOS 出版系列: "+name)
    if re.search(r"arxiv|biorxiv|medrxiv|chemrxiv|research square|\bssrn\b|preprint|预印本",signal,re.I) or identifier.startswith(("10.48550/arxiv","10.1101/","10.64898/")):
        return result("uncertain","预印本来源","🟡 预印本（待确认价值）")
    if (not name or name=="出处待核") and (host=="arxiv.org" or host.endswith((".medrxiv.org",".biorxiv.org"))):
        return result("uncertain","预印本页面","🟡 预印本（待确认价值）")
    estimates = dict(JOURNAL_IF_TABLE, **policy.get("journal_if", {}))
    configured_if = next((v for k,v in estimates.items() if k.casefold()==canonical), None)
    if listed("whitelist") or (configured_if is not None and float(configured_if)>=10):
        return result("tier_a","课题白名单或本地配置的期刊 IF: "+name)
    if SPECIALTY.search(name) or canonical in SOLID or listed("solid"):
        return result("solid_venue","合格专业会议或期刊: "+name)
    if name and any(str(rank).casefold() in ("ccf-a", "ccf-b") for rank in listed_in or []):
        return result("tier_a", "索引核实的 CCF A/B 载体: " + name)
    if canonical in FLAGSHIP:
        return result("tier_a","旗舰研究期刊: "+name)
    top = top_venue(short)
    if (top and top not in {"Nature family","BIBM","MedIA"}) or re.search(r"\b(NAACL|WWW|SIGIR|CoRL|RSS|RECOMB|ISMB)\b",short,re.I) or canonical=="media":
        return result("tier_a","核心顶会主会或旗舰期刊: "+name)
    return result("uncertain","未命中本地直通名单: "+name)


# ─── project extensions and the method-borrowing whitelist ─────────────────

def admitted_journals(project=None):
    """Flagship names plus the project whitelist (where domain packs put their journals)."""
    if project is None:
        try:
            project = find_project()
        except RHError:
            project = None
    extra = {str(v).strip().casefold().removeprefix("the ") for v in project_policy(project).get("whitelist", [])} if project else set()
    return FLAGSHIP | extra


def official_hosts(base, project=None):
    """Publisher hosts trusted as official landing pages, plus hosts a domain pack declares."""
    if project is None:
        try:
            project = find_project()
        except RHError:
            project = None
    extra = tuple(str(h).strip().lower() for h in project_policy(project).get("official_hosts", []) if str(h).strip()) if project else ()
    return tuple(base) + extra


def _config():
    from ..util import RH_HOME
    path = RH_HOME / "config" / "venues.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RHError("无法读取 config/venues.json：%s" % exc)


def borrow_policy(project=None):
    """Venues a method, module or loss may be borrowed from (DESIGN_SOUL ⑦)."""
    cfg = _config().get("borrow", {})
    policy = project_policy(project) if project else {}
    remove = {str(x).casefold() for x in policy.get("borrow_remove", [])}
    add = policy.get("borrow_add", {}) if isinstance(policy.get("borrow_add"), dict) else {}
    out = {}
    for key in ("conferences", "journals", "math_journals", "labs"):
        names = [str(x) for x in cfg.get(key, [])] + [str(x) for x in add.get(key, [])]
        out[key] = [n for i, n in enumerate(names) if n.casefold() not in remove and n.casefold() not in {m.casefold() for m in names[:i]}]
    return out


_BORROW_ALIASES = {
    "nips": "NeurIPS", "acm-mm": "ACM MM", "acm multimedia": "ACM MM", "medical image analysis": "MedIA",
    "ieee transactions on pattern analysis and machine intelligence": "TPAMI", "ieee tpami": "TPAMI", "pami": "TPAMI",
    "international journal of computer vision": "IJCV", "journal of machine learning research": "JMLR",
    "ieee transactions on image processing": "TIP", "ieee tip": "TIP",
    "ieee transactions on medical imaging": "TMI", "ieee tmi": "TMI",
    "ieee transactions on neural networks and learning systems": "TNNLS",
    "ieee transactions on knowledge and data engineering": "TKDE",
    "ieee transactions on visualization and computer graphics": "TVCG",
    "journal of the american statistical association": "JASA", "the annals of statistics": "Annals of Statistics",
    "journal of the royal statistical society series b": "JRSS B", "the web conference": "WWW",
}


def borrow_check(venue="", lab="", project=None):
    """Is this an acceptable source to borrow a method from? Returns {ok, via, name, reason}."""
    text = re.sub(r"\b(?:19|20)\d{2}\b", "", str(venue or "")).strip(" ,.-")
    text = re.sub(r"^(?:the |proceedings of (?:the )?)", "", text, flags=re.I)
    text = re.sub(r"^proc\.?\s+(?:of\s+)?", "", text, flags=re.I)
    text = re.sub(r"\s*\((?:highlight|oral|spotlight|best paper)\)$", "", text, flags=re.I).strip()
    pol = borrow_policy(project)
    if text and (WORKSHOP.search(text) or SATELLITE.search(text) or re.search(r"findings|demo|short paper|extended abstract", text, re.I)):
        return dict(ok=False, via="", name=text, reason="Workshop、Findings、短文或演示轨道不可借方法")
    if text:
        key = _BORROW_ALIASES.get(text.casefold(), text)
        for group in ("conferences", "journals", "math_journals"):
            for name in pol[group]:
                if key.casefold() == name.casefold():
                    return dict(ok=True, via=group, name=name, reason="白名单载体")
            if group == "conferences":
                for name in pol[group]:
                    if name in TOP and re.fullmatch(TOP[name], text, re.I):
                        return dict(ok=True, via=group, name=name, reason="白名单载体")
    if lab and re.fullmatch(r"(?:arxiv(?: preprint)?|preprint|tech(?:nical)? report|技术报告|预印本)?", text, re.I):
        for name in pol["labs"]:
            if str(lab).strip().casefold() == name.casefold():
                return dict(ok=True, via="labs", name=name, reason="知名 AI 机构技术报告（例外）")
        return dict(ok=False, via="", name=str(lab), reason="机构不在大厂例外名单：%s" % lab)
    return dict(ok=False, via="", name=text, reason="不在方法借鉴白名单（config/venues.json borrow 段）" if text else "未写出处")
