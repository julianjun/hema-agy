"""Project-local Codex fallback. Only update an intact, previously registered copy."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / "skills"


# Old installers copied the whole tree without a manifest. Accept only exact snapshots.
LEGACY = {
    "9586ea0283643a5b4f87f391b83bb310b43871defe326eb9037b56fc089f1867",  # d50819b
    "ecd5b421cb579703df9a4ef0bc4d4da409975e90abc415c13f3fddfe04b5aa03",  # 49aaf6d
}


def digest_tree(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def inventory(root):
    if root.is_symlink() or (root.exists() and not root.is_dir()):
        raise ValueError("技能目录类型不符 " + str(root))
    result = {}
    for path in sorted(root.rglob("*")):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise ValueError("跳过含其他链接的副本 " + str(path))
        if path.is_file():
            result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def sync(project, uninstall=False, source=SOURCE):
    parent = Path(project).resolve() / ".codex" / "skills"
    target = parent / "research-harness"
    manifest = parent / ".research-harness.json"
    if parent.resolve() != parent or manifest.is_symlink():
        raise ValueError("项目副本或清单路径包含重定向，已保留原状")
    current = inventory(target)
    wanted = inventory(source)
    previous = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else None
    if uninstall and previous is None:
        return
    if previous is not None and (not isinstance(previous, dict) or previous.get("name") != "research-harness"):
        raise ValueError("清单格式未知，已保留原状")
    managed = (previous or {}).get("files", {})
    # Only ever act on paths found in the tree. The manifest alone cannot supply paths.
    if previous is None and digest_tree(current) in LEGACY:
        managed = current
        print("  已核对旧版 Codex 副本，迁移到受管安装")
    if current != managed and (uninstall or current != wanted):
        conflicts = sorted(k for k in set(current) | set(managed) if current.get(k) != managed.get(k))
        raise ValueError("Codex 本地副本存在自定义内容，保留原状：" + ", ".join(conflicts[:4]))
    if not uninstall:
        parent.mkdir(parents=True, exist_ok=True)
        for relpath, digest in wanted.items():
            if current.get(relpath) == digest:
                continue
            dest = target / relpath
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as handle:
                tmp = Path(handle.name)
            try:
                shutil.copy2(source / relpath, tmp)
                os.replace(tmp, dest)
            finally:
                tmp.unlink(missing_ok=True)
    for relpath in current:
        if uninstall or relpath not in wanted:
            (target / relpath).unlink()
    if uninstall:
        manifest.unlink()
        for path in sorted(target.rglob("*"), reverse=True) + [target]:
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        return
    if inventory(target) != wanted:
        raise ValueError("副本校验失败，请检查 " + str(target))
    data = {"name": "research-harness", "files": wanted}
    if previous != data:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=parent, delete=False) as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
        os.replace(handle.name, manifest)
    print("  Codex 项目副本已核对 %d 个文件" % len(wanted))


if __name__ == "__main__":
    try:
        sync(Path(sys.argv[1]), sys.argv[2] == "1")
    except (OSError, ValueError) as exc:
        print("conflict: %s" % exc, file=sys.stderr)
        sys.exit(1)
