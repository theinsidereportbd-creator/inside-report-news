#!/usr/bin/env python3
"""The Inside - খসড়া তালিকা বানানোর স্ক্রিপ্ট.

docs/news.json পড়ে খবরগুলোকে বিষয় (দেশ/রাজনীতি/অপরাধ/আন্তর্জাতিক...) অনুযায়ী ভাগ করে,
একই ঘটনা একাধিক পত্রিকায় এসেছে কিনা মিলিয়ে drafts/latest.md লেখে।
এটা যাচাই নয়, শুধু বাছাইয়ের সহায়ক। চূড়ান্ত যাচাই Claude ও সম্পাদক করবেন।
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/news.json")
OUT_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("drafts")
OWN_DAYS = 14         # নিজস্ব লেখা/ভিডিও কত দিনের দেখাবে
HOURS = 36            # শুধু এত ঘণ্টার মধ্যের খবর
SIM = 0.45            # শিরোনাম কতটা মিললে একই ঘটনা ধরা হবে
BST = timezone(timedelta(hours=6))

CATS = [
    ("অপরাধ", ["খুন", "হত্যা", "ধর্ষণ", "গ্রেপ্তার", "গ্রেফতার", "ডাকাতি", "ছিনতাই", "মামলা",
              "পুলিশ", "লাশ", "আদালত", "রিমান্ড", "অভিযুক্ত", "দুদক", "মাদক", "ইয়াবা", "চাঁদাবাজি",
              "murder", "arrest", "police", "rape", "court", "remand", "acc "]),
    ("রাজনীতি", ["বিএনপি", "আওয়ামী", "জামায়াত", "এনসিপি", "নির্বাচন", "সংসদ", "মন্ত্রী", "প্রধানমন্ত্রী",
               "সংলাপ", "রাজনীতি", "হাসিনা", "তারেক", "ইসি ", "সরকার", "সংসদ সদস্য", "এমপি", "দল",
               "election", "parliament", "bnp", "awami", "jamaat", "minister", "government"]),
    ("অর্থনীতি", ["ডলার", "রিজার্ভ", "মূল্যস্ফীতি", "বাজেট", "ব্যাংক", "শেয়ারবাজার", "রপ্তানি", "আমদানি",
                "রেমিট্যান্স", "টাকা", "দাম", "বিনিয়োগ",
                "economy", "tax", "import", "bank", "inflation", "budget", "export", "taka", "remittance"]),
    ("আন্তর্জাতিক", ["ভারত", "যুক্তরাষ্ট্র", "চীন", "রাশিয়া", "ইসরায়েল", "গাজা", "ইউক্রেন", "পাকিস্তান",
                  "মিয়ানমার", "রোহিঙ্গা", "ইরান", "জাতিসংঘ", "ট্রাম্প", "মোদি", "নেপাল",
                  "india", "china", "russia", "israel", "gaza", "ukraine", "pakistan", "myanmar",
                  "trump", "modi", "un "]),
]
DEFAULT_CAT = "দেশ ও সাধারণ"
ORDER = ["রাজনীতি", "অপরাধ", "আন্তর্জাতিক", "অর্থনীতি", DEFAULT_CAT]
STOP = set("এর ও এবং করে করা হয়েছে হবে হয় থেকে জন্য নিয়ে কী কি না এই সেই ওই তার তাদের the a an of to in on for and is are".split())


def pick(d, *keys):
    for k in keys:
        v = d.get(k)
        if v not in (None, ""):
            return v
    return ""


def load_items(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        for k in ("items", "articles", "news", "headlines", "data"):
            if isinstance(data.get(k), list):
                data = data[k]
                break
        else:
            lists = [v for v in data.values() if isinstance(v, list)]
            data = max(lists, key=len) if lists else []
    items = []
    for it in data:
        if not isinstance(it, dict):
            continue
        title = str(pick(it, "title", "headline", "t")).strip()
        link = str(pick(it, "link", "url", "u")).strip()
        if not title or not link:
            continue
        outlet = str(pick(it, "outlet", "source", "name", "o", "s")).strip()
        dom = domain(link)
        if not outlet or outlet in ("অজানা", "unknown"):
            outlet = dom or "অজানা"
        own = is_own(title, dom, outlet)
        if is_video_channel(dom) and not own:
            continue
        region = str(pick(it, "region", "r")).strip()
        when = parse_time(pick(it, "published", "time", "date", "ts", "pubDate", "p", "d"))
        items.append({"title": title, "link": link, "outlet": outlet, "region": region, "when": when, "own": own})
    return items


OWN_DOMAINS = ("theinsidereportbd",)
OWN_TITLE = ("the inside", "inside report bd", "theinsidereportbd", "tir_bd", "tir-bd")
BD_EN = ("thedailystar.net", "tbsnews.net", "dhakatribune.com", "bdnews24.com", "prothomalo.com",
         "newagebd.net", "observerbd.com", "thefinancialexpress.com.bd", "daily-sun.com", "unb.com.bd",
         "bssnews.net", "dailyasianage.com", "newnation.live", "bangladeshpost.net", "risingbd.com")


def domain(link):
    m = re.match(r"https?://([^/]+)", link)
    return m.group(1).lower().removeprefix("www.") if m else ""


def is_own(title, dom, outlet=""):
    t = (title + " " + outlet).lower()
    return any(o in dom for o in OWN_DOMAINS) or any(o in t for o in OWN_TITLE)


def is_video_channel(dom):
    return "youtube.com" in dom or "youtu.be" in dom   # অন্য চ্যানেল সংবাদ-সূত্র নয় or any(o in t for o in OWN_TITLE)


def is_foreign(it):
    """ইংরেজি শিরোনাম + বিদেশি সাইট = আন্তর্জাতিক।"""
    dom = domain(it["link"])
    latin = len(re.findall(r"[A-Za-z]", it["title"]))
    bangla = len(re.findall(r"[\u0980-\u09FF]", it["title"]))
    if bangla > latin:
        return False
    if dom.endswith(".bd") or any(b in dom for b in BD_EN):
        return False
    return latin > 10


def parse_time(v):
    if not v:
        return None
    if isinstance(v, (int, float)):
        if v > 1e12:
            v /= 1000
        return datetime.fromtimestamp(v, tz=timezone.utc)
    s = str(v).strip()
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc) \
            if re.search(r"[+-]\d\d:?\d\d$|Z$", s) else datetime.fromisoformat(s).replace(tzinfo=BST).astimezone(timezone.utc)
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).astimezone(timezone.utc)
    except Exception:
        return None


def tokens(title):
    words = re.findall(r"[\u0980-\u09FFA-Za-z0-9]+", title.lower())
    return {w for w in words if w not in STOP and len(w) > 1}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def category(it):
    if is_foreign(it):
        return "আন্তর্জাতিক"
    text = (it["title"] + " ").lower()
    for name, keys in CATS:
        if any(k in text for k in keys):
            return name
    if it["region"] and it["region"].lower() not in ("bangladesh", "bd", "বাংলাদেশ", "national"):
        return "আন্তর্জাতিক"
    return DEFAULT_CAT


def cluster(items):
    groups = []
    for it in items:
        it["tok"] = tokens(it["title"])
        best, best_s = None, 0.0
        for g in groups:
            s = jaccard(it["tok"], g["tok"])
            if s > best_s:
                best, best_s = g, s
        if best is not None and best_s >= SIM:
            best["items"].append(it)
            best["tok"] |= it["tok"]
        else:
            groups.append({"items": [it], "tok": set(it["tok"])})
    return groups


def main():
    items = load_items(SRC)
    now = datetime.now(timezone.utc)
    recent_all = [i for i in items if i["when"] is None or now - i["when"] <= timedelta(days=OWN_DAYS if i["own"] else 0, hours=0 if i["own"] else HOURS)]
    own = sorted([i for i in recent_all if i["own"]], key=lambda i: i["when"] or now, reverse=True)
    recent = [i for i in recent_all if not i["own"]]
    groups = cluster(recent)
    by_cat = {c: [] for c in ORDER}
    for g in groups:
        outlets = sorted({i["outlet"] for i in g["items"]})
        g["outlets"] = outlets
        g["n"] = len(outlets)
        g["cat"] = category(g["items"][0])
        by_cat.setdefault(g["cat"], []).append(g)

    stamp = datetime.now(BST).strftime("%Y-%m-%d %H:%M")
    lines = [f"# The Inside - খসড়া তালিকা ({stamp} BST)", "",
             "এটি যাচাই নয়, বাছাই। ✓ বা ⚠ চিহ্ন শুধু বলে কয়টি পত্রিকা একই ঘটনা ছেপেছে।",
             "চূড়ান্ত যাচাই (মূল সূত্র মিলানো) Claude ও সম্পাদকের কাজ, তার আগে কিছু প্রকাশ করা যাবে না।", "",
             f"মোট ঘটনা: {len(groups)} | যাচাই-যোগ্য (২+ সূত্র): {sum(1 for g in groups if g['n'] >= 2)}", ""]
    for cat in ORDER + [c for c in by_cat if c not in ORDER]:
        gs = sorted(by_cat.get(cat, []), key=lambda g: (-g["n"], g["items"][0]["title"]))
        if not gs:
            continue
        lines += [f"## {cat} ({len(gs)})", ""]
        for g in gs:
            mark = "✓ একাধিক সূত্র" if g["n"] >= 2 else "⚠ একক সূত্র, যাচাই জরুরি"
            lines.append(f"- **{g['items'][0]['title']}**")
            lines.append(f"  - অবস্থা: {mark} ({g['n']}টি পত্রিকা)")
            for it in g["items"][:6]:
                lines.append(f"  - {it['outlet']}: {it['link']}")
            lines.append("")
    if own:
        lines += [f"## আমাদের নিজস্ব প্রকাশনা ({len(own)}), যাচাইয়ের গণনার বাইরে", ""]
        for it in own[:20]:
            d = it["when"].astimezone(BST).strftime("%d %b") if it["when"] else ""
            lines.append(f"- {it['title']} ({d})")
            lines.append(f"  - {it['link']}")
        lines.append("")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    text = "\n".join(lines)
    (OUT_DIR / "latest.md").write_text(text, encoding="utf-8")
    (OUT_DIR / f"{datetime.now(BST).strftime('%Y-%m-%d')}.md").write_text(text, encoding="utf-8")
    print(f"ok: {len(items)} items, {len(recent)} recent, {len(groups)} stories, {len(own)} own")


if __name__ == "__main__":
    main()
