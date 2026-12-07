"""Weekly job: pull Netflix's official Top 10 lists and match each title to TMDB.

Writes data/top10.json with Global, South Korea, Singapore and US lists for films and TV.
Runs in GitHub Actions (see .github/workflows/update-data.yml). Standard library only.
"""
import csv
import datetime
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request

TMDB_KEY = os.environ.get("TMDB_KEY")
if not TMDB_KEY:
    sys.exit("Set the TMDB_KEY repository secret (Settings > Secrets and variables > Actions)")
SOURCES = {
    "countries": [
        "https://www.netflix.com/tudum/top10/data/all-weeks-countries.tsv",
        "https://top10.netflix.com/data/all-weeks-countries.tsv",
    ],
    "global": [
        "https://www.netflix.com/tudum/top10/data/all-weeks-global.tsv",
        "https://top10.netflix.com/data/all-weeks-global.tsv",
    ],
}
COUNTRIES = {"KR": "South Korea", "SG": "Singapore", "US": "United States"}
UA = {"User-Agent": "Mozilla/5.0 (WatchPick personal app)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def read_tsv(kind):
    for url in SOURCES[kind]:
        try:
            text = get(url).decode("utf-8-sig")
            rows = list(csv.DictReader(io.StringIO(text), delimiter="\t"))
            if rows:
                print(f"{kind}: {len(rows)} rows from {url}")
                return rows
        except Exception as e:  # try the next mirror
            print(f"{kind}: failed {url} ({e})")
    sys.exit(f"Could not download Netflix {kind} data")


def tmdb(path, **params):
    params["api_key"] = TMDB_KEY
    url = f"https://api.themoviedb.org/3{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(3):
        try:
            return json.loads(get(url))
        except Exception as e:
            print(f"tmdb retry {attempt + 1}: {path} ({e})")
            time.sleep(2)
    return {}


_cache = {}


def match(title, kind):
    """Find the TMDB entry for a Netflix title. kind is 'movie' or 'tv'."""
    key = (title, kind)
    if key in _cache:
        return _cache[key]
    res = tmdb(f"/search/{kind}", query=title, language="en-US").get("results", [])
    name_key = "title" if kind == "movie" else "name"
    orig_key = "original_title" if kind == "movie" else "original_name"
    exact = [r for r in res if title.lower() in (str(r.get(name_key, "")).lower(), str(r.get(orig_key, "")).lower())]
    pick = max(exact or res[:3] or [{}], key=lambda r: r.get("popularity", 0))
    if not pick.get("id"):
        _cache[key] = None
        return None
    ko = tmdb(f"/{kind}/{pick['id']}", language="ko-KR")
    out = {
        "id": pick["id"],
        "type": kind,
        "name_en": pick.get(name_key) or title,
        "name_ko": ko.get(name_key) or pick.get(name_key) or title,
        "poster_path": pick.get("poster_path"),
        "vote_average": pick.get("vote_average", 0),
        "vote_count": pick.get("vote_count", 0),
        "date": pick.get("release_date") or pick.get("first_air_date") or "",
    }
    _cache[key] = out
    return out


def entry(rank, row, kind):
    m = match(row["show_title"], kind)
    season = row.get("season_title") or ""
    if season in ("N/A", row["show_title"]):
        season = ""
    base = {"rank": rank, "netflix_title": row["show_title"], "season": season, "weeks": int(row.get("cumulative_weeks_in_top_10") or 0)}
    if m:
        base.update(m)
    return base


def build():
    regions = {}

    glob = read_tsv("global")
    week = max(r["week"] for r in glob)
    latest = [r for r in glob if r["week"] == week]
    regions["GLOBAL"] = {"week": week}
    for kind, prefix in (("movie", "Films"), ("tv", "TV")):
        rows = [r for r in latest if r["category"].startswith(prefix)]
        rows.sort(key=lambda r: float(r.get("weekly_views") or 0) or float(r.get("weekly_hours_viewed") or 0) / 1e3, reverse=True)
        regions["GLOBAL"][kind] = [entry(i + 1, r, kind) for i, r in enumerate(rows[:10])]

    ctry = read_tsv("countries")
    for iso, name in COUNTRIES.items():
        rows = [r for r in ctry if r.get("country_iso2") == iso or r.get("country_name") == name]
        if not rows:
            print(f"no rows for {iso}")
            continue
        week = max(r["week"] for r in rows)
        latest = [r for r in rows if r["week"] == week]
        regions[iso] = {"week": week}
        for kind, cat in (("movie", "Films"), ("tv", "TV")):
            picked = sorted((r for r in latest if r["category"] == cat), key=lambda r: int(r["weekly_rank"]))
            regions[iso][kind] = [entry(int(r["weekly_rank"]), r, kind) for r in picked[:10]]

    out = {"updated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "regions": regions}
    os.makedirs("data", exist_ok=True)
    with open("data/top10.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for k, v in regions.items():
        print(k, v["week"], len(v.get("movie", [])), "films", len(v.get("tv", [])), "tv")


if __name__ == "__main__":
    build()
