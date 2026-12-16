"""Human curation. Live ledger readers never need to enumerate the recycle directory."""
from __future__ import annotations

import contextlib
import math
import os
import re
import shutil
from pathlib import Path

from .util import RHError, file_lock, now_iso, read_json, slugify, write_json

EID = re.compile(r'EXP-[0-9]{3,}')
PROTECTED = {'.pt', '.pth', '.ckpt', '.safetensors', '.onnx', '.bin', '.h5', '.hdf5',
             '.weight', '.weights', '.pkl', '.npz', '.npy', '.dcm', '.tiff', '.svs', '.parquet'}
RESERVED = {'data', 'dataset', 'datasets', 'checkpoints', 'weights', 'baselines', '.git', '.research'}
ARCHIVABLE = {'succeeded', 'failed', 'cancelled', 'imported', 'lost', 'planned'}


def _check_id(value):
    if not isinstance(value, str) or not EID.fullmatch(value):
        raise RHError('无效实验编号')
    return value


def _root(project, recycled=False):
    base = Path(project).resolve()
    target = base / ('.research/recycle/experiments' if recycled else 'experiments')
    if target.resolve() != target or target.is_symlink():
        raise RHError('实验区或回收站不能是符号链接')
    return target


def _locate(root, eid):
    _check_id(eid)
    hits = [p for p in root.glob(eid + '*') if p.name == eid or p.name.startswith(eid + '-')]
    if len(hits) != 1 or hits[0].is_symlink() or not hits[0].is_dir():
        raise RHError('%s 不在所选位置或存在同名冲突，请刷新' % eid)
    path = hits[0]
    src = path / 'meta.json'
    if src.is_symlink() or not src.is_file():
        raise RHError('实验元数据不可读')
    meta = read_json(src)
    if not isinstance(meta, dict) or meta.get('id') != eid:
        raise RHError('实验目录与编号不一致')
    return path, meta


def _files(path, meta):
    """No referenced file is followed. The whole subtree must be ledger-owned."""
    if os.path.ismount(path):
        raise RHError('实验目录是挂载点，无法清理')
    if meta.get('status') not in ARCHIVABLE:
        raise RHError('无法清理运行中或状态未知的实验')
    if (meta.get('artifacts') or {}).get('checkpoints'):
        raise RHError('实验关联了受保护的模型权重，无法清理')
    if meta.get('status') in ('lost', 'cancelled', 'failed') and meta.get('pid'):
        from .ledger import _pid_alive
        if _pid_alive(meta['pid']):
            raise RHError('进程尚未退出，无法清理')
    count = size = 0
    for p in path.rglob('*'):
        if p.is_symlink() or p.name.lower() in RESERVED or set(s.lower() for s in p.suffixes) & PROTECTED:
            raise RHError('目录含链接、数据或权重等受保护文件，已停止')
        if p.is_dir() and not os.path.ismount(p):
            continue
        if not p.is_file():
            raise RHError('实验目录含挂载点或特殊文件，已停止')
        count += 1
        size += p.stat().st_size
    return count, size


def recycled_experiments(project):
    root = _root(project, True)
    rows = []
    for p in sorted(root.glob('EXP-*'), reverse=True):
        match = EID.match(p.name)
        if not match:
            continue
        path, meta = _locate(root, match.group())
        count, size = _files(path, meta)
        custom = read_json(path/'reader.json', {}) or {}
        display = (meta.get('human_digest') or {}).get('display') or {}
        title = custom.get('title',display.get('title',meta.get('title'))) or meta['id']
        rows.append(dict(id=meta['id'], title=title, files=count, bytes=size,
                         created=meta.get('created'), status=meta.get('status')))
    return rows


def sequence(project, floor=None):
    # Just a high-water number. No catalog of purged experiment IDs or payloads.
    path = project / '.research' / 'exp-sequence'
    n = 0
    if path.exists():
        n = read_json(path)
        if type(n) is not int or n < 0:
            raise RHError('实验编号计数器损坏')
    if floor is not None and floor > n:
        write_json(path, floor)
        n = floor
    return n


def change_experiments(project, ids, op, *, confirm='', source='active'):
    """Validate the batch before a rename. Purge requires a single exact ID and explicit source."""
    if not isinstance(ids, list) or not 1 <= len(ids) <= 500:
        raise RHError('请勾选 1–500 项')
    ids = sorted(_check_id(x) for x in ids)
    if len(ids) != len(set(ids)) or op not in ('archive', 'restore', 'purge'):
        raise RHError('编号重复或操作无效')
    if source not in ('active', 'bin') or (op=='restore' and source!='bin') or (op=='archive' and source!='active'):
        raise RHError('操作来源不符')
    if op == 'purge' and (len(ids) != 1 or confirm != '永久删除 ' + ids[0]):
        raise RHError('永久删除须逐项输入确认语和完整实验编号')
    project = Path(project).resolve()
    locks = project / '.research/locks'
    with file_lock(locks / 'exp.lock'), contextlib.ExitStack() as stack:
        src, dst = _root(project, source=='bin'), _root(project, source!='bin')
        pairs = []
        for eid in ids:
            stack.enter_context(file_lock(locks / ('refresh-%s.lock' % slugify(eid, 20))))
            path, meta = _locate(src, eid)
            _files(path, meta)
            if any(x.name == eid or x.name.startswith(eid+'-') for x in dst.glob(eid+'*')):
                raise RHError('%s 目标位置存在同号实验，已停止' % eid)
            pairs.append((path, dst / path.name))
        sequence(project, max(int(x[4:]) for x in ids))
        if op == 'purge':
            if not shutil.rmtree.avoids_symlink_attacks:
                raise RHError('本系统不支持安全清理实验目录')
            # Single verified child, never a path provided by the browser.
            shutil.rmtree(pairs[0][0])
        else:
            dst.mkdir(parents=True, exist_ok=True, mode=0o700)
            moved = []
            try:
                for old, new in pairs:
                    old.rename(new)
                    moved.append((old, new))
            except OSError as exc:
                for old, new in reversed(moved):
                    new.rename(old)
                raise RHError('移动未完成，已回退：%s' % exc) from exc
        from . import notes
        with notes._lock(project):
            if notes.journal_path(project).is_file():
                notes._render(project, notes.read_events(project))
    return {'ids': ids, 'op': op}


def active_links(project, note, hidden):
    """Annotations follow their parent. Keep independent and mixed-source notes visible."""
    refs = note.get('about') or []
    if not refs or note.get('type') == 'direction':
        return True
    # Dispatch entries have a primary task plus optional cross-references.
    if refs[0] in hidden and note.get('text', '').startswith(('【看板派活 ', '【聊天派活 ', '【方案修改意见 ')):
        return False
    root = Path(project) / 'experiments'
    for ref in refs:
        if ref in hidden:
            continue
        if not EID.fullmatch(ref) or int(ref[4:]) > sequence(Path(project)):
            return True
        if any(root.glob(ref+'-*')) or (root/ref).is_dir():
            return True
    return False


def validate_display(data):
    """Portable result panel. Only bounded text and numbers, never markup or arbitrary URLs."""
    if not isinstance(data, dict) or set(data) - {'title','label','columns','rows','caption','unit','report','priority'}:
        raise RHError('展示配置字段无效')
    for key, cap in [('title',64),('label',48),('unit',10),('caption',180),('report',300)]:
        if not isinstance(data.get(key,''),str) or len(data.get(key,'')) > cap:
            raise RHError('请缩短展示字段 '+key)
    if data.get('priority','normal') not in ('main','normal','support'):
        raise RHError('展示优先级应为 main、normal 或 support')
    if data.get('report'):
        file = Path(data['report'])
        if file.parts[:1] != ('research',) or '..' in file.parts or file.suffix != '.html':
            raise RHError('仅支持 research 下的离线 HTML 报告')
    cols, rows = data.get('columns',[]), data.get('rows',[])
    if not isinstance(cols, list) or not isinstance(rows, list):
        raise RHError('结果表的列与行应为列表')
    if cols or rows:
        if not isinstance(cols,list) or not 1<=len(cols)<=8 or not all(isinstance(x,str) and 0<len(x)<=32 for x in cols):
            raise RHError('结果表需要 1–8 个短列名')
        if not isinstance(rows,list) or not 1<=len(rows)<=12:
            raise RHError('结果表需要 1–12 行')
        for row in rows:
            if not isinstance(row,list) or len(row)!=len(cols)+1 or not isinstance(row[0],str) or not 1<=len(row[0])<=48:
                raise RHError('每行需要行名和匹配的数值')
            if not all(x is None or type(x) in (float,int) and abs(x)<1e20 and math.isfinite(x) for x in row[1:]):
                raise RHError('表格单元格只允许有限数值或 null')
    return data


def reader_view(project, meta, view):
    display = (meta.get('human_digest') or {}).get('display') or {}
    try:
        view['display'] = validate_display(display)
    except RHError:
        view['display'] = {}
    if not meta.get('_dir'):
        return view
    custom = read_json(Path(project) / meta['_dir'] / 'reader.json', {}) or {}
    for key in ('why_human', 'how_brief', 'takeaway', 'guardrails'):
        if key in custom:
            view[key] = custom[key]
    if 'title' in custom:
        view['display'] = dict(view['display'], title=custom['title'] or meta['id'])
    view['off_home'] = bool(custom.get('off_home'))
    view['personal'] = bool(custom)
    view['no_chart'] = bool(custom.get('no_chart'))
    if custom.get('no_chart'):
        view.update(figures=[], tables=[], badcases=[])
        view['display'] = {k:v for k,v in view['display'].items() if k in ('title','priority')}
    return view


def edit_summary(project, eid, fields):
    """Reader edits supersede future automatic digests, including intentionally empty fields."""
    _check_id(eid)
    if not isinstance(fields,dict) or set(fields)-{'title','off_home','why_human','how_brief','takeaway','guardrails','no_chart'}:
        raise RHError('摘要字段不支持')
    for key, value in fields.items():
        if key=='title' and isinstance(value,str) and len(value)<=120:
            continue
        if key in ('off_home','no_chart') and type(value) is bool:
            continue
        if key=='guardrails' and isinstance(value,list) and len(value)<=4 and all(isinstance(x,str) and len(x)<=500 for x in value):
            continue
        if key in ('why_human','how_brief','takeaway') and isinstance(value,str) and len(value)<=2000:
            continue
        raise RHError('摘要过长或格式错误')
    with file_lock(Path(project)/'.research/locks'/('refresh-%s.lock'%slugify(eid,20))):
        path,_ = _locate(_root(project),eid)
        write_json(path/'reader.json',fields)
    return {'id':eid}


def filed(project):
    path = Path(project) / '.research/filed.json'
    if not path.exists():
        return {}
    data = read_json(path)
    if not isinstance(data,dict) or not all(isinstance(v,str) for v in data.values()):
        raise RHError('整理记录损坏，请检查 .research/filed.json')
    return data


def catalog(project):
    """Additional removable items. Review and provenance records remain intact."""
    from . import records, webresearch
    flags = filed(project)
    rows = []
    for kind in ('task','decision','obs'):
        for r in records.list_records(project, kind, include_deleted=True):
            if r.get('status') in ('malformed','in_progress','approved') or (
                    kind=='decision' and r.get('status')=='open'):
                continue
            rows.append(dict(id=r['id'],title=r.get('title'),kind=kind))
    for w in webresearch.list_packets(project, include_deleted=True):
        rows.append(dict(id=w['id'],title=w.get('title'),kind='web'))
    for d in sorted((Path(project)/'.research/handoffs').glob('*')):
        m = read_json(d/'meta.json',{}) or {}
        if m and m.get('status')!='running':
            rows.append(dict(id=d.name,title=m.get('purpose') or d.name,kind='handoff'))
    for r in rows:
        r['deleted_at'] = flags.get(r['id'])
    return rows


def file_items(project, ids, op):
    if (not isinstance(ids,list) or not ids or not all(isinstance(x,str) for x in ids)
            or len(set(ids)) != len(ids) or op not in ('archive','restore')):
        raise RHError('所选记录或操作无效')
    locks = Path(project)/'.research/locks'
    with file_lock(locks/'filed.lock'), file_lock(locks/'task.lock'):
        data = filed(project)
        allowed = {x['id'] for x in catalog(project) if bool(x['deleted_at'])==(op=='restore')}
        if not set(ids)<=allowed:
            raise RHError('记录已变化，或仍在执行、等待拍板')
        for k in ids:
            if op=='archive':
                data[k]=now_iso()
            else:
                del data[k]
        write_json(Path(project)/'.research/filed.json',data)
        from . import notes
        with notes._lock(project):
            if notes.journal_path(project).is_file():
                notes._render(project, notes.read_events(project))
    return dict(ids=ids,op=op)
