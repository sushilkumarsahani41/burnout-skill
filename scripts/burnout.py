#!/usr/bin/env python3
"""Aggregate Claude Code token usage from local session transcripts.

Reads every ~/.claude/projects/*/*.jsonl transcript (these already contain
per-request token usage + model, written by Claude Code itself), dedupes
streamed duplicate records by message id, and reports totals filtered by
date range, model, project, or session.
"""
import argparse
import glob
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

PROJECTS_DIR = os.path.expanduser("~/.claude/projects")

FIELDS = ["input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"]


def parse_date(s):
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            d = datetime.strptime(s, fmt)
            return d.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise argparse.ArgumentTypeError(f"unrecognized date: {s!r} (use YYYY-MM-DD)")


def iter_records():
    seen_ids = set()
    for path in glob.glob(os.path.join(PROJECTS_DIR, "*", "*.jsonl")):
        project = os.path.basename(os.path.dirname(path))
        session = os.path.basename(path)[: -len(".jsonl")]
        try:
            with open(path, "r", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        d = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if d.get("type") != "assistant":
                        continue
                    msg = d.get("message") or {}
                    usage = msg.get("usage")
                    msg_id = msg.get("id")
                    if not usage or not msg_id:
                        continue
                    if msg_id in seen_ids:
                        continue
                    seen_ids.add(msg_id)
                    ts = d.get("timestamp")
                    if not ts:
                        continue
                    try:
                        dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
                    except ValueError:
                        continue
                    yield {
                        "dt": dt,
                        "model": msg.get("model") or "unknown",
                        "project": project,
                        "session": session,
                        **{k: usage.get(k, 0) or 0 for k in FIELDS},
                    }
        except OSError:
            continue


def total(rec):
    return sum(rec[k] for k in FIELDS)


def fmt(n):
    return f"{n:,}"


def main():
    ap = argparse.ArgumentParser(description="Claude Code token usage report")
    ap.add_argument("--from", dest="date_from", type=parse_date, help="start date, inclusive (YYYY-MM-DD)")
    ap.add_argument("--to", dest="date_to", type=parse_date, help="end date, inclusive (YYYY-MM-DD)")
    ap.add_argument("--today", action="store_true")
    ap.add_argument("--yesterday", action="store_true")
    ap.add_argument("--week", action="store_true", help="last 7 days")
    ap.add_argument("--month", action="store_true", help="last 30 days")
    ap.add_argument("--model", action="append", default=[], help="filter by model (substring match, repeatable)")
    ap.add_argument("--project", default=None, help="filter by project dir (substring match)")
    ap.add_argument("--session", default=None, help="filter by session id, or 'current' for $CLAUDE_CODE_SESSION_ID")
    ap.add_argument("--by", choices=["model", "day", "session", "project"], default="model",
                     help="breakdown grouping (default: model)")
    ap.add_argument("--json", action="store_true", help="emit raw JSON instead of a table")
    args = ap.parse_args()

    now = datetime.now(timezone.utc)
    if args.today:
        args.date_from = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif args.yesterday:
        start = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        args.date_from = start
        args.date_to = start + timedelta(days=1) - timedelta(seconds=1)
    elif args.week:
        args.date_from = now - timedelta(days=7)
    elif args.month:
        args.date_from = now - timedelta(days=30)

    session_filter = args.session
    if session_filter == "current":
        session_filter = os.environ.get("CLAUDE_CODE_SESSION_ID")
        if not session_filter:
            print("warning: --session current requested but CLAUDE_CODE_SESSION_ID is not set", file=sys.stderr)

    records = []
    for rec in iter_records():
        if args.date_from and rec["dt"] < args.date_from:
            continue
        if args.date_to and rec["dt"] > args.date_to:
            continue
        if args.model and not any(m.lower() in rec["model"].lower() for m in args.model):
            continue
        if args.project and args.project.lower() not in rec["project"].lower():
            continue
        if session_filter and session_filter not in rec["session"]:
            continue
        records.append(rec)

    if args.json:
        out = [
            {**{k: rec[k] for k in FIELDS}, "total": total(rec), "model": rec["model"],
             "project": rec["project"], "session": rec["session"], "timestamp": rec["dt"].isoformat()}
            for rec in records
        ]
        print(json.dumps(out, indent=2))
        return

    if not records:
        print("No matching usage records found.")
        return

    key_fn = {
        "model": lambda r: r["model"],
        "day": lambda r: r["dt"].strftime("%Y-%m-%d"),
        "session": lambda r: f"{r['session'][:8]} ({r['project']})",
        "project": lambda r: r["project"],
    }[args.by]

    groups = defaultdict(lambda: defaultdict(int))
    grand = defaultdict(int)
    for rec in records:
        g = groups[key_fn(rec)]
        for k in FIELDS:
            g[k] += rec[k]
            grand[k] += rec[k]
        g["_requests"] = g.get("_requests", 0) + 1
        grand["_requests"] += 1

    date_span = ""
    dts = [r["dt"] for r in records]
    date_span = f"{min(dts).strftime('%Y-%m-%d')} to {max(dts).strftime('%Y-%m-%d')}"

    header = f"{'GROUP':<28} {'REQ':>6} {'INPUT':>10} {'OUTPUT':>10} {'CACHE W':>10} {'CACHE R':>10} {'TOTAL':>12}"
    print(f"Claude Code token usage — {date_span}")
    print(header)
    print("-" * len(header))
    for name in sorted(groups, key=lambda n: -sum(groups[n][k] for k in FIELDS)):
        g = groups[name]
        t = sum(g[k] for k in FIELDS)
        print(f"{name[:28]:<28} {g['_requests']:>6} {fmt(g['input_tokens']):>10} {fmt(g['output_tokens']):>10} "
              f"{fmt(g['cache_creation_input_tokens']):>10} {fmt(g['cache_read_input_tokens']):>10} {fmt(t):>12}")
    print("-" * len(header))
    gt = sum(grand[k] for k in FIELDS)
    print(f"{'TOTAL':<28} {grand['_requests']:>6} {fmt(grand['input_tokens']):>10} {fmt(grand['output_tokens']):>10} "
          f"{fmt(grand['cache_creation_input_tokens']):>10} {fmt(grand['cache_read_input_tokens']):>10} {fmt(gt):>12}")


if __name__ == "__main__":
    main()
