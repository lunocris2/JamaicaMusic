#!/usr/bin/env python3
"""
Jamaica On This Day
-------------------
Finds Jamaican releases whose release date falls on today's month/day
in any past year, using the free MusicBrainz API (no API key needed).

Usage:
    python jamaica_on_this_day.py              # today
    python jamaica_on_this_day.py 2026-12-25   # pretend it's another day

Output: dashboard.html (open in your browser) and onthisday_YYYY-MM-DD.md
"""
import html
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date

# MusicBrainz requires a real contact in the User-Agent. Change this.
USER_AGENT = "JamaicaOnThisDay/1.0 (your-email@example.com)"
API = "https://musicbrainz.org/ws/2/release/"
START_YEAR = 1950
COUNTRY = "JM"
TOP_N = 100  # maximum number of songs to show

# Optional: free key from https://www.last.fm/api/account/create
# Leave blank to skip play counts.
LASTFM_KEY = os.environ.get("LASTFM_KEY", "")  # or paste your key between the last quotes
LASTFM_API = "https://ws.audioscrobbler.com/2.0/"


def youtube_link(artist, title):
    q = urllib.parse.quote_plus(f"{artist} {title}")
    return f"https://www.youtube.com/results?search_query={q}"


def lastfm_stats(artist, title, kind):
    """Returns (plays, listeners) from Last.fm, or None if unavailable."""
    if not LASTFM_KEY:
        return None
    first = artist.split(",")[0]
    methods = ["album", "track"] if kind == "Album" else ["track", "album"]
    for m in methods:
        params = urllib.parse.urlencode(
            {"method": f"{m}.getInfo", "api_key": LASTFM_KEY, "artist": first,
             m: title, "format": "json"}
        )
        try:
            req = urllib.request.Request(f"{LASTFM_API}?{params}",
                                         headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=20) as resp:
                info = json.load(resp).get(m)
            time.sleep(0.3)
            if info and info.get("playcount"):
                return int(info["playcount"]), int(info.get("listeners", 0))
        except Exception:
            continue
    return None


def fetch(query, offset=0):
    params = urllib.parse.urlencode(
        {"query": query, "fmt": "json", "limit": 100, "offset": offset}
    )
    req = urllib.request.Request(f"{API}?{params}", headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except Exception:
            time.sleep(2 * (attempt + 1))  # back off on 503s / timeouts
    return {"releases": [], "count": 0}


def find_for_day(day):
    results, seen = [], set()
    for year in range(START_YEAR, day.year):
        target = f"{year}-{day.month:02d}-{day.day:02d}"
        offset = 0
        while True:
            data = fetch(f"date:{target} AND country:{COUNTRY}", offset)
            for rel in data.get("releases", []):
                artist = ", ".join(
                    c.get("name", "") for c in rel.get("artist-credit", [])
                ) or "Unknown artist"
                title = rel.get("title", "Untitled")
                key = (artist.lower(), title.lower())
                if key in seen:
                    continue
                seen.add(key)
                kind = (rel.get("release-group") or {}).get("primary-type", "")
                tags = sorted(rel.get("tags", []), key=lambda t: t.get("count", 0), reverse=True)
                results.append(
                    {
                        "year": year,
                        "artist": artist,
                        "title": title,
                        "type": kind,
                        "mbid": rel["id"],
                        "url": f"https://musicbrainz.org/release/{rel['id']}",
                        "youtube": youtube_link(artist, title),
                        "tags": [t["name"] for t in tags[:3]],
                        "stats": lastfm_stats(artist, title, kind),
                    }
                )
            offset += 100
            if offset >= data.get("count", 0):
                break
            time.sleep(1.1)
        time.sleep(1.1)  # MusicBrainz rate limit: 1 request/second
    if LASTFM_KEY:
        # Rank by Last.fm play count (songs with no stats go last)
        results.sort(key=lambda r: r["stats"][0] if r["stats"] else -1, reverse=True)
    else:
        # No popularity data without a key, so keep the earliest years first
        results.sort(key=lambda r: r["year"])
    return results[:TOP_N]


# ---------------------------------------------------------------- dashboard

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jamaica On This Day</title>
<style>
:root { --bg:#fafaf5; --card:#fff; --text:#1a1a1a; --muted:#666; --green:#009b3a; --gold:#fed100; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#111; --card:#1d1d1d; --text:#f2f2f2; --muted:#aaa; }
}
* { box-sizing:border-box; }
body { margin:0; font-family:Segoe UI,Arial,sans-serif; background:var(--bg); color:var(--text); }
header { background:var(--green); color:#fff; padding:28px 24px; border-bottom:6px solid var(--gold); }
header h1 { margin:0; font-size:1.8rem; }
header p { margin:6px 0 0; opacity:.9; }
section { padding:0 24px; margin-top:24px; }
.art { position:relative; aspect-ratio:1; background:linear-gradient(135deg,var(--green),#000 140%); overflow:hidden; }
.art img { width:100%; height:100%; object-fit:cover; display:block; }
.art.noart::after { content:"🎵"; position:absolute; inset:0; display:flex; align-items:center;
                    justify-content:center; font-size:3rem; opacity:.6; }
.banner { display:flex; gap:24px; background:var(--card); border-radius:16px; overflow:hidden;
          border:2px solid var(--gold); box-shadow:0 2px 10px rgba(0,0,0,.2); }
.banner .art { width:260px; flex-shrink:0; aspect-ratio:auto; min-height:260px; }
.banner .info { padding:22px 22px 22px 0; display:flex; flex-direction:column; justify-content:center; }
.label { color:var(--green); font-weight:700; letter-spacing:.06em; text-transform:uppercase; font-size:.8rem; }
.banner h2 { margin:6px 0 2px; font-size:1.8rem; }
.timeline { background:var(--card); border-radius:12px; padding:18px 22px 12px; box-shadow:0 1px 4px rgba(0,0,0,.15); }
.track { position:relative; height:34px; margin:6px 12px 0; border-bottom:3px solid var(--gold); }
.dot { position:absolute; bottom:-8px; transform:translateX(-50%); border-radius:50%; border:0; padding:0;
       background:var(--green); cursor:pointer; opacity:.85; }
.dot:hover, .dot.on { background:#e62117; opacity:1; }
.axis { display:flex; justify-content:space-between; margin:14px 12px 0; color:var(--muted); font-size:.85rem; }
#tlinfo { color:var(--muted); font-size:.85rem; margin-top:6px; }
main { padding:24px; display:grid; gap:16px; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); }
.card { background:var(--card); border-radius:12px; overflow:hidden; border-left:5px solid var(--gold);
        box-shadow:0 1px 4px rgba(0,0,0,.15); display:flex; flex-direction:column; }
.card .body { padding:14px 16px 16px; }
.year { color:var(--green); font-weight:700; font-size:1.3rem; }
.title { font-weight:600; margin-top:4px; }
.artist { color:var(--muted); margin-top:2px; }
.chips { margin-top:8px; display:flex; flex-wrap:wrap; gap:6px; }
.chip { font-size:.72rem; padding:2px 9px; border-radius:99px; background:var(--gold); color:#222; font-weight:600; }
.type { color:var(--muted); font-size:.8rem; margin-top:8px; }
.stats { margin-top:8px; font-size:.85rem; color:var(--green); font-weight:600; }
.links { margin-top:12px; display:flex; gap:8px; }
.links a { font-size:.85rem; padding:5px 10px; border-radius:6px; text-decoration:none;
           color:var(--text); border:1px solid var(--muted); }
.links a.yt { background:#e62117; color:#fff; border-color:#e62117; }
.empty { color:var(--muted); }
@media (max-width:600px) { .banner { flex-direction:column; gap:0; } .banner .art { width:100%; }
                           .banner .info { padding:18px; } }
</style></head><body>
<header><h1>🇯🇲 Jamaica On This Day</h1><p>__DATE__ · __COUNT__</p></header>
__BANNER__
__TIMELINE__
<main>__CARDS__</main>
<script>
const dots=document.querySelectorAll('.dot'), cards=document.querySelectorAll('.card'),
      info=document.getElementById('tlinfo');
let active=null;
dots.forEach(d=>d.addEventListener('click',()=>{
  const y=d.dataset.year; active=(active===y)?null:y;
  dots.forEach(x=>x.classList.toggle('on',x.dataset.year===active));
  cards.forEach(c=>c.style.display=(!active||c.dataset.year===active)?'':'none');
  info.textContent=active?'Showing '+active+' · click the dot again to show all':'Click a dot to filter by year';
}));
</script>
</body></html>"""


def render_dashboard(day, songs):
    esc = html.escape

    def art(s, size):
        src = f"https://coverartarchive.org/release/{s['mbid']}/front-{size}"
        return (f'<div class="art"><img loading="lazy" src="{src}" alt="" '
                f'onerror="this.parentNode.classList.add(\'noart\');this.remove()"></div>')

    def chips(s):
        if not s["tags"]:
            return ""
        inner = "".join(f'<span class="chip">{esc(t)}</span>' for t in s["tags"])
        return f'<div class="chips">{inner}</div>'

    def stats(s):
        if not s["stats"]:
            return ""
        plays, listeners = s["stats"]
        return f'<div class="stats">▶ {plays:,} plays · 👤 {listeners:,} listeners</div>'

    def links(s):
        return (f'<div class="links"><a class="yt" href="{esc(s["youtube"])}" target="_blank">▶ YouTube</a>'
                f'<a href="{esc(s["url"])}" target="_blank">Details</a></div>')

    banner = timeline = ""
    if songs:
        f = songs[0]
        label = "⭐ Song of the Day" if LASTFM_KEY else "⭐ Featured release"
        banner = (f'<section><div class="banner">{art(f, 500)}<div class="info">'
                  f'<div class="label">{label}</div><h2>{esc(f["title"])}</h2>'
                  f'<div class="artist">{esc(f["artist"])} · {f["year"]}</div>'
                  f'{chips(f)}{stats(f)}{links(f)}</div></div></section>')

        counts = Counter(s["year"] for s in songs)
        lo, hi = min(counts), max(counts)
        span = max(hi - lo, 1)
        dots = "".join(
            f'<button class="dot" data-year="{y}" title="{y}: {c} release{"s" if c != 1 else ""}" '
            f'style="left:{(y - lo) / span * 100:.2f}%;width:{10 + min(c, 6) * 2}px;'
            f'height:{10 + min(c, 6) * 2}px"></button>'
            for y, c in sorted(counts.items())
        )
        timeline = (f'<section><div class="timeline"><div class="label">Timeline</div>'
                    f'<div class="track">{dots}</div>'
                    f'<div class="axis"><span>{lo}</span><span>{hi}</span></div>'
                    f'<div id="tlinfo">Click a dot to filter by year</div></div></section>')

    cards = "".join(
        f'<div class="card" data-year="{s["year"]}">{art(s, 250)}<div class="body">'
        f'<div class="year">{s["year"]}</div><div class="title">{esc(s["title"])}</div>'
        f'<div class="artist">{esc(s["artist"])}</div>{chips(s)}'
        f'<div class="type">{esc(s["type"])}</div>{stats(s)}{links(s)}</div></div>'
        for s in songs
    ) or '<p class="empty">No matches found for this date.</p>'

    count = f"{len(songs)} release{'s' if len(songs) != 1 else ''} found"
    return (PAGE.replace("__DATE__", day.strftime("%B %d")).replace("__COUNT__", count)
            .replace("__BANNER__", banner).replace("__TIMELINE__", timeline)
            .replace("__CARDS__", cards))


def main():
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    songs = find_for_day(day)
    with open("dashboard.html", "w", encoding="utf-8") as f:
        f.write(render_dashboard(day, songs))

    lines = [f"# Jamaican music released on {day.strftime('%B %d')}", ""]
    if not songs:
        lines.append("No matches found for this date.")
    for s in songs:
        kind = f" ({s['type']})" if s["type"] else ""
        plays = f" – {s['stats'][0]:,} plays" if s["stats"] else ""
        lines.append(f"- **{s['year']}** – {s['artist']} – {s['title']}{kind}{plays}  \n  {s['youtube']}")

    output = "\n".join(lines)
    print(output)
    with open(f"onthisday_{day.isoformat()}.md", "w", encoding="utf-8") as f:
        f.write(output + "\n")


if __name__ == "__main__":
    main()
