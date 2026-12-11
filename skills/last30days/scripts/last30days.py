#!/usr/bin/env python3
"""last30days - what worked on YouTube for a topic in the last N days.

Pulls recent videos for a search query from the YouTube Data API v3, enriches
them with video and channel statistics, and ranks them by how far each video
beat its own channel's average ("outlier score").

Standard library only. Needs an API key in YOUTUBE_API_KEY (or --api-key).

Examples:
  last30days.py "home espresso"
  last30days.py "budget travel" --days 14 --format shorts --region GB
  last30days.py "ai tools" --save-raw raw.json --json report.json
  last30days.py --from-raw raw.json            # re-analyse without API calls
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

API = "https://www.googleapis.com/youtube/v3/"

STOPWORDS = set("""
a an and are as at be by for from has have how i in is it its my of on or our
so that the this to was we what when where who why with you your vs not can
do does did just more most new best top get got one all out up no yes will
""".split())


# --------------------------------------------------------------------------- API
def api_get(endpoint: str, params: dict, key: str) -> dict:
    params = {**params, "key": key}
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(body)["error"]["message"]
        except Exception:
            msg = body[:300]
        sys.exit(f"YouTube API error {e.code} on {endpoint}: {msg}")


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def fetch(query: str, days: int, max_results: int, key: str, region: str | None,
          lang: str | None, order: str, duration: str | None) -> dict:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids: list[str] = []
    token = None
    while len(ids) < max_results:
        params = {
            "part": "id", "type": "video", "q": query, "order": order,
            "publishedAfter": since, "maxResults": min(50, max_results - len(ids)),
        }
        if region:
            params["regionCode"] = region
        if lang:
            params["relevanceLanguage"] = lang
        if duration:
            params["videoDuration"] = duration
        if token:
            params["pageToken"] = token
        res = api_get("search", params, key)
        ids += [it["id"]["videoId"] for it in res.get("items", []) if it["id"].get("videoId")]
        token = res.get("nextPageToken")
        if not token:
            break
    ids = list(dict.fromkeys(ids))

    videos = []
    for batch in chunks(ids, 50):
        res = api_get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(batch)}, key)
        videos += res.get("items", [])

    ch_ids = list(dict.fromkeys(v["snippet"]["channelId"] for v in videos))
    channels = []
    for batch in chunks(ch_ids, 50):
        res = api_get("channels", {"part": "snippet,statistics", "id": ",".join(batch)}, key)
        channels += res.get("items", [])

    return {
        "query": query, "days": days, "fetched_at": datetime.now(timezone.utc).isoformat(),
        "videos": videos, "channels": channels,
    }


# ---------------------------------------------------------------------- analysis
def iso_duration_seconds(s: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    d, h, mi, se = (int(x) if x else 0 for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def fmt_num(n: float) -> str:
    n = float(n)
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(n) >= div:
            return f"{n / div:.1f}{unit}"
    return f"{n:.0f}"


def fmt_dur(sec: int) -> str:
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def analyse(raw: dict, fmt: str = "any") -> dict:
    now = datetime.fromisoformat(raw["fetched_at"])
    chans = {}
    for c in raw["channels"]:
        st = c.get("statistics", {})
        vc = int(st.get("videoCount", 0) or 0)
        tv = int(st.get("viewCount", 0) or 0)
        chans[c["id"]] = {
            "title": c["snippet"]["title"],
            "subs": int(st.get("subscriberCount", 0) or 0),
            "hidden_subs": bool(st.get("hiddenSubscriberCount")),
            "avg_views": (tv / vc) if vc else 0,
            "video_count": vc,
        }

    rows = []
    for v in raw["videos"]:
        sn, st = v["snippet"], v.get("statistics", {})
        secs = iso_duration_seconds(v.get("contentDetails", {}).get("duration", ""))
        is_short = 0 < secs <= 180
        if fmt == "shorts" and not is_short:
            continue
        if fmt == "long" and is_short:
            continue
        views = int(st.get("viewCount", 0) or 0)
        likes = int(st.get("likeCount", 0) or 0)
        comments = int(st.get("commentCount", 0) or 0)
        pub = datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
        age = max((now - pub).total_seconds() / 86400, 0.25)
        ch = chans.get(sn["channelId"], {})
        avg = ch.get("avg_views") or 0
        subs = ch.get("subs") or 0
        rows.append({
            "id": v["id"], "url": f"https://youtu.be/{v['id']}",
            "title": sn["title"], "channel": sn["channelTitle"], "channel_id": sn["channelId"],
            "published": sn["publishedAt"], "weekday": pub.strftime("%a"), "hour_utc": pub.hour,
            "age_days": round(age, 1), "duration_s": secs, "is_short": is_short,
            "views": views, "likes": likes, "comments": comments,
            "views_per_day": round(views / age),
            "engagement": round((likes + comments) / views, 4) if views else 0,
            "channel_subs": subs, "channel_avg_views": round(avg),
            "outlier": round(views / avg, 2) if avg else None,
            "views_per_sub": round(views / subs, 2) if subs else None,
        })

    # Outlier first; videos without a channel baseline fall back to views/day.
    rows.sort(key=lambda r: (r["outlier"] is not None, r["outlier"] or 0, r["views_per_day"]), reverse=True)

    words, bigrams = Counter(), Counter()
    weighted = Counter()
    for r in rows:
        toks = [t for t in re.findall(r"[a-z0-9']+", r["title"].lower()) if t not in STOPWORDS and len(t) > 2]
        words.update(set(toks))
        bigrams.update(set(zip(toks, toks[1:])))
        for t in set(toks):
            weighted[t] += min(r["outlier"] or 0, 50)

    title_patterns = Counter()
    for r in rows:
        t = r["title"]
        if re.search(r"\d", t):
            title_patterns["contains a number"] += 1
        if "?" in t:
            title_patterns["is a question"] += 1
        if re.search(r"\b(i|my|me)\b", t, re.I):
            title_patterns["first person (I/my)"] += 1
        if re.search(r"\b(vs\.?|versus)\b", t, re.I):
            title_patterns["comparison (vs)"] += 1
        if re.search(r"\b(how to|guide|tutorial|explained)\b", t, re.I):
            title_patterns["how-to / explainer"] += 1
        if re.search(r"[A-Z]{4,}", t):
            title_patterns["ALL-CAPS word"] += 1
        if "#shorts" in t.lower():
            title_patterns["#shorts tag"] += 1

    def med(xs):
        xs = [x for x in xs if x is not None]
        return statistics.median(xs) if xs else 0

    ch_counter = Counter(r["channel"] for r in rows)
    ch_views = Counter()
    for r in rows:
        ch_views[r["channel"]] += r["views"]

    top = rows[: max(1, len(rows) // 5)]
    summary = {
        "videos": len(rows),
        "shorts_share": round(sum(r["is_short"] for r in rows) / len(rows), 2) if rows else 0,
        "median_views": med([r["views"] for r in rows]),
        "median_views_per_day": med([r["views_per_day"] for r in rows]),
        "median_outlier": med([r["outlier"] for r in rows]),
        "median_duration_s_all": med([r["duration_s"] for r in rows]),
        "median_duration_s_top20pct": med([r["duration_s"] for r in top]),
        "median_subs_top20pct": med([r["channel_subs"] for r in top]),
        "small_channel_breakouts": sum(1 for r in rows if (r["outlier"] or 0) >= 5 and r["channel_subs"] < 100_000),
        "top_words": words.most_common(15),
        "top_words_by_outlier_weight": [(w, round(s, 1)) for w, s in weighted.most_common(15)],
        "top_bigrams": [(" ".join(b), n) for b, n in bigrams.most_common(10)],
        "title_patterns": title_patterns.most_common(),
        "upload_weekdays": Counter(r["weekday"] for r in rows).most_common(),
        "most_active_channels": ch_counter.most_common(8),
        "channels_by_views": [(c, v) for c, v in ch_views.most_common(8)],
    }
    return {"query": raw["query"], "days": raw["days"], "fetched_at": raw["fetched_at"],
            "format": fmt, "summary": summary, "videos": rows}


# ------------------------------------------------------------------------ report
def markdown(rep: dict, top_n: int) -> str:
    s = rep["summary"]
    out = [f"# YouTube, last {rep['days']} days: \"{rep['query']}\"",
           f"_Fetched {rep['fetched_at'][:16].replace('T', ' ')} UTC. Format filter: {rep['format']}. "
           f"{s['videos']} videos analysed._", ""]
    if not rep["videos"]:
        out.append("No videos matched. Try a broader query, more days, or `--format any`.")
        return "\n".join(out)

    out += ["## Snapshot", "",
            f"- Median views: **{fmt_num(s['median_views'])}** ({fmt_num(s['median_views_per_day'])}/day)",
            f"- Median outlier score: **{s['median_outlier']:.1f}x** channel average",
            f"- Shorts share: **{int(s['shorts_share'] * 100)}%**",
            f"- Median length: all {fmt_dur(int(s['median_duration_s_all']))}, "
            f"top 20% {fmt_dur(int(s['median_duration_s_top20pct']))}",
            f"- Median channel size of top 20%: **{fmt_num(s['median_subs_top20pct'])} subs**",
            f"- Small-channel breakouts (>=5x, <100K subs): **{s['small_channel_breakouts']}**", ""]

    out += [f"## Top {min(top_n, len(rep['videos']))} by outlier score", "",
            "| # | Outlier | Views | Views/day | Len | Channel (subs) | Title |",
            "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rep["videos"][:top_n], 1):
        o = f"{r['outlier']}x" if r["outlier"] is not None else "n/a"
        title = r["title"].replace("|", "/")
        out.append(f"| {i} | {o} | {fmt_num(r['views'])} | {fmt_num(r['views_per_day'])} | "
                   f"{fmt_dur(r['duration_s'])}{' S' if r['is_short'] else ''} | "
                   f"{r['channel']} ({fmt_num(r['channel_subs'])}) | [{title}]({r['url']}) |")
    out.append("")

    out += ["## Title signals", "",
            "Words that most often appear in high-outlier titles: " +
            ", ".join(f"`{w}`" for w, _ in s["top_words_by_outlier_weight"][:12]), "",
            "Most common phrases: " + ", ".join(f"`{b}` ({n})" for b, n in s["top_bigrams"]), "",
            "Patterns: " + ", ".join(f"{p} ({n})" for p, n in s["title_patterns"]), ""]
    out += ["## Who is publishing", "",
            "Most videos: " + ", ".join(f"{c} ({n})" for c, n in s["most_active_channels"]), "",
            "Most views: " + ", ".join(f"{c} ({fmt_num(v)})" for c, v in s["channels_by_views"]), "",
            "Upload weekdays: " + ", ".join(f"{d} {n}" for d, n in s["upload_weekdays"]), ""]
    return "\n".join(out)


# --------------------------------------------------------------------------- CLI
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("query", nargs="?", help="topic / niche to research")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--max", type=int, default=100, help="max videos to pull (search costs 100 quota units per 50)")
    p.add_argument("--order", default="viewCount", choices=["viewCount", "relevance", "date", "rating"])
    p.add_argument("--format", default="any", choices=["any", "shorts", "long"])
    p.add_argument("--region", help="ISO country code, e.g. US, GB, IN")
    p.add_argument("--lang", help="relevance language, e.g. en, hi, es")
    p.add_argument("--top", type=int, default=20, help="rows in the markdown table")
    p.add_argument("--api-key", default=os.environ.get("YOUTUBE_API_KEY"))
    p.add_argument("--save-raw", help="write raw API data here for later --from-raw runs")
    p.add_argument("--from-raw", help="analyse a saved raw file instead of calling the API")
    p.add_argument("--json", help="also write the full analysed report as JSON")
    p.add_argument("--out", help="write the markdown report to this file instead of stdout")
    a = p.parse_args(argv)

    if a.from_raw:
        with open(a.from_raw) as f:
            raw = json.load(f)
    else:
        if not a.query:
            p.error("query is required unless --from-raw is given")
        if not a.api_key:
            sys.exit("Set YOUTUBE_API_KEY (YouTube Data API v3 key) or pass --api-key.")
        # Filter Shorts at search time where possible to save quota.
        dur = "short" if a.format == "shorts" else None
        raw = fetch(a.query, a.days, a.max, a.api_key, a.region, a.lang, a.order, dur)
        if a.save_raw:
            with open(a.save_raw, "w") as f:
                json.dump(raw, f)

    rep = analyse(raw, a.format)
    if a.json:
        with open(a.json, "w") as f:
            json.dump(rep, f, indent=2)
    md = markdown(rep, a.top)
    if a.out:
        with open(a.out, "w") as f:
            f.write(md + "\n")
        print(f"wrote {a.out}", file=sys.stderr)
    else:
        print(md)


if __name__ == "__main__":
    main()
