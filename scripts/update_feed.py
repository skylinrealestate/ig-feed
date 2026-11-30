#!/usr/bin/env python3
"""Fetch Sky's latest Instagram home-tour reels and write feed.json + local thumbnails.
Only thumbnails + permalinks are published. No video URLs are ever written."""
import json, os, re, sys, urllib.request, urllib.parse, glob, datetime

TOKEN = os.environ.get("IG_TOKEN", "").strip()
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
LIMIT = int(os.environ.get("FEED_LIMIT", "12"))
FIELDS = "id,media_type,caption,permalink,thumbnail_url,timestamp"
TOUR = re.compile(r"(\b\d+\s*(beds?|bd|br|bedrooms?)\b|\U0001F6CF)", re.I)

def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)

def fetch_media():
    q = urllib.parse.urlencode({"fields": FIELDS, "limit": 50, "access_token": TOKEN})
    bases = []
    if IG_USER_ID:
        bases.append(f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media")
    bases.append("https://graph.instagram.com/me/media")
    last = None
    for base in bases:
        try:
            items, url = [], f"{base}?{q}"
            while url and len(items) < 150:
                d = get(url)
                items += d.get("data", [])
                url = d.get("paging", {}).get("next")
            return items
        except Exception as e:  # never print the token
            last = getattr(e, "code", type(e).__name__)
    sys.exit(f"Instagram API request failed ({last})")

def first_line(s):
    s = (s or "").split("\n")[0]
    s = re.sub(r"[✨️#].*$", "", s).strip()
    return s[:90] or "Bay Area home tour"

def main():
    if not TOKEN:
        sys.exit("IG_TOKEN secret is missing")
    posts = [m for m in fetch_media()
             if m.get("media_type") == "VIDEO" and m.get("thumbnail_url")
             and TOUR.search(m.get("caption") or "")][:LIMIT]
    if not posts:
        sys.exit("No tour videos found; keeping the previous feed")
    os.makedirs("thumbs", exist_ok=True)
    keep, out = set(), []
    for m in posts:
        name = f"thumbs/{m['id']}.jpg"
        keep.add(name)
        if not os.path.exists(name):
            req = urllib.request.Request(m["thumbnail_url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r, open(name, "wb") as f:
                f.write(r.read())
        out.append({"permalink": m["permalink"], "thumb": name, "alt": first_line(m.get("caption"))})
    for old in glob.glob("thumbs/*.jpg"):
        if old not in keep:
            os.remove(old)
    with open("feed.json", "w") as f:
        json.dump({"generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "posts": out}, f, ensure_ascii=False, indent=1)
    print(f"Wrote {len(out)} posts")

if __name__ == "__main__":
    main()
