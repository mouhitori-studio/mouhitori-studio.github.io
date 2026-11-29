"""data/ の記録から公開ページを作り直す（日本語で遊びたい会の投票ページと sitemap.xml）。"""
import datetime
import json
import os

BASE = os.path.join(os.path.dirname(__file__), "..")
SITE_URL = "https://mouhitori-studio.github.io"


def load(path, default):
    p = os.path.join(BASE, path)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def main():
    latest = load("data/steam_latest.json", {"rows": [], "fetched_at": ""})
    added = load("data/ja_added.json", [])
    rows = [r for r in latest["rows"] if r.get("sold_in_jp") and not r.get("has_ja")]
    games = [{"n": r["name"], "u": r["url"], "r": r["rank"], "p": r.get("price", ""), "e": r.get("early_access", False),
              "j": r.get("ja_reviews") or 0, "jp": r.get("ja_positive"), "d": r.get("developer", "")} for r in rows]
    with_rev = sum(1 for g in games if g["j"] >= 200)
    fetched = latest.get("fetched_at", "")
    try:
        d = datetime.datetime.strptime(fetched, "%Y-%m-%d %H:%M")
        fetched_ja = f"{d.year}年{d.month}月{d.day}日"
    except ValueError:
        fetched_ja = fetched
    first_day = min([f[:-5] for f in os.listdir(os.path.join(BASE, "data", "history")) if f.endswith(".json")] or [fetched[:10]])
    data = {"g": games, "f": first_day,
            "a": [{"name": x["name"], "url": x["url"], "date": x["date"], "jr": x.get("ja_reviews_before")} for x in added]}
    html = open(os.path.join(BASE, "templates", "asobitai.html"), encoding="utf-8").read()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (html.replace("__NOJA__", str(len(games))).replace("__WITHREV__", str(with_rev))
                .replace("__FETCHED__", fetched_ja).replace("__DATA__", payload))
    os.makedirs(os.path.join(BASE, "asobitai"), exist_ok=True)
    open(os.path.join(BASE, "asobitai", "index.html"), "w", encoding="utf-8").write(html)

    today = datetime.date.today().isoformat()
    urls = ["/", "/asobitai/", "/log/"]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"  <url><loc>{SITE_URL}{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    open(os.path.join(BASE, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(sm) + "\n")
    print(f"built: no_ja={len(games)} with_rev={with_rev} added={len(added)}")


if __name__ == "__main__":
    main()
