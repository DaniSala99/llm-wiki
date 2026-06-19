#!/usr/bin/env python3
"""
Save the current Claude Code session transcript to LAST_SESSION.md.
Called by the Stop hook after each Claude response.
Keeps only the most recent session — no historical archive.

The Stop hook passes JSON on stdin with fields:
  session_id, transcript_path, stop_hook_active
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

TRANSCRIPT_DIR = Path.home() / ".claude" / "projects" / "-workspaces-llm-wiki-template"
OUTPUT_FILE = Path("/workspaces/llm-wiki-template/LAST_SESSION.md")
MAX_TOOL_RESULT_CHARS = 300


def find_transcript(hook_input: dict) -> Path | None:
    # Prefer the path provided directly by the hook
    if "transcript_path" in hook_input:
        p = Path(hook_input["transcript_path"])
        if p.exists():
            return p

    # Fall back to session_id
    if "session_id" in hook_input:
        p = TRANSCRIPT_DIR / f"{hook_input['session_id']}.jsonl"
        if p.exists():
            return p

    # Last resort: most recently modified JSONL in the project dir
    files = list(TRANSCRIPT_DIR.glob("*.jsonl"))
    if not files:
        return None
    return max(files, key=lambda f: f.stat().st_mtime)


def extract_text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type", "")
            if btype == "text":
                text = block.get("text", "").strip()
                if text:
                    parts.append(text)
            elif btype == "tool_use":
                name = block.get("name", "?")
                inp = block.get("input", {})
                brief = json.dumps(inp, ensure_ascii=False)[:120]
                parts.append(f"*[tool: {name} — {brief}]*")
            elif btype == "tool_result":
                result_content = block.get("content", "")
                if isinstance(result_content, list):
                    result_content = " ".join(
                        b.get("text", "") for b in result_content if isinstance(b, dict)
                    )
                snippet = str(result_content)[:MAX_TOOL_RESULT_CHARS]
                if len(str(result_content)) > MAX_TOOL_RESULT_CHARS:
                    snippet += "…"
                parts.append(f"*[result: {snippet}]*")
        return "\n\n".join(parts)
    return ""


def load_messages(jsonl_path: Path) -> list[dict]:
    messages = []
    try:
        with open(jsonl_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                msg_type = obj.get("type")
                if msg_type not in ("user", "assistant"):
                    continue
                message = obj.get("message", {})
                role = message.get("role", msg_type)
                content = message.get("content", "")
                text = extract_text(content)
                if not text:
                    continue
                ts = obj.get("timestamp", "")
                messages.append({"role": role, "text": text, "ts": ts})
    except OSError as e:
        print(f"save_transcript: cannot read {jsonl_path}: {e}", file=sys.stderr)
    return messages


def render_markdown(messages: list[dict], session_file: Path) -> str:
    session_id = session_file.stem
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Last Session",
        "",
        f"**Session**: `{session_id}`  ",
        f"**Saved**: {now}  ",
        f"**Messages**: {len(messages)}",
        "",
        "---",
        "",
    ]
    for msg in messages:
        role = msg["role"]
        ts = msg["ts"][:19].replace("T", " ") if msg["ts"] else ""
        header = f"### {'User' if role == 'user' else 'Claude'}"
        if ts:
            header += f" `{ts}`"
        lines.append(header)
        lines.append("")
        lines.append(msg["text"])
        lines.append("")
    return "\n".join(lines)


def main():
    # Read hook input from stdin (may be empty if run manually)
    hook_input = {}
    if not sys.stdin.isatty():
        try:
            raw = sys.stdin.read()
            if raw.strip():
                hook_input = json.loads(raw)
        except (json.JSONDecodeError, OSError):
            pass

    if not TRANSCRIPT_DIR.exists():
        print(f"save_transcript: transcript dir not found: {TRANSCRIPT_DIR}", file=sys.stderr)
        sys.exit(0)

    transcript = find_transcript(hook_input)
    if not transcript:
        print("save_transcript: no transcript found", file=sys.stderr)
        sys.exit(0)

    messages = load_messages(transcript)
    if not messages:
        sys.exit(0)

    md = render_markdown(messages, transcript)
    OUTPUT_FILE.write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
