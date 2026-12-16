"""在独立的临时目录验证当前检出，或预览只读的合成课题。"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def preview(project, env, interactive, port):
    cli = [ROOT / "bin/rh", "--project", project]

    def rh(*args, capture=False):
        return subprocess.run([*cli, *args], cwd=project, env=env, check=True,
                              stdout=subprocess.PIPE if capture else None,
                              encoding="utf-8").stdout

    project.mkdir()
    rh("init", "--title", "开发示例 · 场景变化", "--confirm-batches", capture=True)
    rh("playbook", "lint")
    question = "同一模型更换拍摄场景后，哪些变化会影响识别？"
    result = rh("task", "dispatch", "--mainline", "--prompt", question, "--json", capture=True)
    task = json.loads(result)["task_id"]
    frame = {
        "task": task, "goal": question, "decision": "是否需要调整输入处理",
        "boundary": "合成示例，仅演示任务流转",
        "angles": [
            {"key": "scale", "question": "物体大小会影响识别吗？"},
            {"key": "background", "question": "背景变化有多大影响？"},
        ],
    }
    (project / "scratch/frame.json").write_text(json.dumps(frame, ensure_ascii=False), encoding="utf-8")
    rh("task", "frame", task, "--file", "scratch/frame.json")
    result = rh("task", "dispatch", "--root", task, "--prompt", "先设计一轮对照，等待审阅。", "--json", capture=True)
    rh("consult", "build", json.loads(result)["task_id"], "--ask", "示例：请网页顾问提出本轮方向和实验", capture=True)
    rh("task", "tree", task, "--overview")
    rh("task", "story", task, "--compact", capture=True)
    rh("status", capture=True)
    if interactive:
        print("临时课题", project, flush=True)
        rh("dash", "--read-only", "--port", str(port))
    else:
        rh("dash", "--read-only", "--port", "0", "--check")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("smoke", "check", "demo"), nargs="?", default="smoke")
    parser.add_argument("--port", type=int, default=0, help="demo 端口，默认自动分配")
    args = parser.parse_args()
    if sys.version_info < (3, 9):
        parser.error("需要 Python 3.9 或更高版本")
    if not 0 <= args.port <= 65535 or (args.port and args.mode != "demo"):
        parser.error("--port 仅供 demo 使用，范围 0–65535")
    with tempfile.TemporaryDirectory(prefix="rh-dev-") as folder:
        base = Path(folder).resolve()
        home = base / "home"
        home.mkdir()
        # Do not inherit RH_PROJECT, user stores, API credentials or CLI overrides.
        env = {
            "HOME": str(home), "TMPDIR": str(base), "LANG": "C.UTF-8",
            "PATH": os.pathsep.join([str(Path(sys.executable).parent), "/usr/bin", "/bin"]),
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
        }
        print("Python", sys.version.split()[0], "·", ROOT, flush=True)
        preview(base / "project", dict(env, RH_AGENT="dev"), args.mode == "demo", args.port)
        if args.mode == "check":
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                           cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except KeyboardInterrupt:
        sys.exit(130)
