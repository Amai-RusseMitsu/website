"""Google Scholar statistics: weekly logging and the charts on the CV page.

    python scholar.py        fetch this week's numbers and add them to data/scholar.json

It asks SerpApi (https://serpapi.com) for the Google Scholar profile below and needs
the API key in the environment variable SERPAPI_KEY. The GitHub Action in
.github/workflows/scholar.yml runs this every week, then runs build.py and commits.
To run it yourself in PowerShell:

    $env:SERPAPI_KEY = "your key"; python scholar.py; python build.py

build.py calls render() below to draw the "Bibliometrics" section wherever a page
contains {{bibliometrics}} (currently the bottom of content/pages/research.html). Until the first successful fetch there is no data file
and the section is left out.
"""

import datetime
import html
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AUTHOR_ID = "pp5vORAAAAAJ"
PROFILE_URL = f"https://scholar.google.com/citations?user={AUTHOR_ID}&hl=en"
DATA_FILE = Path(__file__).resolve().parent / "data" / "scholar.json"

# The weekly readings are always saved to data/scholar.json. Set this to True to also
# show them on the site: trend charts for citations and h-index, and a table of readings.
SHOW_WEEKLY_LOG = False

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ---------------------------------------------------------------- fetching

def fetch():
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if not key:
        sys.exit("Set the SERPAPI_KEY environment variable first (see the top of scholar.py).")
    query = urllib.parse.urlencode({"engine": "google_scholar_author", "author_id": AUTHOR_ID,
                                    "hl": "en", "api_key": key})
    try:
        with urllib.request.urlopen("https://serpapi.com/search.json?" + query, timeout=60) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:      # never print the URL: it contains the key
        sys.exit(f"SerpApi answered with HTTP {error.code}. Check the key and your monthly quota.")
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        sys.exit(f"Could not reach SerpApi: {type(error).__name__}")
    if reply.get("error"):
        sys.exit(f"SerpApi error: {reply['error']}")

    cited = reply.get("cited_by") or {}
    stats = {}
    for row in cited.get("table") or []:
        for name, values in row.items():
            stats[name] = values.get("all")
    try:
        entry = {"citations": int(stats["citations"]), "h_index": int(stats["h_index"]),
                 "i10_index": int(stats["i10_index"])}
    except (KeyError, TypeError, ValueError):
        sys.exit("SerpApi replied, but without the citation table. Nothing was saved.")
    per_year = [{"year": int(g["year"]), "citations": int(g["citations"])} for g in cited.get("graph") or []]
    return entry, per_year


def update():
    entry, per_year = fetch()
    today = datetime.date.today().isoformat()
    data = load() or {"author_id": AUTHOR_ID, "log": []}
    data["log"] = [e for e in data["log"] if e["date"] != today] + [{"date": today, **entry}]
    data["log"].sort(key=lambda e: e["date"])
    data["updated"] = today
    if per_year:
        data["per_year"] = per_year
    DATA_FILE.parent.mkdir(exist_ok=True)
    DATA_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{today}: {entry['citations']} citations, h-index {entry['h_index']}, "
          f"i10-index {entry['i10_index']} ({len(data['log'])} weekly entries logged)")


def load():
    if not DATA_FILE.exists():
        return None
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- drawing

def nice_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def fmt(n):
    return f"{n:,}"


def axis(low, high, whole=True):
    """Round axis limits and about four tick values covering low..high."""
    if high <= low:
        low, high = (low - 1, high + 1) if low > 0 else (0, max(high, 1) + 1)
    raw = (high - low) / 4
    power = 10 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 5, 10) if m * power >= raw)
    if whole:
        step = max(1, int(step))
    start = math.floor(low / step) * step
    ticks = []
    while not ticks or ticks[-1] < high:
        ticks.append(start + step * len(ticks))
    return ticks


# Sized for the narrow side column, so the labels stay readable there.
W, H = 250, 180
LEFT, RIGHT, TOP, BOTTOM = 30, 10, 20, 24


def frame(ticks, title):
    """Opening svg tag plus horizontal gridlines and y labels."""
    lo, hi = ticks[0], ticks[-1]
    y = lambda v: TOP + (H - TOP - BOTTOM) * (1 - (v - lo) / (hi - lo))
    parts = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(title)}">']
    for t in ticks:
        parts.append(f'<line class="grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>')
        parts.append(f'<text class="tick" x="{LEFT - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{fmt(t)}</text>')
    return parts, y


def bar_chart(per_year):
    title = "Citations per year"
    ticks = axis(0, max(p["citations"] for p in per_year))
    parts, y = frame(ticks, title)
    band = (W - LEFT - RIGHT) / len(per_year)
    width = min(44, band * 0.62)
    label_every = max(1, math.ceil(32 / band))      # skip year labels that would collide
    for i, p in enumerate(per_year):
        cx = LEFT + band * (i + 0.5)
        top, base = y(p["citations"]), y(0)
        r = min(4, (base - top) / 2, width / 2)
        x0, x1 = cx - width / 2, cx + width / 2
        parts.append("<g>")
        parts.append(f'<title>{p["year"]}: {fmt(p["citations"])} citations</title>')
        parts.append(f'<rect class="hit" x="{cx - band / 2:.1f}" y="{TOP}" width="{band:.1f}" height="{H - TOP - BOTTOM}"/>')
        if p["citations"] > 0:
            parts.append(f'<path class="bar" d="M{x0:.1f},{base:.1f} V{top + r:.1f} Q{x0:.1f},{top:.1f} {x0 + r:.1f},{top:.1f} '
                         f'H{x1 - r:.1f} Q{x1:.1f},{top:.1f} {x1:.1f},{top + r:.1f} V{base:.1f} Z"/>')
        if band >= 26 or i == len(per_year) - 1:
            parts.append(f'<text class="value" x="{cx:.1f}" y="{top - 6:.1f}" text-anchor="middle">{fmt(p["citations"])}</text>')
        if (len(per_year) - 1 - i) % label_every == 0:
            parts.append(f'<text class="tick" x="{cx:.1f}" y="{H - 8}" text-anchor="middle">{p["year"]}</text>')
        parts.append("</g>")
    parts.append(f'<line class="base" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    parts.append("</svg>")
    return figure(title, "As counted by Google Scholar", parts)


def line_chart(log, field, title, unit, stepped=False):
    values = [e[field] for e in log]
    days = [datetime.date.fromisoformat(e["date"]).toordinal() for e in log]
    ticks = axis(min(values), max(values))
    parts, y = frame(ticks, title)
    span = max(days[-1] - days[0], 1)
    x = lambda d: LEFT + 6 + (W - LEFT - RIGHT - 12 - 34) * (d - days[0]) / span
    points = [(x(d), y(v)) for d, v in zip(days, values)]
    path = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for (px, py), (qx, qy) in zip(points, points[1:]):
        path += (f" H{qx:.1f} V{qy:.1f}" if stepped else f" L{qx:.1f},{qy:.1f}")
    parts.append(f'<path class="line" d="{path}"/>')
    show_dots = len(points) <= 26
    for i, ((px, py), e) in enumerate(zip(points, log)):
        last = i == len(points) - 1
        parts.append("<g>")
        parts.append(f'<title>{nice_date(e["date"])}: {fmt(e[field])} {unit}</title>')
        if show_dots or last:
            parts.append(f'<circle class="dot" cx="{px:.1f}" cy="{py:.1f}" r="4"/>')
        parts.append(f'<circle class="hit" cx="{px:.1f}" cy="{py:.1f}" r="11"/>')
        parts.append("</g>")
    lx, ly = points[-1]
    parts.append(f'<text class="value" x="{lx + 9:.1f}" y="{ly + 4:.1f}">{fmt(values[-1])}</text>')
    parts.append(f'<text class="tick" x="{points[0][0]:.1f}" y="{H - 8}" text-anchor="start">{nice_date(log[0]["date"])}</text>')
    parts.append(f'<text class="tick" x="{lx:.1f}" y="{H - 8}" text-anchor="end">{nice_date(log[-1]["date"])}</text>')
    parts.append("</svg>")
    return figure(title, "Logged weekly from Google Scholar", parts)


def figure(title, note, svg_parts):
    return ('<figure class="chart-box">\n'
            f'  <figcaption><strong>{title}</strong><span>{note}</span></figcaption>\n  '
            + "\n  ".join(svg_parts) + "\n</figure>")


def render():
    """HTML for the Bibliometrics section, or "" when nothing has been logged yet."""
    data = load()
    if not data or not data.get("log"):
        return ""
    log = data["log"]
    latest = log[-1]
    out = ['<aside class="sidebar sidebar-sticky" id="bibliometrics" aria-label="Bibliometrics">',
           '<h2>Bibliometrics</h2>', '<div class="stats">']
    for field, name in (("citations", "Citations"), ("h_index", "h-index"), ("i10_index", "i10-index")):
        out.append(f'  <div class="stat"><strong>{fmt(latest[field])}</strong><span>{name}</span></div>')
    out.append("</div>")
    out.append(f'<p class="muted">From Google Scholar, updated {nice_date(latest["date"])}.</p>')

    charts = []
    if data.get("per_year"):
        charts.append(bar_chart(data["per_year"]))
    if SHOW_WEEKLY_LOG and len(log) >= 2:
        charts.append(line_chart(log, "citations", "Total citations", "citations"))
        charts.append(line_chart(log, "h_index", "h-index", "h-index", stepped=True))
    if charts:
        out.append('<div class="charts">\n' + "\n".join(charts) + "\n</div>")
    if not SHOW_WEEKLY_LOG:
        return "\n".join(out + ["</aside>"])
    if len(log) < 2:
        out.append(f'<p class="muted">Weekly tracking of citations and h-index began on {nice_date(log[0]["date"])}; '
                   "the trend charts appear once there are two readings.</p>")

    rows = "\n".join(f'    <tr><td>{nice_date(e["date"])}</td><td>{fmt(e["citations"])}</td>'
                     f'<td>{e["h_index"]}</td><td>{e["i10_index"]}</td></tr>' for e in reversed(log))
    out.append('<details class="data-table">\n  <summary>Show the logged numbers</summary>\n  <table>\n'
               '    <tr><th>Date</th><th>Citations</th><th>h-index</th><th>i10-index</th></tr>\n'
               f'{rows}\n  </table>\n</details>')
    return "\n".join(out + ["</aside>"])


if __name__ == "__main__":
    update()
