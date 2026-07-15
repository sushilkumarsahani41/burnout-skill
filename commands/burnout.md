---
name: burnout
description: "Report Claude Code token usage (all-time or current session), filterable by date range and by model"
argument-hint: "[--today|--yesterday|--week|--month] [--from DATE --to DATE] [--model NAME] [--session current|ID] [--project NAME] [--by model|day|session|project] [--json]"
allowed-tools:
  - Bash
---

<objective>
Report Claude Code token usage by reading Claude Code's own session transcripts
(`~/.claude/projects/*/*.jsonl`) — every assistant turn already carries a
`usage` block (input, output, cache write, cache read tokens) and the model
that served it, plus a timestamp. There is no separate logging system to
maintain; the transcripts are the log, so usage across *all* projects and
sessions is visible, not just the current one.
</objective>

<process>

<step name="run_report">
Always invoke the bundled script, never hand-parse the jsonl directly:

```bash
python3 ~/.claude/scripts/burnout.py [flags]
```

It dedupes streamed duplicate records by message id and aggregates them.

Flags (combine freely):
- `--from YYYY-MM-DD` / `--to YYYY-MM-DD` — explicit date range (inclusive)
- `--today` / `--yesterday` / `--week` (last 7d) / `--month` (last 30d) — shortcuts
- `--model NAME` — filter by model, substring match, repeatable for OR (e.g. `--model sonnet --model opus`)
- `--session current` — only this running session (uses `$CLAUDE_CODE_SESSION_ID`); or pass an explicit session id/prefix
- `--project NAME` — filter by project dir substring (matches the `~/.claude/projects/<name>` folder)
- `--by model|day|session|project` — how to break down the table (default `model`)
- `--json` — raw per-record JSON instead of the table, if something custom needs computing

Map natural-language asks in ARGUMENTS to flags:
- "how many tokens have I used total" → no flags
- "this session" / "right now" → `--session current`
- "today" / "this week" / "last month" → `--today` / `--week` / `--month`
- "from March 1 to March 15" → `--from 2026-03-01 --to 2026-03-15`
- "broken down by model" → `--by model` (default already does this)
- "usage per day this month" → `--month --by day`
- "opus vs sonnet" → `--by model`, or run twice with `--model opus` / `--model sonnet`
</step>

<step name="present_results">
Show the script's table output directly — it's already formatted, don't
reformat into prose unless the user asks for a summary. Columns: REQ
(deduped API requests), INPUT, OUTPUT, CACHE W (cache creation), CACHE R
(cache read), TOTAL (sum of all four — the "tokens burned" figure most
people mean).
</step>

</process>

<success_criteria>
- [ ] Script invoked with flags matching the user's request (not hand-parsed jsonl)
- [ ] Table shown as-is, or explicitly summarized only if asked
</success_criteria>
