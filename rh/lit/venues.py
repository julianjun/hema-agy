"""Venue classification: top venue / workshop / preprint / not-accepted, plus oral/spotlight/award flags.

`top` is a curated list of venues that matter for CV / ML / Medical AI papers (edit TOP or set
RH_TOP_VENUES="regex1;regex2"). CCF ranks are *not* guessed here: they are taken verbatim from
OpenAlex `source.listed_in` when a source provides them.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional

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
