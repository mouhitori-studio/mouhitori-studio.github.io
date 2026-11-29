"""Steamの公開ストア情報から、売れ筋上位2,000本の日本語対応と日本語レビュー数を毎日記録する。

出力:
  data/steam_latest.json   最新の一覧（ページの元データ）
  data/history/YYYY-MM-DD.json  日ごとの記録（順位・日本語対応・レビュー数だけ）
  data/ja_added.json       前回は日本語なし → 今回は日本語ありになったゲームの記録（積み上げ）
  data/ja_news.json        対応言語の欄に日本語がないゲームのうち、開発元のお知らせに日本語の追加・予定の記載があるもの
公開されているストアのデータだけを使い、個人の情報は扱わない。
"""
import datetime
import json
import os
import re
import time
import urllib.parse
import urllib.request

import ja_news

UA = {"User-Agent": "Mozilla/5.0 (compatible; mouhitori-studio data bot)"}
ROOT = os.path.join(os.path.dirname(__file__), "..", "data")
JST = datetime.timezone(datetime.timedelta(hours=9))


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def top_sellers(pages=20):
    apps, seen = [], set()
    for p in range(pages):
        url = ("https://store.steampowered.com/search/results/?filter=globaltopsellers&json=1"
               f"&count=100&start={p * 100}&cc=jp&l=japanese")
        for attempt in range(3):
            try:
                items = json.loads(get(url)).get("items", [])
                break
            except Exception as e:  # 一時的な失敗は少し待って繰り返す
                print("page", p, "retry", attempt, e)
                time.sleep(5)
        else:
            items = []
        for rank, it in enumerate(items, start=p * 100 + 1):
            m = re.search(r"/apps/(\d+)/", it.get("logo", ""))
            if not m:
                continue
            appid = int(m.group(1))
            if appid in seen:
                continue
            seen.add(appid)
            apps.append({"appid": appid, "rank": rank, "name": it.get("name", "")})
        time.sleep(1)
    return apps


def details(appids):
    out = {}
    for i in range(0, len(appids), 50):
        chunk = appids[i:i + 50]
        payload = {"ids": [{"appid": a} for a in chunk],
                   "context": {"language": "japanese", "country_code": "JP"},
                   "data_request": {"include_reviews": True, "include_supported_languages": True,
                                    "include_basic_info": True}}
        url = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?" + urllib.parse.urlencode(
            {"input_json": json.dumps(payload)})
        for attempt in range(3):
            try:
                items = json.loads(get(url)).get("response", {}).get("store_items", [])
                break
            except Exception as e:
                print("details retry", attempt, e)
                time.sleep(5)
        else:
            items = []
        for it in items:
            out[it.get("appid") or it.get("id")] = it
        time.sleep(1)
    return out


def main():
    os.makedirs(os.path.join(ROOT, "history"), exist_ok=True)
    now = datetime.datetime.now(JST)
    apps = top_sellers()
    if len(apps) < 1000:
        raise SystemExit(f"top sellers too few ({len(apps)}); keep yesterday's data")
    det = details([a["appid"] for a in apps])
    rows = []
    for a in apps:
        it = det.get(a["appid"])
        if not it or it.get("success") != 1 or not it.get("visible", True) or it.get("type", 0) != 0:
            continue
        langs = it.get("supported_languages") or []
        purch = it.get("best_purchase_option") or {}
        rev = it.get("reviews") or {}
        ja = rev.get("summary_language_specific") or {}
        allr = rev.get("summary_filtered") or {}
        rows.append({
            "appid": a["appid"], "rank": a["rank"], "name": it.get("name") or a["name"],
            "has_ja": any(l.get("elanguage") == 10 and l.get("supported") for l in langs),
            "sold_in_jp": bool(purch) or bool(it.get("is_free")),
            "price": purch.get("formatted_final_price", "無料" if it.get("is_free") else ""),
            "early_access": bool(it.get("is_early_access")),
            "ja_reviews": ja.get("review_count"), "ja_positive": ja.get("percent_positive"),
            "all_reviews": allr.get("review_count"),
            "url": "https://store.steampowered.com/" + (it.get("store_url_path") or f"app/{a['appid']}"),
            "developer": ((it.get("basic_info") or {}).get("developers") or [{}])[0].get("name", ""),
        })

    latest_path = os.path.join(ROOT, "steam_latest.json")
    prev = {}
    if os.path.exists(latest_path):
        prev = {r["appid"]: r for r in json.load(open(latest_path, encoding="utf-8")).get("rows", [])}

    added_path = os.path.join(ROOT, "ja_added.json")
    added = json.load(open(added_path, encoding="utf-8")) if os.path.exists(added_path) else []
    known = {x["appid"] for x in added}
    for r in rows:
        p = prev.get(r["appid"])
        if p and not p.get("has_ja") and r["has_ja"] and r["appid"] not in known:
            added.append({"appid": r["appid"], "name": r["name"], "url": r["url"],
                          "date": now.strftime("%Y-%m-%d"), "ja_reviews_before": p.get("ja_reviews")})

    # 開発元のお知らせ（Steamのニュース）で、日本語の追加・予定の記載を確かめる
    news_path = os.path.join(ROOT, "ja_news.json")
    news = json.load(open(news_path, encoding="utf-8")) if os.path.exists(news_path) else {}
    targets = [r["appid"] for r in rows if r["sold_in_jp"] and not r["has_ja"]]
    try:
        news = ja_news.update(news, targets, now.strftime("%Y-%m-%d"), get=get)
    except Exception as e:  # お知らせの確認に失敗しても、毎日の記録は止めない
        print("ja_news skipped:", e)
    keep = {str(a) for a in targets}
    news = {k: v for k, v in news.items() if k in keep}
    json.dump(news, open(news_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    json.dump({"fetched_at": now.strftime("%Y-%m-%d %H:%M"), "rows": rows},
              open(latest_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump(added, open(added_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    hist = [{"a": r["appid"], "r": r["rank"], "j": int(r["has_ja"]), "jr": r["ja_reviews"], "ar": r["all_reviews"]}
            for r in rows]
    json.dump(hist, open(os.path.join(ROOT, "history", now.strftime("%Y-%m-%d") + ".json"), "w"),
              separators=(",", ":"))
    no_ja = [r for r in rows if r["sold_in_jp"] and not r["has_ja"]]
    flagged = sum(1 for v in news.values() if v.get("st"))
    print(f"rows={len(rows)} no_ja={len(no_ja)} ja_added_total={len(added)} ja_news_flagged={flagged}")


if __name__ == "__main__":
    main()
