# burnout

A Claude Code slash command that reports your token usage by reading Claude
Code's own session transcripts (`~/.claude/projects/*/*.jsonl`). Every
assistant turn already carries a `usage` block (input, output, cache write,
cache read tokens) and the model that served it — this just aggregates that,
with no separate logging system to maintain.

## Install

Copy the two files into your `~/.claude` directory:

```bash
cp commands/burnout.md ~/.claude/commands/burnout.md
cp scripts/burnout.py ~/.claude/scripts/burnout.py
chmod +x ~/.claude/scripts/burnout.py
```

Then in Claude Code, run `/burnout`.

## Usage

```bash
python3 ~/.claude/scripts/burnout.py [flags]
```

Flags (combine freely):
- `--from YYYY-MM-DD` / `--to YYYY-MM-DD` — explicit date range (inclusive)
- `--today` / `--yesterday` / `--week` (last 7d) / `--month` (last 30d) — shortcuts
- `--model NAME` — filter by model, substring match, repeatable for OR
- `--session current` — only this running session (uses `$CLAUDE_CODE_SESSION_ID`), or pass an explicit session id/prefix
- `--project NAME` — filter by project dir substring
- `--by model|day|session|project` — breakdown grouping (default `model`)
- `--json` — raw per-record JSON instead of the table

Example:

```bash
python3 scripts/burnout.py --month --by day
```

Columns: REQ (deduped API requests), INPUT, OUTPUT, CACHE W (cache creation),
CACHE R (cache read), TOTAL (sum of all four).
