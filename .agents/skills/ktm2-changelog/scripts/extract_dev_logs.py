#!/usr/bin/env python3
"""Extract Codex (including pasted attachments), Claude Code, and Antigravity
development logs since a cutoff date / anchor Codex thread into readable
markdown digests for KTM2 changelog authoring.
"""

import argparse
import glob
import json
import os
import re
import sqlite3
import urllib.request
from datetime import datetime, timedelta, timezone

TZ_CN = timezone(timedelta(hours=8))

NON_GAME_PROJECT_PATTERNS = (
    "adobeworkmaterials",
    "comfyui",
    "worlddict",
)

GAME_PROJECT_KEYWORDS = (
    "isekai",
    "ktm2",
    "kentomahou",
    "kzeroko.github.io",
    "betterplayeranimations",
)


def parse_since_cn(date_str: str) -> datetime:
    if "T" in date_str or " " in date_str:
        dt = datetime.fromisoformat(date_str.replace(" ", "T"))
        return dt if dt.tzinfo else dt.replace(tzinfo=TZ_CN)
    y, m, d = (int(x) for x in date_str.split("-"))
    return datetime(y, m, d, 0, 0, 0, tzinfo=TZ_CN)


def fmt_cn(ts) -> str:
    if ts is None:
        return "None"
    if isinstance(ts, (int, float)):
        if ts > 1e12:
            ts /= 1000.0
        return datetime.fromtimestamp(ts, TZ_CN).strftime("%Y-%m-%d %H:%M")
    return str(ts)


def clean_win_path(p: str) -> str:
    return p[4:] if p and p.startswith("\\\\?\\") else (p or "")


def is_game_project(path_or_name: str) -> bool:
    low = (path_or_name or "").lower()
    if any(bad in low for bad in NON_GAME_PROJECT_PATTERNS):
        return False
    return any(k in low for k in GAME_PROJECT_KEYWORDS)


def extract_codex_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") in ("input_text", "output_text", "text"):
                txt = item.get("text")
                if txt:
                    parts.append(txt)
        return "\n".join(parts)
    return ""


def is_codex_boilerplate(txt: str) -> bool:
    s = txt.strip()
    if not s:
        return True
    prefixes = (
        "# AGENTS.md instructions",
        "<environment_context>",
        "<permissions instructions>",
        "<collaboration_mode>",
        "<turn_aborted>",
        "<skill>",
        "<app-context>",
    )
    if s.startswith(prefixes):
        return True
    return "<INSTRUCTIONS>" in s[:200] and "AGENTS.md" in s[:200]


def extract_codex(since_dt: datetime, anchor_thread: str, out_dir: str, chunk_size: int) -> None:
    db = os.path.expanduser("~/.codex/state_5.sqlite")
    if not os.path.exists(db):
        print("[Codex] state_5.sqlite not found, skipping.")
        return

    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cur = conn.cursor()

    cutoff_ts = int(since_dt.timestamp())
    if anchor_thread:
        row = cur.execute("SELECT created_at FROM threads WHERE id = ?", (anchor_thread,)).fetchone()
        if row and row[0]:
            cutoff_ts = int(row[0])
            print(f"[Codex] Anchor {anchor_thread} created_at = {fmt_cn(cutoff_ts)}")
        else:
            print(f"[Codex] Warning: anchor {anchor_thread} not found, falling back to --since")

    rows = cur.execute(
        """
        SELECT id, created_at, updated_at, recency_at, cwd, name, rollout_path
        FROM threads
        WHERE (created_at >= ? OR recency_at >= ?)
          AND attached_thread_parent_id IS NULL
          AND (thread_source = 'user' OR thread_source IS NULL)
        ORDER BY created_at ASC
        """,
        (cutoff_ts, cutoff_ts),
    ).fetchall()

    filtered = [r for r in rows if is_game_project(r[4]) or r[0] == anchor_thread]
    print(f"[Codex] Matched {len(filtered)} game user threads (of {len(rows)} total user threads)")

    sections = []
    attachments = []
    seen_att = set()

    for idx, (tid, cat, uat, rat, cwd, name, rpath) in enumerate(filtered, 1):
        rp = clean_win_path(rpath)
        turns = []
        if not os.path.exists(rp):
            turns.append(("ERROR", "", f"Missing rollout file: {rp}"))
        else:
            with open(rp, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    t = obj.get("type")
                    p = obj.get("payload")
                    if not isinstance(p, dict):
                        continue
                    pt = p.get("type")
                    ts = obj.get("timestamp", "")
                    if t == "response_item" and pt == "message":
                        role = p.get("role")
                        txt = extract_codex_text(p.get("content", []))
                        if role == "user" and not is_codex_boilerplate(txt):
                            turns.append(("USER", ts, txt))
                            for m in re.findall(r"([A-Za-z]:\\[^\n\"]*?\.codex[/\\]attachments[/\\][^\n\"]+?\.txt)", txt):
                                norm = m.replace("/", "\\")
                                if (tid, norm) not in seen_att:
                                    seen_att.add((tid, norm))
                                    attachments.append((idx, tid, name, norm))
                        elif role == "assistant":
                            ph = p.get("phase")
                            if (ph == "final_answer" or ph is None) and txt.strip():
                                turns.append((f"ASSISTANT({ph})", ts, txt))
                    elif t == "event_msg" and pt == "task_complete":
                        lam = p.get("last_agent_message")
                        if isinstance(lam, str) and lam.strip():
                            if not turns or turns[-1][2].strip() != lam.strip():
                                turns.append(("TASK_COMPLETE", ts, lam))

        sec = [
            "=" * 80,
            f"THREAD #{idx}: {tid}",
            f"Name: {name}",
            f"Created: {fmt_cn(cat)} | Recency: {fmt_cn(rat)} | CWD: {cwd}",
            f"Turns captured: {len(turns)}",
            "=" * 80,
        ]
        for role, ts, txt in turns:
            limit = 6000 if role == "USER" else 12000
            if len(txt) > limit:
                txt = txt[:limit] + f"\n... [TRUNCATED {len(txt) - limit} chars] ..."
            sec.append(f"\n--- [{role}] {ts} ---\n{txt}")
        sections.append("\n".join(sec))

    for i in range(0, len(sections), chunk_size):
        part = i // chunk_size + 1
        out_p = os.path.join(out_dir, f"codex_part{part}.md")
        with open(out_p, "w", encoding="utf-8") as f:
            f.write("\n\n".join(sections[i : i + chunk_size]))
        print(f"  wrote {out_p} (threads {i + 1}-{min(i + chunk_size, len(sections))})")

    att_lines = []
    for idx, tid, name, norm in attachments:
        exists = os.path.exists(norm)
        body = ""
        if exists:
            with open(norm, "r", encoding="utf-8", errors="replace") as af:
                body = af.read()
        att_lines.append(
            f"### THREAD #{idx}: {tid} ({name})\nAttachment: {norm} (exists={exists}, len={len(body)})\n\n{body}\n\n---\n"
        )
    att_p = os.path.join(out_dir, "codex_attachments.md")
    with open(att_p, "w", encoding="utf-8") as f:
        f.write("\n".join(att_lines))
    print(f"  wrote {att_p} ({len(attachments)} pasted attachments)")


def extract_claude_text(msg_obj) -> str:
    if not isinstance(msg_obj, dict):
        return ""
    c = msg_obj.get("content", "")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(
            it["text"] for it in c if isinstance(it, dict) and it.get("type") == "text" and it.get("text")
        )
    return ""


def is_real_claude_user(obj) -> bool:
    if obj.get("type") != "user" or obj.get("isMeta"):
        return False
    c = obj.get("message", {}).get("content", "")
    if isinstance(c, list):
        return any(isinstance(it, dict) and it.get("type") == "text" and it.get("text", "").strip() for it in c)
    if isinstance(c, str):
        s = c.strip()
        return bool(s) and not s.startswith(("<local-command", "<command-name>"))
    return False


def extract_claude(since_dt: datetime, out_dir: str) -> None:
    proj_root = os.path.expanduser("~/.claude/projects")
    if not os.path.isdir(proj_root):
        print("[Claude] ~/.claude/projects not found, skipping.")
        return

    cutoff_utc = since_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    matches = []
    for proj in sorted(os.listdir(proj_root)):
        if not is_game_project(proj):
            continue
        pdir = os.path.join(proj_root, proj)
        if not os.path.isdir(pdir):
            continue
        for fp in glob.glob(os.path.join(pdir, "*.jsonl")):
            first_ts = last_ts = None
            has_recent = False
            with open(fp, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if '"timestamp"' not in line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    if obj.get("type") not in ("user", "assistant"):
                        continue
                    ts = obj.get("timestamp", "")
                    if ts:
                        first_ts = first_ts or ts
                        last_ts = ts
                        if ts >= cutoff_utc:
                            has_recent = True
            if has_recent:
                matches.append((first_ts or "", last_ts or "", proj, fp))

    matches.sort(key=lambda x: x[0])
    print(f"[Claude] Matched {len(matches)} game sessions with messages >= {cutoff_utc}")

    sections = []
    for idx, (fts, lts, proj, fp) in enumerate(matches, 1):
        turns = []
        pending = []
        with open(fp, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                t = obj.get("type")
                ts = obj.get("timestamp", "")
                if t == "user" and is_real_claude_user(obj):
                    if pending:
                        for ats, atxt in pending[-2:]:
                            turns.append(("ASSISTANT", ats, atxt))
                        pending = []
                    txt = extract_claude_text(obj.get("message", {}))
                    if ts >= cutoff_utc or fts >= cutoff_utc:
                        turns.append(("USER", ts, txt))
                elif t == "assistant":
                    m = obj.get("message", {})
                    c = m.get("content", [])
                    has_tu = isinstance(c, list) and any(
                        isinstance(it, dict) and it.get("type") == "tool_use" for it in c
                    )
                    txt = extract_claude_text(m).strip()
                    if txt and (ts >= cutoff_utc or fts >= cutoff_utc):
                        if not has_tu or len(txt) >= 300:
                            pending.append((ts, txt))
            if pending:
                for ats, atxt in pending[-3:]:
                    turns.append(("ASSISTANT_FINAL", ats, atxt))

        sec = [
            "=" * 80,
            f"CLAUDE #{idx}: {os.path.basename(fp)}",
            f"Project: {proj} | Time: {fts} .. {lts} | Captured turns: {len(turns)}",
            "=" * 80,
        ]
        for role, ts, txt in turns:
            limit = 8000 if role == "USER" else 12000
            if len(txt) > limit:
                txt = txt[:limit] + f"\n... [TRUNCATED {len(txt) - limit} chars] ..."
            sec.append(f"\n--- [{role}] {ts} ---\n{txt}")
        sections.append("\n".join(sec))

    out_p = os.path.join(out_dir, "claude_digest.md")
    with open(out_p, "w", encoding="utf-8") as f:
        f.write("\n\n".join(sections))
    print(f"  wrote {out_p} ({len(sections)} sessions)")


def extract_antigravity(since_dt: datetime, out_dir: str) -> None:
    cutoff_utc = since_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    self_cid = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")
    brain_root = os.path.expanduser("~/.gemini/antigravity/brain")

    convs = []
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN")
    if ls_addr and csrf:
        try:
            url = f"http://{ls_addr}/product.v1.ConversationService/ListConversations"
            body = json.dumps({"pageSize": 100, "includeArchived": True}).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                    "x-antigravity-csrf-token": csrf,
                },
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for c in data.get("conversations", []):
                    cid = c.get("id", "")
                    if cid == self_cid:
                        continue
                    ct = c.get("metadata", {}).get("createTime", "")
                    ut = c.get("state", {}).get("updateTime", "")
                    title = c.get("annotations", {}).get("title") or c.get("state", {}).get("summary", "")
                    if ut >= cutoff_utc or ct >= cutoff_utc:
                        convs.append((ct or ut, cid, title))
        except Exception as e:
            print(f"[AGY] API unavailable ({e}), falling back to brain/ scan")

    if not convs and os.path.isdir(brain_root):
        cutoff_ts = since_dt.timestamp()
        for name in os.listdir(brain_root):
            if name == self_cid or name == "tempmediaStorage":
                continue
            bdir = os.path.join(brain_root, name)
            if os.path.isdir(bdir) and os.path.getmtime(bdir) >= cutoff_ts:
                convs.append((fmt_cn(os.path.getmtime(bdir)), name, name))

    convs.sort(key=lambda x: x[0])
    print(f"[AGY] Matched {len(convs)} conversations >= {cutoff_utc}")

    sections = []
    for idx, (ctime, cid, title) in enumerate(convs, 1):
        bdir = os.path.join(brain_root, cid)
        tp = os.path.join(bdir, ".system_generated", "logs", "transcript_full.jsonl")
        if not os.path.exists(tp):
            tp = os.path.join(bdir, ".system_generated", "logs", "transcript.jsonl")
        turns = []
        if os.path.exists(tp):
            with open(tp, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    t = obj.get("type")
                    ts = obj.get("created_at", "")
                    if t == "USER_INPUT":
                        c = (obj.get("content") or "").strip()
                        if c:
                            turns.append(("USER", ts, c))
                    elif t == "PLANNER_RESPONSE":
                        resp = obj.get("response") or obj.get("text") or obj.get("content")
                        if isinstance(resp, str) and resp.strip():
                            tag = "ASSISTANT_FINAL" if not obj.get("tool_calls") else "ASSISTANT_MSG"
                            turns.append((tag, ts, resp))

        sec = [
            "=" * 80,
            f"AGY #{idx}: {cid}",
            f"Title: {title} | Created: {ctime} | Captured turns: {len(turns)}",
            "=" * 80,
        ]
        for role, ts, txt in turns:
            limit = 5000 if role == "USER" else 10000
            if len(txt) > limit:
                txt = txt[:limit] + f"\n... [TRUNCATED {len(txt) - limit} chars] ..."
            sec.append(f"\n--- [{role}] {ts} ---\n{txt}")
        sections.append("\n".join(sec))

    out_p = os.path.join(out_dir, "agy_digest.md")
    with open(out_p, "w", encoding="utf-8") as f:
        f.write("\n\n".join(sections))
    print(f"  wrote {out_p} ({len(sections)} conversations)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract Codex, Claude Code, and Antigravity logs for KTM2 changelog.")
    ap.add_argument("--since", required=True, help="Start date in UTC+8 (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)")
    ap.add_argument("--anchor-thread", default="", help="Optional Codex anchor thread UUID")
    ap.add_argument("--out", required=True, help="Output directory (use conversation scratch dir, not repo)")
    ap.add_argument("--chunk-size", type=int, default=8, help="Codex threads per digest file (default: 8)")
    ap.add_argument("--skip-codex", action="store_true")
    ap.add_argument("--skip-claude", action="store_true")
    ap.add_argument("--skip-agy", action="store_true")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    since_dt = parse_since_cn(args.since)
    print(f"Cutoff (UTC+8): {since_dt.isoformat()}")

    if not args.skip_codex:
        extract_codex(since_dt, args.anchor_thread, args.out, args.chunk_size)
    if not args.skip_claude:
        extract_claude(since_dt, args.out)
    if not args.skip_agy:
        extract_antigravity(since_dt, args.out)


if __name__ == "__main__":
    main()
