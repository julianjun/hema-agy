"""Portable rows only. Rebuild SQLite indexes locally without executing SQL from a dump."""
import gzip
import json
import re
from itertools import chain, islice
from pathlib import Path

from rh.atlas.store import Atlas
from rh.util import read_json, write_json

TABLES = ("papers", "methods_core", "wr025_evidence", "wr025_coverage", "harvests")
BATCH = 10000
METHOD_FORMAT = "paper-overrides-v1"
PAPER_KEYS = {"original_title": "title", "paper_url": "url"}
# Never export credentials, private download links or local files in bibliographic metadata.
SECRETS = re.compile(r"(?i)(?:-----BEGIN (?:[\w ]+ )?PRIVATE KEY|\bgh[pousr]_[\w-]{25,}|"
                     r"github_pat_[\w-]{25,}|hf_[a-z0-9]{25,}|\bsk-[a-z0-9_-]{30,}|"
                     r"(?:[?&](?:access_token|api_key|x-amz-signature|signature|token)=)[^&#\s]{6,}|"
                     r"https?://[^/\s:]+:[^/\s@]+@|data:image/[^;]+;base64,)")


def checked(text):
    if SECRETS.search(text) or "\0" in text:
        raise ValueError("疑似凭据、内嵌图片或二进制内容，请在本地核对")
    return text


def method_row(db, columns, row, *, restore=False):
    """Keep the method-specific fields and any differences, including explicit nulls."""
    values = row if restore else dict(zip(columns, row))
    paper = db.execute("SELECT * FROM papers WHERE id=?", (values["paper_id"],)).fetchone()
    base = dict(paper) if paper is not None else {}
    if restore:
        return [values[c] if c in values else base[PAPER_KEYS.get(c, c)] for c in columns]
    return {k: v for k, v in values.items()
            if k == "paper_id" or base.get(PAPER_KEYS.get(k, k), object()) != v}


def export(folder, db):
    folder.mkdir(parents=True, exist_ok=True)
    index = {}
    with Atlas(db, read_only=True) as atlas:
        atlas.db.execute("BEGIN")
        for table in TABLES:
            order = {"papers": "id", "methods_core": "paper_id", "harvests": "id"}.get(table, "1,2,3,4")
            cursor = atlas.db.execute(f"SELECT * FROM {table} ORDER BY {order}")
            columns = [c[0] for c in cursor.description]
            index[table] = entry = {"columns": columns, "rows": 0, "files": []}
            if table == "methods_core":
                entry["format"] = METHOD_FORMAT
            for first in cursor:
                filename = "%s-%03d.jsonl.gz" % (table, len(entry["files"]))
                entry["files"].append(filename)
                with (folder / filename).open("wb") as raw:
                    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=6) as out:
                        for row in chain([first], islice(cursor, BATCH - 1)):
                            values = method_row(atlas.db, columns, row) if table == "methods_core" else list(row)
                            line = json.dumps(values, ensure_ascii=False, separators=(",", ":"))
                            out.write((checked(line.replace(str(Path.home()), "~")) + "\n").encode())
                            entry["rows"] += 1
    write_json(folder / "index.json", index)


def rows(folder, table, entry, db=None):
    count = 0
    compact = entry.get("format") == METHOD_FORMAT and table == "methods_core"
    if "format" in entry and not compact:
        raise ValueError("未知的文献格式 " + table)
    for i, filename in enumerate(entry["files"]):
        if filename != "%s-%03d.jsonl.gz" % (table, i):
            raise ValueError(filename)
        with gzip.open(folder / filename, "rt", encoding="utf-8") as f:
            for line in f:
                count += 1
                row = json.loads(line)
                yield method_row(db, entry["columns"], row, restore=True) if compact else row
    if count != entry["rows"]:
        raise ValueError("文献条数不符 " + table)


def restore(folder, db):
    if db.exists():
        raise ValueError("需要新的临时数据库")
    index = read_json(folder / "index.json")
    with Atlas(db) as atlas, atlas.db:
        conn = atlas.db
        for name in TABLES:
            columns = index[name]["columns"]
            if not all(re.fullmatch("[a-z][a-z_0-9]*", c) for c in columns):
                raise ValueError("无效的文献列名")
            names = ",".join('"%s"' % c for c in columns)
            conn.execute(f"CREATE TABLE IF NOT EXISTS {name} ({names})")
            marks = ",".join("?" * len(columns))
            conn.executemany(f"INSERT INTO {name} ({names}) VALUES ({marks})", rows(folder, name, index[name], conn))
        if atlas.fts:
            conn.execute("INSERT INTO pfts(rowid,title,abstract,keywords,extra) "
                         "SELECT id,title,abstract,keywords,'' FROM papers")
        if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("文献库无法通过一致性检查")
    return {k: index[k]["rows"] for k in TABLES}
