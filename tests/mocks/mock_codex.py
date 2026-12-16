#!/usr/bin/env python3
"""Mock of `codex` (codex-cli) used by the bridge tests.

MOCK_CODEX_MODE: ok | fail | auth | model | sleep | write | write_outside | nolast
MOCK_CODEX_VERSION: version printed by --version (default 0.160.0)
MOCK_REPLY: replaces the agent message text
Every exec invocation is appended to $MOCK_LOG as JSON {argv, stdin, cwd}.
"""
import json
import os
import sys
import time


def log(entry):
    path = os.environ.get("MOCK_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def emit(ev):
    print(json.dumps(ev), flush=True)


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["--version"]:
        print("codex-cli %s" % os.environ.get("MOCK_CODEX_VERSION", "0.160.0"))
        return 0
    if argv[:1] != ["exec"]:
        sys.stderr.write("mock codex: only `exec` is supported\n")
        return 2
    stdin = sys.stdin.read() if argv[-1:] == ["-"] else ""
    log({"argv": argv, "stdin": stdin, "cwd": os.getcwd()})
    mode = os.environ.get("MOCK_CODEX_MODE", "ok")
    thread = argv[argv.index("resume") + 1] if "resume" in argv else "th-0001"
    last = argv[argv.index("--output-last-message") + 1] if "--output-last-message" in argv else None
    emit({"type": "thread.started", "thread_id": thread})
    emit({"type": "turn.started"})
    if mode == "sleep":
        time.sleep(60)
    if mode == "auth":
        emit({"type": "error", "message": "401 Unauthorized: please run `codex login`"})
        emit({"type": "turn.failed", "error": {"message": "401 Unauthorized"}})
        return 1
    if mode == "model":
        emit({"type": "turn.failed", "error": {"message": "The model 'gpt-x' does not exist"}})
        return 1
    if mode == "fail":
        emit({"type": "turn.failed", "error": {"message": "stream disconnected"}})
        return 1
    if mode == "write":
        os.makedirs("src", exist_ok=True)
        with open(os.path.join("src", "model.py"), "w") as fh:
            fh.write("y = 2\n")
    if mode == "write_outside":
        os.makedirs("configs", exist_ok=True)
        with open(os.path.join("configs", "base.yaml"), "w") as fh:
            fh.write("lr: 999\n")
    text = "Astra 审查意见：\n- [major] 基线配置未对齐。\n```json\n{\"fatal\": 0, \"major\": 1}\n```"
    text = os.environ.get("MOCK_REPLY") or text
    emit({"type": "item.completed", "item": {"id": "i1", "type": "agent_message", "text": text}})
    emit({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 5}})
    if last and mode != "nolast":
        with open(last, "w", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
