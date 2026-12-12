#!/usr/bin/env python3
"""Print the user's own messages from Claude Code and Codex transcripts since a date.

Usage: uv run extract.py --since YYYY-MM-DD [--max-chars 1500]
Skips tool output, injected instructions, and wrapper tags so only what the user typed remains.
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path

HOME = Path.home()
SOURCES = {
    "claude": HOME / ".claude/projects",
    "codex": HOME / ".codex/sessions",
}
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
INJECTED = (
    "<", "# AGENTS.md instructions", "Caveat:", "[Raft", "New message received:",
    "This session is being continued", "[Request interrupted",
)
REQUEST = "## My request:"


def clean(text):
    text = REMINDER.sub("", text).strip()
    # Codex wraps attachments and annotations around the actual request.
    if REQUEST in text:
        text = text.split(REQUEST, 1)[1].strip()
    return "" if not text or text.startswith(INJECTED) else text


def claude_messages(path):
    cwd = None
    for line in path.open(encoding="utf-8", errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        cwd = d.get("cwd") or cwd
        if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
            continue
        content = d.get("message", {}).get("content")
        if isinstance(content, list):
            content = "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
        if isinstance(content, str) and (text := clean(content)):
            yield d.get("timestamp", ""), cwd, text


def codex_messages(path):
    cwd = None
    for line in path.open(encoding="utf-8", errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        p = d.get("payload") if isinstance(d.get("payload"), dict) else {}
        if d.get("type") == "session_meta":
            cwd = p.get("cwd")
        if d.get("type") != "response_item" or p.get("role") != "user":
            continue
        content = "\n".join(c.get("text", "") for c in p.get("content") or [] if c.get("type") == "input_text")
        if text := clean(content):
            yield d.get("timestamp", ""), cwd, text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", required=True, type=dt.date.fromisoformat)
    parser.add_argument("--max-chars", type=int, default=1500)
    args = parser.parse_args()
    cutoff = dt.datetime.combine(args.since, dt.time()).timestamp()
    readers = {"claude": claude_messages, "codex": codex_messages}

    sessions = []
    for tool, root in SOURCES.items():
        if root.exists():
            sessions += [(f.stat().st_mtime, tool, f) for f in root.rglob("*.jsonl") if f.stat().st_mtime >= cutoff]
    for _, tool, path in sorted(sessions):
        messages = [m for m in readers[tool](path) if m[0][:10] >= args.since.isoformat()]
        if not messages:
            continue
        print(f"## {tool} {messages[0][0][:10]} {messages[0][1]}\n<!-- {path} -->")
        for _, _, text in messages:
            if len(text) > args.max_chars:
                text = text[: args.max_chars] + " …[truncated]"
            print("- " + text.replace("\n", "\n  "))
        print()


if __name__ == "__main__":
    main()
