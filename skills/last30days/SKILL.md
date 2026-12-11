---
name: last30days
description: Research what actually worked on YouTube for a topic or niche in the last 30 days (or any recent window) - pulls recent videos, ranks them by how far each beat its own channel's average, and names the title, format and length patterns behind the winners. Use for "what's working in my niche right now", "what's trending on YouTube about X", "research the last month of videos on X", "find outlier videos", "what should my next video be about", or any request for recent YouTube competitor or trend research.
---

# last30days: recent YouTube niche research

Goal: give the creator a short, evidence-backed answer to "what is working in my niche
right now, and what should I make next?" Not a data dump.

## 1. Pin down the inputs

Ask only for what is missing:

- **Topic / niche query**: the words a viewer would search, e.g. `home espresso`, not `coffee content`.
  Run 2-3 phrasings if the niche is broad, e.g. `espresso machine` and `latte art`.
- **Window**: default 30 days (`--days`). Use 7-14 for fast-moving news topics.
- **Format**: `any` (default), `shorts`, or `long`.
- **Region / language** if the creator targets one market (`--region IN --lang hi`).

## 2. Get the data

The script needs a YouTube Data API v3 key in `YOUTUBE_API_KEY`. If it is missing, tell the
user how to create one: Google Cloud Console, enable "YouTube Data API v3", Credentials,
then "Create API key". It costs nothing within the default 10,000 units/day quota. One run with `--max 100`
uses roughly 200-210 units.

```bash
python3 skills/last30days/scripts/last30days.py "home espresso" --days 30 --save-raw raw.json --json report.json --out report.md
```

Useful flags: `--format shorts|long`, `--region GB`, `--lang en`, `--order relevance`
(default `viewCount`), `--max 50` to save quota, `--top 30` for a longer table.
Re-analyse saved data without spending quota: `--from-raw raw.json --format shorts`.

If another YouTube research tool is connected (for example a vidIQ or Uplika
`search_youtube_videos` / outlier tool), you may use it instead. Apply the same analysis
in step 3.

## 3. Read the results like a strategist

The ranking metric is the **outlier score**: video views divided by the channel's average
views per video. 1x is normal for that channel, 5x or more is a breakout. This matters
more than raw views, because big channels get big views by default.

From `report.json` / the markdown, work out:

1. **The 3-5 repeatable formulas.** Group the top outliers by *idea*, not by wording, e.g.
   "budget challenge: I tried X for $Y", "mistake callout: STOP doing X", "head-to-head:
   A vs B". For each, cite 2+ example videos with their outlier score and link.
2. **Small-channel breakouts.** Videos at 5x or more from channels under 100K subs prove that
   the *idea* won, not the audience. These are the safest formulas to copy.
3. **Format and length.** Compare the top 20%'s median length with everyone's, and check the Shorts share.
   Say plainly whether long-form or Shorts is winning in this niche this month.
4. **Title signals.** Use `top_words_by_outlier_weight` and `title_patterns`, e.g. numbers,
   questions, first person.
5. **Gaps.** Spot topics with high outliers but few videos (low competition), and
   saturated ones where many channels publish with median outliers under 1x.

Be honest about sample size. With fewer than about 20 videos, say the signal is weak and suggest
a broader query or a longer window. View counts on videos under 3 days old are still
moving.

## 4. Deliver

Reply in this shape and keep it tight:

```
## What's working in <niche> (last N days)
<2-sentence headline finding>

### Formulas that are winning
1. <Formula name>: <why it works>. e.g. "<title>" (<outlier>x, <views>) <link>
...

### Format
<Shorts vs long, ideal length>

### 5 video ideas for you
1. <Title> - formula used, why now
...

_Based on <n> videos published <date range>; outlier = views / channel average._
```

The ideas must be specific titles the creator could film this week, each tied to a
formula you found. Do not invent statistics; every number must come from the report.
