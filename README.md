# LAST30DAYS: YouTube niche research skill

An agent skill (Claude Code plugin) that answers **"what's working in my niche on YouTube
right now?"** It pulls videos published in the last N days for a topic, ranks them by
**outlier score** (views ÷ the channel's average views per video), and turns the winners
into repeatable formulas and concrete video ideas.

## What you get

- A ranked table of the biggest outliers, with views, views/day, length, and channel size
- Snapshot stats: median views, Shorts share, the winning length, and small-channel breakouts
- Title signals: the words and patterns that appear in high-outlier titles
- Who is publishing and on which weekdays
- With the skill: 3-5 named formulas, a format verdict, and 5 video ideas

## Install

As a Claude Code plugin, run these inside Claude Code:

```
/plugin marketplace add abdulfarooq895-netizen/LAST30DAYS
/plugin install last30days@last30days
```

Or copy `skills/last30days/` into `~/.claude/skills/` (personal) or `.claude/skills/` (project).

## Setup

Create a free **YouTube Data API v3** key (Google Cloud Console → enable the API →
Credentials → Create API key), then:

```bash
export YOUTUBE_API_KEY=your_key_here
```

## Use

In Claude: *"What's working in the home espresso niche this month?"* or *"/last30days budget travel shorts"*.

Directly:

```bash
python3 skills/last30days/scripts/last30days.py "home espresso"
```

```bash
python3 skills/last30days/scripts/last30days.py "budget travel" --days 14 --format shorts --region GB --out report.md
```

```bash
python3 skills/last30days/scripts/last30days.py "ai tools" --save-raw raw.json --json report.json
```

```bash
python3 skills/last30days/scripts/last30days.py --from-raw raw.json --format long
```

| Flag | Default | Meaning |
|---|---|---|
| `--days` | 30 | Look-back window |
| `--max` | 100 | Videos to pull (about 2 quota units per video) |
| `--format` | any | `any`, `shorts` (≤3 min), `long` |
| `--order` | viewCount | Search order: `viewCount`, `relevance`, `date`, `rating` |
| `--region` / `--lang` | none | Market targeting, e.g. `US`, `en` |
| `--top` | 20 | Rows in the table |
| `--save-raw` / `--from-raw` | none | Cache API data / re-analyse it for free |
| `--json` / `--out` | none | Write the full JSON report / the markdown to a file |

Python 3.9+ and the standard library only; there are no dependencies.

## License

MIT
