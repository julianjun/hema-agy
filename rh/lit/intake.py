"""Resolve a supplied citation and enrich an admitted record with sourced notes."""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from .. import records
from ..util import RHError
from . import library as L, sources as S, venues, verify as V

DOI = re.compile(r"10\.\d{4,9}/[^\s<>\"?#]+", re.I)
ARXIV = re.compile(r"(?:arxiv:|https?://(?:www\.)?arxiv\.org/(?:abs|pdf|html)/)?(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?/?$",re.I)


class CitationTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields={}
    def handle_starttag(self,tag,attrs):
        if tag=="meta":
            data=dict(attrs)
            name=data.get("name") or data.get("property") or ""
            if name.lower() in ("citation_doi","citation_title","dc.title","og:title"):
                self.fields[name.lower()]=data.get("content","")


def resolve_target(target, allow_file):
    value=target.strip()
    if not value or len(value)>4096:
        raise RHError("请输入论文标题、arXiv、DOI 或论文链接")
    url = urlsplit(value) if value.startswith(("http://","https://")) else None
    if url:
        value=unquote(value)
    ax=ARXIV.fullmatch(value.split("?", 1)[0].split("#", 1)[0] if url else value)
    if ax:
        return {"arxiv_id":ax.group(1)}
    doi=DOI.search(value)
    if doi:
        return {"doi":S.norm_doi(doi.group(0))}
    if url:
        # Restrict outbound requests to bibliographic APIs. Resolve generic
        # landing-page URLs by matching an indexed location, never using a
        # user-supplied host as an HTTP destination.
        # Resolve common proceedings pages through their public metadata
        # (the known repositories below host the actual publication records).
        known={"papers.miccai.org","openaccess.thecvf.com","proceedings.mlr.press",
               "papers.nips.cc","proceedings.neurips.cc","openreview.net","pubmed.ncbi.nlm.nih.gov",
               "www.nature.com","link.springer.com","www.mdpi.com","aclanthology.org"}
        if url.scheme=="https" and url.netloc.lower() in known:
            class PublicationRedirect(HTTPRedirectHandler):
                def redirect_request(self,req,fp,code,msg,headers,newurl):
                    dest=urlsplit(newurl)
                    if dest.scheme!="https" or dest.netloc.lower() not in known:
                        raise RHError("出版页重定向到未识别来源，请提供 DOI 或标题")
                    return super().redirect_request(req,fp,code,msg,headers,newurl)
            try:
                with build_opener(PublicationRedirect()).open(Request(target),timeout=12) as response:
                    tags=CitationTags()
                    tags.feed(response.read(2_000_000).decode("utf-8","replace"))
                tags=tags.fields
                title=tags.get("citation_title") or tags.get("dc.title") or tags.get("og:title")
                if title or tags.get("citation_doi"):
                    return {"title":title,"doi":tags.get("citation_doi")}
            except OSError:
                pass
        query=unquote(url.path.rsplit("/",1)[-1]).replace("_"," ").replace("-"," ")
        for term in (value, query[:180]):
            for p in S.search("openalex",term,limit=8).get("papers",[]):
                if (p.get("url") or "").rstrip("/")==target.rstrip("/"):
                    return p
        raise RHError("索引未确认这个网址对应的论文，请提供 DOI、arXiv 或英文标题")
    if allow_file and len(value)<1024:
        path=Path(value).expanduser()
        if path.suffix.lower() in (".pdf",".txt",".md") and path.is_file():
            if path.suffix.lower()==".pdf":
                with path.open("rb") as f:
                    prefix=f.read(256000)
                title=re.search(rb"/Title\s*\(([^()]{4,400})\)",prefix)
                return {"title":title.group(1).decode("utf-8","replace") if title else path.stem.replace("_"," ").replace("-"," ")}
            from ..webresearch import parse_reply
            content=path.read_text(encoding="utf-8")
            parsed=parse_reply(content)["papers"]
            if len(parsed)>1:
                raise RHError("请一次投喂一条结构化文献记录")
            if parsed:
                return parsed[0]
            title=re.search(r"(?im)^(?:title\s*[:：]|#\s+)\s*(.+)$",content)
            doi=DOI.search(content)
            if title or doi:
                return {"title": title.group(1) if title else None,
                        "doi": S.norm_doi(doi.group()) if doi else None}
            first = next((line.strip() for line in content.splitlines() if line.strip()), path.stem)
            return resolve_target(first, allow_file=False)
    if value.startswith(("/","./","../","~/")):
        raise RHError("未识别的文件路径，请使用本地 CLI 读取 PDF、MD 或 TXT")
    return {"title":value}


def add(project,target,tier="auto",focus="domain_data",code=None,note=None,via="cli"):
    if tier == "auto" and not venues.auto_keep_top(project):
        tier = "inbox"
    if tier not in L.TIERS+("auto","inbox"):
        raise RHError("无效档位")
    supplied=resolve_target(target,allow_file=via=="cli")
    verified=V.verify_one(supplied)
    if verified.get("status")!="verified":
        raise RHError("元数据未核实："+str(verified.get("reason") or verified.get("status")))
    matched=verified["matched"]
    if supplied.get("title") and V._ratio(supplied["title"],matched["title"])<0.9:
        raise RHError("题名与检索记录不匹配")
    row=dict(supplied,**{k:v for k,v in matched.items() if v is not None})
    if row.get("doi") and not row.get("abstract"):
        status,body=S.http.get("https://api.openalex.org/works/doi:"+row["doi"],retries=0)
        if status==200 and body:
            matches=S.parse_openalex(body)
            if matches and S.norm_title(matches[0]["title"])==S.norm_title(row["title"]):
                row["abstract"]=matches[0].get("abstract")
    row.update(**L.verification_fields(supplied, verified), read_depth="abstract-only",
               evidence_loc="书目与摘要" if row.get("abstract") else "仅题名及书目，索引未提供摘要")
    row["code"]=code or row.get("code") or "none"
    if note:
        row["note"]=note
    p=L.admission(project,L.normalize(row))
    with L.transaction(project) as store:
        key=L.locate(store,p)
        old=store.get(key)
        if old and old["retention_tier"]=="reject":
            raise RHError("该文已拉黑，请由人类在待选择区撤销")
        if old and (tier=="inbox" or (tier=="auto" and not L.can_upgrade(old,p))):
            return L.select(old,L.META)
        if old and tier=="auto":
            # A newly resolved DOI can identify a previously queued preprint.
            # Keep its extraction and reading evidence, update only the citation.
            citation=L.select(p,("title","venue","year","venue_type","url","doi","arxiv_id","authors",
                                 "gate","reason","badge","badge_label"))
            p=dict(old,**citation)
            p.update(L.verification_fields(supplied,verified))
        elif old:
            if via=="cli":
                records.require_human("文献入库裁决")
            p=dict(p,**old)
        p["key"]=key
        if tier == "auto":
            L.apply_gate(p, via=via, make_cards=not p.get("no_cards"))
        else:
            L.set_tier(p,tier,focus,via)
            p["decision_source"]="manual"
            if via=="cli":
                import os
                p["by"]=os.environ.get("RH_AGENT") or "human"
        store[key]=p
    return L.retained(p)


def deepen(project,key,source,depth):
    if not source:
        from .. import webresearch
        items=L.hub(project)["library"]
        p=next((r for t in ("full","partial") for r in items[t] if r["key"]==key),None)
        if p is None:
            raise RHError("只可补读已完整或部分保留的文献")
        return webresearch.build(project,"deepread",p["title"],papers=[p["title"]])
    text=Path(source).read_text(encoding="utf-8")
    if Path(source).suffix.lower()==".json":
        data=json.loads(text)
    else:
        from ..webresearch import parse_reply
        rows=parse_reply(text)["papers"]
        if rows:
            data=rows[0]
        else:
            data={m.group(1):m.group(2).strip() for m in re.finditer(
                r"(?ms)^([a-z_]+):\s*(.+?)(?=^[a-z_]+:|\Z)",text)}
    if not isinstance(data,dict) or not data.get("evidence_loc"):
        raise RHError("补读记录需要 evidence_loc（章节、表号或代码文件定位）")
    depth=depth or data.get("read_depth")
    if depth not in L.DEPTHS[1:]:
        raise RHError("请注明实际阅读深度 full-text 或 full-text+code")
    if depth=="full-text+code" and not data.get("code_inspection"):
        raise RHError("请在 code_inspection 记录实查仓库、配置或权重许可")
    with L.transaction(project) as store:
        p=store.get(key)
        if not p or p["retention_tier"] not in ("full","partial"):
            raise RHError("只可补读已完整或部分保留的文献")
        if data.get("title") and S.norm_title(data["title"])!=S.norm_title(p["title"]):
            raise RHError("补读文档题名与目标不一致")
        updates=L.select(L.canonical_fields(data),L.EXTRACTION+("evidence_loc","code"))
        if not any(updates.get(k) for k in ("method_summary","key_findings","takeaway_domain_data","code_inspection","data_and_splits","takeaway_algo")):
            raise RHError("补读文件缺少实查内容")
        updates["read_depth"]=depth
        p.update(updates)
        p["deepened_fields"]=sorted(set(p.get("deepened_fields",[]))|set(updates))
        L.gap_update(p)
    return L.retained(p)
