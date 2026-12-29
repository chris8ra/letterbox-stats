"""Build stats.json from your Letterboxd RSS feed (plus an optional diary.csv export)."""
import csv, html, json, os, re, urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date

USER = "chriswilson"  # <- change this
NS = {"lb": "https://letterboxd.com"}
START = "2027-01-01"  # stats count from this date


def key(e):
    return f'{e["watched"]}|{e["title"].lower()}|{e["year"]}'


def from_csv(path="diary.csv"):
          if today.isoformat() >= START:
        entries = [e for e in entries if e["watched"] >= START]
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [{
            "title": r["Name"], "year": r["Year"],
            "watched": r["Watched Date"] or r["Date"],
            "rating": float(r["Rating"]) if r["Rating"] else None,
            "rewatch": r["Rewatch"] == "Yes",
            "link": r["Letterboxd URI"],
        } for r in csv.DictReader(f)]

def review_text(item):
    if "letterboxd-review-" not in (item.findtext("guid") or ""):
        return None
    paragraphs = re.findall(r"<p>(.*?)</p>", item.findtext("description") or "", re.S)
    clean = [html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", p))).strip() for p in paragraphs]
    return "\n\n".join(p for p in clean if p and "may contain spoilers" not in p) or None
    
def from_rss(xml):
    out = []
    for item in ET.fromstring(xml).iter("item"):
        get = lambda tag: item.findtext(f"lb:{tag}", None, NS)
        if not get("watchedDate"):  # lists etc. are not diary entries
            continue
        rating = get("memberRating")
        out.append({
            "title": get("filmTitle"), "year": get("filmYear") or "",
            "watched": get("watchedDate"),
            "rating": float(rating) if rating else None,
            "rewatch": get("rewatch") == "Yes",
            "link": item.findtext("link"),
                        "review": review_text(item),
            "spoiler": "may contain spoilers" in (item.findtext("description") or ""),
            "poster": (re.search(r'<img src="([^"]+)"', item.findtext("description") or "") or [None, None])[1],
        })
    return out


def stats(entries, today):
    if today.isoformat() >= START:
        entries = [e for e in entries if e["watched"] >= START]
    entries = sorted(entries, key=lambda e: e["watched"], reverse=True)
    this_year = [e for e in entries if e["watched"].startswith(str(today.year))]
    month = today.strftime("%Y-%m")
    rated = [e["rating"] for e in entries if e["rating"] is not None]
    spread = Counter(rated)
    months = Counter(int(e["watched"][5:7]) for e in this_year)
    return {
        "year": today.year,
        "this_year": len(this_year),
        "this_month": sum(e["watched"].startswith(month) for e in entries),
        "logged": len(entries),
        "rewatches": sum(e["rewatch"] for e in entries),
        "average": round(sum(rated) / len(rated), 2) if rated else None,
        "months": [months[m] for m in range(1, 13)],
        "ratings": [spread[n / 2] for n in range(1, 11)],
         "review": next((e for e in entries if e.get("review")), None),
        "recent": entries[:10],
    }


def main():
    req = urllib.request.Request(f"https://letterboxd.com/{USER}/rss/",
                                 headers={"User-Agent": "personal-stats-script"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        fresh = from_rss(resp.read())

    saved = []
    if os.path.exists("diary.json"):
        with open("diary.json", encoding="utf-8") as f:
            saved = json.load(f)

    # Later sources win, so edits seen in the feed replace older copies.
    merged = {key(e): e for e in from_csv() + saved + fresh}
    entries = sorted(merged.values(), key=key, reverse=True)

    for name, data in (("diary.json", entries), ("stats.json", stats(entries, date.today()))):
        with open(name, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
