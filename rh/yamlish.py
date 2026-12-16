"""A small, dependency-free YAML subset (load + dump).

Supported: block mappings and sequences (by indentation), sequences of mappings,
flow lists/dicts (``[a, b]``, ``{k: v}``), quoted and plain scalars, booleans,
null, ints, floats, comments, and ``|`` / ``>`` block scalars.  This covers every
file the harness reads or writes (config/models.yaml and record frontmatter).
If PyYAML is importable we do NOT use it: one parser everywhere keeps behaviour
identical on every machine.
"""
from __future__ import annotations

import json
import re
from typing import Any, List, Tuple

__all__ = ["load", "dump", "YamlError"]


class YamlError(ValueError):
    pass


_INT = re.compile(r"^[-+]?\d+$")
_FLOAT = re.compile(r"^[-+]?(\d+\.\d*|\.\d+|\d+)([eE][-+]?\d+)?$")


def _strip_comment(line: str) -> str:
    out = []
    quote = None
    prev = " "
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        else:
            if ch in ("'", '"') and (prev in " \t[{,:-" or not out):
                quote = ch
            elif ch == "#" and prev in " \t":
                break
            out.append(ch)
        prev = ch
    return "".join(out).rstrip()


def _scalar(tok: str) -> Any:
    t = tok.strip()
    if t == "":
        return None
    if t[0] in "[{":
        val, rest = _flow(t, 0)
        if t[rest:].strip():
            raise YamlError("trailing text after flow value: %r" % tok)
        return val
    if t[0] == '"':
        if not t.endswith('"') or len(t) < 2:
            raise YamlError("unterminated string: %r" % tok)
        try:
            return json.loads(t)
        except ValueError:
            return t[1:-1]
    if t[0] == "'":
        if not t.endswith("'") or len(t) < 2:
            raise YamlError("unterminated string: %r" % tok)
        return t[1:-1].replace("''", "'")
    low = t.lower()
    if low in ("null", "~"):
        return None
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if _INT.match(t):
        try:
            return int(t)
        except ValueError:
            return t
    if _FLOAT.match(t):
        try:
            return float(t)
        except ValueError:
            return t
    return t


def _flow(s: str, i: int) -> Tuple[Any, int]:
    """Parse a flow collection or scalar starting at s[i]; return (value, next_index)."""
    while i < len(s) and s[i] in " \t":
        i += 1
    if i >= len(s):
        return None, i
    ch = s[i]
    if ch == "[":
        i += 1
        items: List[Any] = []
        while True:
            while i < len(s) and s[i] in " \t,":
                i += 1
            if i >= len(s):
                raise YamlError("unterminated flow list")
            if s[i] == "]":
                return items, i + 1
            val, i = _flow(s, i)
            items.append(val)
    if ch == "{":
        i += 1
        d = {}
        while True:
            while i < len(s) and s[i] in " \t,":
                i += 1
            if i >= len(s):
                raise YamlError("unterminated flow mapping")
            if s[i] == "}":
                return d, i + 1
            j = i
            if s[j] in "'\"":
                q = s[j]
                j = s.index(q, j + 1) + 1
            while j < len(s) and s[j] != ":":
                j += 1
            key = _scalar(s[i:j])
            val, i = _flow(s, j + 1)
            d[str(key)] = val
    if ch in "'\"":
        q = ch
        j = i + 1
        while j < len(s):
            if s[j] == "\\" and q == '"':
                j += 2
                continue
            if s[j] == q:
                if q == "'" and j + 1 < len(s) and s[j + 1] == "'":
                    j += 2
                    continue
                break
            j += 1
        return _scalar(s[i : j + 1]), j + 1
    j = i
    while j < len(s) and s[j] not in ",]}":
        j += 1
    return _scalar(s[i:j]), j


class _Lines:
    def __init__(self, text: str):
        self.raw = text.replace("\r\n", "\n").replace("\t", "  ").split("\n")
        self.items: List[Tuple[int, str, int]] = []  # (indent, content, raw index)
        for idx, line in enumerate(self.raw):
            stripped = _strip_comment(line)
            if not stripped.strip() or stripped.strip() in ("---", "..."):
                continue
            ind = len(stripped) - len(stripped.lstrip(" "))
            self.items.append((ind, stripped.strip(), idx))
        self.pos = 0

    def peek(self):
        return self.items[self.pos] if self.pos < len(self.items) else None


def _split_key(content: str):
    """Return (key, rest) when content is 'key: rest' / 'key:'; else None."""
    if content.startswith(("'", '"')):
        q = content[0]
        end = content.find(q, 1)
        if end > 0 and content[end + 1 : end + 2] == ":":
            rest = content[end + 2 :]
            if rest == "" or rest[0] == " ":
                return content[1:end], rest.strip()
        return None
    m = re.match(r"^([^:\[\]{}#,]+?):(\s+(.*))?$", content)
    if not m:
        return None
    return m.group(1).strip(), (m.group(3) or "").strip()


def _block_scalar(lines: _Lines, style: str, parent_indent: int) -> str:
    # Use raw lines so comments/blank lines inside the block are preserved.
    start_item = lines.peek()
    if start_item is None:
        return ""
    raw = lines.raw
    first_idx = start_item[2]
    ind = start_item[0]
    if ind <= parent_indent:
        return ""
    out = []
    idx = first_idx
    while idx < len(raw):
        line = raw[idx].replace("\t", "  ")
        if line.strip() == "":
            out.append("")
            idx += 1
            continue
        cur = len(line) - len(line.lstrip(" "))
        if cur < ind:
            break
        out.append(line[ind:])
        idx += 1
    # advance logical cursor past consumed raw lines
    while lines.peek() is not None and lines.peek()[2] < idx:
        lines.pos += 1
    chomp = style[1:] if len(style) > 1 else ""
    while out and out[-1] == "" and chomp != "+":
        out.pop()
    if style.startswith(">"):
        paras, cur_p = [], []
        for ln in out:
            if ln == "":
                paras.append(" ".join(cur_p))
                cur_p = []
            else:
                cur_p.append(ln.strip())
        paras.append(" ".join(cur_p))
        text = "\n".join(paras)
    else:
        text = "\n".join(out)
    return text if chomp == "-" else text + "\n"


def _parse_block(lines: _Lines, indent: int) -> Any:
    item = lines.peek()
    if item is None:
        return None
    ind, content, _ = item
    if content.startswith("- ") or content == "-":
        return _parse_seq(lines, ind)
    return _parse_map(lines, ind)


def _value_after_key(lines: _Lines, rest: str, ind: int) -> Any:
    if rest in ("|", "|-", "|+", ">", ">-", ">+"):
        return _block_scalar(lines, rest, ind)
    if rest == "":
        nxt = lines.peek()
        if nxt is None:
            return None
        if nxt[0] > ind:
            return _parse_block(lines, nxt[0])
        if nxt[0] == ind and (nxt[1].startswith("- ") or nxt[1] == "-"):
            return _parse_seq(lines, ind)
        return None
    return _scalar(rest)


def _parse_map(lines: _Lines, indent: int) -> dict:
    d: dict = {}
    while True:
        item = lines.peek()
        if item is None or item[0] < indent:
            return d
        ind, content, rawi = item
        if ind > indent:
            raise YamlError("unexpected indentation at line %d" % (rawi + 1))
        if content.startswith("- "):
            return d
        kv = _split_key(content)
        if kv is None:
            raise YamlError("expected 'key: value' at line %d: %r" % (rawi + 1, content))
        lines.pos += 1
        key, rest = kv
        d[key] = _value_after_key(lines, rest, ind)


def _parse_seq(lines: _Lines, indent: int) -> list:
    out: list = []
    while True:
        item = lines.peek()
        if item is None or item[0] < indent:
            return out
        ind, content, rawi = item
        if ind > indent:
            raise YamlError("unexpected indentation at line %d" % (rawi + 1))
        if not (content.startswith("- ") or content == "-"):
            return out
        rest = content[1:].strip()
        lines.pos += 1
        if rest == "":
            nxt = lines.peek()
            out.append(_parse_block(lines, nxt[0]) if nxt and nxt[0] > ind else None)
            continue
        kv = _split_key(rest) if not rest.startswith(("[", "{")) else None
        if kv is None:
            out.append(_scalar(rest))
            continue
        # sequence item that is a mapping: "- key: v" with siblings at ind+2
        child_indent = ind + (len(content) - len(content[1:].lstrip()))
        key, krest = kv
        m = {key: _value_after_key(lines, krest, child_indent)}
        nxt = lines.peek()
        if nxt is not None and nxt[0] == child_indent and not nxt[1].startswith("- "):
            m.update(_parse_map(lines, child_indent))
        out.append(m)


def load(text: str) -> Any:
    lines = _Lines(text)
    if lines.peek() is None:
        return None
    first = lines.peek()
    if first[1].startswith(("[", "{")) and len(lines.items) == 1:
        return _scalar(first[1])
    val = _parse_block(lines, first[0])
    if lines.peek() is not None:
        raise YamlError("could not parse line %d" % (lines.peek()[2] + 1))
    return val


# ─── dump ──────────────────────────────────────────────────────────────────

_PLAIN_OK = re.compile(r"^[A-Za-z0-9_./@()一-鿿　-〿＀-￯+-][^:#\n]*$")


def _fmt_scalar(v: Any) -> str:
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, (int, float)):
        return repr(v) if isinstance(v, float) else str(v)
    s = str(v)
    if s == "":
        return '""'
    low = s.lower()
    needs_quote = (
        not _PLAIN_OK.match(s)
        or low in ("null", "~", "true", "false", "yes", "no", "on", "off")
        or _INT.match(s)
        or _FLOAT.match(s)
        or s != s.strip()
        or s.startswith(("- ", "-"))
        or ": " in s
        or " #" in s
    )
    return json.dumps(s, ensure_ascii=False) if needs_quote else s


def _dump(v: Any, indent: int, out: List[str]) -> None:
    pad = " " * indent
    if isinstance(v, dict):
        if not v:
            out[-1] += " {}" if out else "{}"
            return
        for k, val in v.items():
            key = _fmt_scalar(str(k))
            if isinstance(val, dict) and val:
                out.append("%s%s:" % (pad, key))
                _dump(val, indent + 2, out)
            elif isinstance(val, list) and val and not _is_short_scalar_list(val):
                out.append("%s%s:" % (pad, key))
                _dump(val, indent, out)
            elif isinstance(val, str) and "\n" in val:
                out.append("%s%s: |%s" % (pad, key, "" if val.endswith("\n") else "-"))
                for ln in val.rstrip("\n").split("\n"):
                    out.append((pad + "  " + ln) if ln else "")
            else:
                out.append("%s%s: %s" % (pad, key, _inline(val)))
    elif isinstance(v, list):
        for item in v:
            if isinstance(item, dict) and item:
                sub: List[str] = []
                _dump(item, indent + 2, sub)
                first = sub[0]
                out.append(pad + "- " + first[indent + 2 :])
                out.extend(sub[1:])
            elif isinstance(item, list) and item:
                out.append(pad + "- " + _inline(item))
            else:
                out.append(pad + "- " + _inline(item))
    else:
        out.append(pad + _fmt_scalar(v))


def _is_short_scalar_list(val: list) -> bool:
    if not all(not isinstance(x, (dict, list)) for x in val):
        return False
    if any(isinstance(x, str) and "\n" in x for x in val):
        return False
    return len(_inline(val)) <= 100


def _inline(v: Any) -> str:
    if isinstance(v, list):
        return "[" + ", ".join(_inline(x) for x in v) + "]"
    if isinstance(v, dict):
        if not v:
            return "{}"
        return "{" + ", ".join("%s: %s" % (_fmt_scalar(str(k)), _inline(x)) for k, x in v.items()) + "}"
    if isinstance(v, str) and "\n" in v:
        return json.dumps(v, ensure_ascii=False)
    return _fmt_scalar(v)


def dump(data: Any) -> str:
    out: List[str] = []
    if isinstance(data, (dict, list)):
        _dump(data, 0, out)
    else:
        out.append(_fmt_scalar(data))
    return "\n".join(out) + "\n"
