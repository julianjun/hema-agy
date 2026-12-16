#!/usr/bin/env python3
"""Mock of the Antigravity CLI used by the bridge tests.

HELP_MODE is rewritten by the tests ("full" → stream-json transport, "print" → -p/json only).
Behaviour comes from MOCK_AGY_MODE: ok | error | auth | model | sleep | write | empty
Every invocation is appended to $MOCK_LOG as JSON {argv, stdin, cwd}.
"""
import json
import os
import sys
import time

HELP_MODE = "full"
FULL_HELP = """Usage: agy [options] [command]
  -p, --print <prompt>       run non-interactively
  --input-format <fmt>       text | stream-json
  --output-format <fmt>      text | json | stream-json
  --model <id>               model
  --effort <level>           low|medium|high|xhigh|max
  --agent <name>             custom agent profile
  --mode <mode>              accept-edits | auto | plan
  --dangerously-skip-permissions  auto-approve tool permissions
  --sandbox                  restrict terminal commands
  --add-dir <dir>            extra workspace dir
  --print-timeout <dur>      e.g. 3600s
  --conversation <id>        resume a conversation
  --disable-slash-commands
  --log-file <path>
Commands: models
"""
PRINT_HELP = """Usage: agy [options]
  -p, --print <prompt>
  --output-format <fmt>   text | json
  --model <id>
  --effort <level>
Commands: models
"""


def log(entry):
    path = os.environ.get("MOCK_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["--help"]:
        print(FULL_HELP if HELP_MODE == "full" else PRINT_HELP)
        return 0
    if argv[:1] == ["models"]:
        print(os.environ.get("MOCK_AGY_MODELS",
                             "gemini-4-carbon-medium\ngemini-4-carbon-high\ngemini-4-neon-high\n"
                             "gemini-4.1-neon-high\ngemini-4-hydrogen-xhigh\ngemini-4-hydrogen-high\n"
                             "gemini-3.8-flash-high"))
        return 0
    stream = "--input-format" in argv
    stdin = sys.stdin.read() if stream else ""
    log({"argv": argv, "stdin": stdin, "cwd": os.getcwd()})
    mode = os.environ.get("MOCK_AGY_MODE", "ok")
    model = argv[argv.index("--model") + 1] if "--model" in argv else "default"
    conv = argv[argv.index("--conversation") + 1] if "--conversation" in argv else "conv-agy-1"
    if mode == "sleep":
        time.sleep(60)
    if mode == "auth":
        sys.stderr.write("Error: not logged in. Run `agy` to sign in.\n")
        return 1
    if mode == "model":
        sys.stderr.write("Error: unknown model '%s'\n" % model)
        return 1
    if mode == "region" and "hydrogen" in model:
        err_msg = "FAILED_PRECONDITION (code 400): User location is not supported for the API use."
        if stream:
            print(json.dumps({"event": "result", "result": {"conversation_id": "", "status": "ERROR", "error": err_msg}}))
        else:
            print(json.dumps({"error": err_msg}))
        return 1
    if mode == "transient_once":
        marker = os.environ.get("MOCK_TRANSIENT_FILE")
        if marker and not os.path.exists(marker):
            open(marker, "w").close()
            err_msg = 'Eligibility check failed: Post "https://daily-cloudcode-pa.googleapis.com/v1internal:loadCodeAssist": EOF'
            print(json.dumps({"event": "result", "result": {"conversation_id": "", "status": "ERROR", "error": err_msg}}))
            return 1
    if mode == "write":
        os.makedirs("src", exist_ok=True)
        with open(os.path.join("src", "agy_wrote.py"), "w") as fh:
            fh.write("x = 1\n")
    answer = "Neon 的回答。\n```json\n{\"verdict\": \"PROBE\", \"n\": 1}\n```"
    answer = os.environ.get("MOCK_REPLY") or answer
    if mode == "empty":
        answer = ""
    if stream:
        print(json.dumps({"event": "init", "conversation_id": conv, "init": {"model": model}}))
        if mode == "error":
            print(json.dumps({"event": "result", "result": {"conversation_id": conv, "status": "ERROR", "error": "quota exceeded"}}))
            return 1
        print(json.dumps({"event": "result", "result": {"conversation_id": conv, "status": "SUCCESS", "response": answer}}))
        return 0
    if mode == "error":
        print(json.dumps({"error": "quota exceeded"}))
        return 1
    print(json.dumps({"response": answer, "conversation_id": conv, "stats": {"model": model}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
