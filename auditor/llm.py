"""Two ways to call Claude: the Anthropic API (ANTHROPIC_API_KEY) or a local Claude Code CLI (`claude -p`)."""
import json
import os
import re
import shutil
import subprocess
import tempfile

MODEL = os.environ.get("AUDITOR_MODEL", "claude-sonnet-5-5")


def backend():
    b = os.environ.get("AUDITOR_BACKEND")
    if b:
        return b
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "api"
    if shutil.which("claude"):
        return "cli"
    raise RuntimeError("Set ANTHROPIC_API_KEY, or install Claude Code (`claude`), or set AUDITOR_BACKEND.")


def ask(system: str, user: str, max_tokens: int = 2000) -> str:
    if backend() == "api":
        import anthropic
        r = anthropic.Anthropic().messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                                  messages=[{"role": "user", "content": user}])
        return "".join(p.text for p in r.content if p.type == "text")
    alias = os.environ.get("AUDITOR_CLI_MODEL", "sonnet")
    with tempfile.TemporaryDirectory() as d:  # empty folder: no project files or instructions leak in
        r = subprocess.run(["claude", "-p", "--model", alias, "--tools", "", "--system-prompt", system,
                            "--exclude-dynamic-system-prompt-sections"], input=user, capture_output=True,
                           text=True, cwd=d, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    return r.stdout


def ask_json(system: str, user: str, max_tokens: int = 2000, tries: int = 3):
    last = ""
    for _ in range(tries):
        last = ask(system, user + "\n\nReturn ONLY one JSON object, no prose, no code fences.", max_tokens)
        m = re.search(r"\{.*\}", last, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    raise ValueError(f"no JSON in reply: {last[:300]}")
