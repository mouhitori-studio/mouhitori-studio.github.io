"""data/ の記録から公開ページを作り直す（日本語で遊びたい会の投票ページ、ゲームごとのページ、sitemap.xml）。"""
import datetime
import html
import json
import os
import re
import shutil
import urllib.parse

BASE = os.path.join(os.path.dirname(__file__), "..")
SITE_URL = "https://mouhitori-studio.github.io"
JST = datetime.timezone(datetime.timedelta(hours=9))
FORM = "https://docs.google.com/forms/d/e/1FAIpQLSdVfo50_g-wZVbEY-q6MJTNyOYgVs6_blBdVcq5OXx5IQje9Q/viewform?usp=pp_url"
# 経路の欄：ゲームごとのページからの投票は「ウェブサイト（ゲームのページ）」として数え、一覧のページ（ウェブサイト）と分ける
FORM_SRC = "&entry.1040058865=__other_option__&entry.1040058865.other_option_response=" + urllib.parse.quote("ウェブサイト（ゲームのページ）")
PAGE_MIN_JA_REVIEWS = 200  # ゲームごとのページを作る目安（日本語レビュー200件以上か、開発元のお知らせに日本語の記載があるもの）

BADGE = {
    "added": ("yes", "開発元が日本語の追加を告知"),
    "added_w": ("maybe", "開発元のお知らせに日本語の記載"),
    "mt": ("yes", "機械翻訳の日本語あり（開発元のお知らせ）"),
    "planned": ("plan", "開発元が日本語対応の予定を告知"),
    "none": ("no", "公式の日本語は見つかっていません"),
    "done": ("yes", "Steamの対応言語に日本語が加わりました"),
}


def load(path, default):
    p = os.path.join(BASE, path)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def jp_date(s):
    try:
        d = datetime.date.fromisoformat(s[:10])
        return f"{d.year}年{d.month}月{d.day}日"
    except (TypeError, ValueError):
        return s or ""


def vote_url(name, url):
    return FORM + "&entry.848559723=" + urllib.parse.quote(name) + "&entry.2098982539=" + urllib.parse.quote(url) + FORM_SRC


def status_of(g):
    k = g.get("k")
    if not k:
        return "none"
    if k == "added" and not g.get("ks"):
        return "added_w"
    return k if k in BADGE else "none"


JA_WORD = re.compile(r"Japanese|日本語", re.I)


def quote_window(q, width=200):
    """お知らせの抜き書きから、日本語に触れた部分だけを短く切り出す。見つからなければ空。"""
    q = re.sub(r"\s+", " ", (q or "").replace(" . ", " ")).strip(" :.")
    m = JA_WORD.search(q)
    if not m:
        return ""
    if len(q) <= width:
        return q
    start = max(0, m.start() - width // 2)
    end = min(len(q), start + width)
    start = max(0, end - width)
    s = q[start:end]
    if start > 0:
        s = "…" + s[s.find(" ") + 1:] if " " in s[:30] else "…" + s
    if end < len(q):
        s = (s[:s.rfind(" ")] if " " in s[-30:] else s) + "…"
    return s


def game_page(g, ctx):
    """1本のゲームのページ（HTML）を作る。g は投票ページのデータと同じ形に、いくつかの項目を足したもの。"""
    st = g.get("state") or status_of(g)
    badge_class, badge = BADGE[st]
    name, d = g["n"], jp_date(g.get("kd", ""))
    fetched = ctx["fetched_ja"]
    if st in ("added", "added_w", "mt", "done"):
        h1 = f"{name}は日本語で遊べる？"
    else:
        h1 = f"{name}の日本語対応は？"
    if st == "added":
        answer = (f"{name}は、Steamの対応言語の欄に日本語がありませんが、開発元は{d}のお知らせで日本語の追加を告知しています"
                  "（ベータ版や一部の翻訳のこともあります）。ゲームの中の言語の設定で、日本語を選べる可能性があります。")
    elif st == "added_w":
        answer = (f"{name}は、Steamの対応言語の欄に日本語がありませんが、開発元の{d}のお知らせに日本語についての記載があり、"
                  "ゲームの中に日本語がある可能性があります。")
    elif st == "mt":
        answer = f"{name}は、Steamの対応言語の欄に日本語がありませんが、開発元は{d}のお知らせで、機械翻訳の日本語を告知しています。"
    elif st == "planned":
        answer = f"{name}は、いまはSteamの対応言語の欄に日本語がありません。開発元は{d}のお知らせで、日本語対応の予定を告知しています。"
    elif st == "done":
        answer = f"{name}は、{jp_date(g.get('done', ''))}にSteamの対応言語へ日本語が加わりました（このページの毎日の記録で確認）。"
    else:
        answer = (f"{name}は、Steamの対応言語の欄に日本語がありません（{fetched}時点）。"
                  "開発元がSteamに出したお知らせにも、日本語の追加や予定の記載は見つかっていません。")
    if g.get("stale"):
        answer += f"（Steamの売れ筋上位2,000本から外れたため、{jp_date(g['stale'])}より後は更新していません）"

    rows = []
    if st == "done":
        rows.append(("Steamの対応言語の欄", "日本語あり", f"{jp_date(g.get('done', ''))}に確認"))
    else:
        rows.append(("Steamの対応言語の欄", "日本語なし", "ストアの対応言語の一覧に、日本語が載っていません"))
    if g.get("k") and g.get("ku"):
        rows.append(("開発元のお知らせ", f'{esc(badge if st != "done" else BADGE[status_of(g)][1])}（{esc(d)}）',
                     f'<a href="{esc(g["ku"])}">お知らせの原文を読む（英語）</a>', True))
    elif st != "done":
        rows.append(("開発元のお知らせ", "日本語の追加・予定の記載は見つかっていません",
                     f'<a href="https://store.steampowered.com/news/app/{g["a"]}/">お知らせの一覧を見る</a>', True))
    if (g.get("j") or 0) >= 200:
        rows.append(("日本語で書かれたレビュー", f'{g["j"]:,}件', f'好評 {g["jp"]}%' if g.get("jp") is not None else ""))
    else:
        rows.append(("日本語で書かれたレビュー", "200件未満", "Steamは200件以上のときだけ件数を公開しています"))
    if g.get("r"):
        rows.append(("売れ筋の順位", f'{g["r"]}位', "Steamの世界の売れ筋上位2,000本の中"))
    if g.get("p"):
        rows.append(("価格", g["p"], "日本のストア・取得時"))
    if g.get("d"):
        rows.append(("開発", g["d"], ""))
    if g.get("e"):
        rows.append(("早期アクセス", "早期アクセス中", "正式版の前の段階です"))
    facts = []
    for r in rows:
        label, value, small = r[0], r[1], r[2]
        raw = len(r) > 3 and r[3]
        v = value if raw else esc(value)
        sm = small if raw else esc(small)
        facts.append(f'      <div><dt>{esc(label)}</dt><dd>{v}{" <small>" + sm + "</small>" if sm else ""}</dd></div>')

    quote = ""
    qt = quote_window(g.get("kq", ""))
    if qt and g.get("ku") and st != "none":
        quote = (f'    <h2 style="margin-top:22px">開発元のお知らせより（原文）</h2>\n'
                 f'    <blockquote class="quote" lang="en"><p>{esc(qt)}</p>'
                 f'<footer>{esc(jp_date(g.get("kd", "")))}のお知らせ「{esc(g.get("kt", ""))}」から。'
                 f'<a href="{esc(g["ku"])}">原文</a></footer></blockquote>')

    if st in ("added", "added_w", "mt"):
        vtitle = "正式な日本語版を望む声も集めています"
        vnote = ("ベータ版・一部の翻訳・機械翻訳のままのゲームもあります。正式な日本語や訳の改善を望む声を1分のフォームで集め、"
                 "ゲームごとに人数と合計額をまとめて開発者に届けます（いまはお金を集めていません）。")
    elif st == "done":
        vtitle = "ほかのゲームにも投票できます"
        vnote = "日本語がない人気ゲームの一覧から、日本語で遊びたいゲームに投票できます（いまはお金を集めていません）。"
    else:
        vtitle = "日本語版がほしい人は投票を"
        vnote = ("遊びたいゲームと「日本語版にいくらなら払うか」を1分のフォームで集め、"
                 "ゲームごとに人数と合計額をまとめて開発者に届けます（いまはお金を集めていません）。")
    vbtn = "日本語版がほしい（1分で投票）" if st != "done" else "一覧を見る"
    vurl = vote_url(name, g["u"]) if st != "done" else "../../"

    others = []
    for o in ctx["others"](g):
        ost = o.get("state") or status_of(o)
        meta = BADGE[ost][1] if ost != "none" else (f'日本語レビュー {o["j"]:,}件' if (o.get("j") or 0) >= 200 else "日本語なし")
        others.append(f'      <li><a href="../{o["a"]}/"><span class="t">{esc(o["n"])}</span><span class="m">{esc(meta)}</span></a></li>')

    desc = re.sub(r"（ベータ版.*?）", "", answer)
    desc = desc if len(desc) <= 120 else desc[:118] + "…"
    rep = {
        "__TITLE__": esc(h1 + " 公式の日本語対応の状況"), "__DESC__": esc(desc),
        "__CANONICAL__": f'{SITE_URL}/asobitai/game/{g["a"]}/', "__H1__": esc(h1),
        "__BADGECLASS__": badge_class, "__BADGE__": esc(badge), "__ANSWER__": esc(answer),
        "__FETCHED__": esc(fetched), "__FACTS__": "\n".join(facts), "__QUOTE__": quote,
        "__VOTETITLE__": esc(vtitle), "__VOTENOTE__": esc(vnote), "__VOTE__": esc(vurl), "__VOTEBTN__": esc(vbtn),
        "__STEAM__": esc(g["u"]), "__OTHERS__": "\n".join(others), "__NOJA__": str(ctx["noja"]),
    }
    out = ctx["template"]
    for k, v in rep.items():
        out = out.replace(k, v)
    return out


def main():
    now = datetime.datetime.now(JST)
    today = now.date().isoformat()
    latest = load("data/steam_latest.json", {"rows": [], "fetched_at": ""})
    added = load("data/ja_added.json", [])
    news = load("data/ja_news.json", {})
    registry = load("data/game_pages.json", {})  # 一度ページを作ったゲーム（URLを変えないための台帳）
    rows = [r for r in latest["rows"] if r.get("sold_in_jp") and not r.get("has_ja")]
    games = []
    for r in rows:
        g = {"a": r["appid"], "n": r["name"], "u": r["url"], "r": r["rank"], "p": r.get("price", ""), "e": r.get("early_access", False),
             "j": r.get("ja_reviews") or 0, "jp": r.get("ja_positive"), "d": r.get("developer", "")}
        k = news.get(str(r["appid"])) or {}
        if k.get("st") and k.get("u", "").startswith("https://"):
            # 開発元のお知らせの根拠（区分・はっきり書かれているか・日付・リンク）
            g.update({"k": k["st"], "ks": bool(k.get("strong", True)), "kd": k.get("dt", ""), "ku": k["u"]})
        games.append(g)
    news_ja = sum(1 for g in games if g.get("k") in ("added", "mt"))
    news_plan = sum(1 for g in games if g.get("k") == "planned")
    with_rev = sum(1 for g in games if g["j"] >= 200)
    fetched = latest.get("fetched_at", "")
    try:
        d = datetime.datetime.strptime(fetched, "%Y-%m-%d %H:%M")
        fetched_ja = f"{d.year}年{d.month}月{d.day}日"
    except ValueError:
        fetched_ja = fetched

    # ゲームごとのページ：日本語レビュー200件以上か、開発元のお知らせに日本語の記載がある本。一度作ったページは消さない
    by_id = {g["a"]: g for g in games}
    eligible = {g["a"] for g in games if g["j"] >= PAGE_MIN_JA_REVIEWS or g.get("k")}
    eligible |= {int(a) for a in registry if int(a) in by_id}
    all_rows = {r["appid"]: r for r in latest["rows"]}
    added_by_id = {x["appid"]: x for x in added}
    pages = {}
    for a in sorted(eligible):
        g = dict(by_id[a])
        k = news.get(str(a)) or {}
        if g.get("k"):
            g.update({"kq": k.get("q", ""), "kt": k.get("t", "")})
        pages[a] = g
    for a_str, rec in registry.items():
        a = int(a_str)
        if a in pages:
            continue
        snap = dict(rec.get("g") or {})
        if not snap:
            continue
        if a in added_by_id and a in all_rows:  # 日本語に対応した
            snap.update({"state": "done", "done": added_by_id[a]["date"]})
        else:  # 売れ筋2,000本から外れた：最後の状態のまま残す
            snap["stale"] = rec.get("last", "")
        pages[a] = snap
    for a, g in pages.items():
        if not g.get("stale") and g.get("state") != "done":
            registry[str(a)] = {"first": (registry.get(str(a)) or {}).get("first", today), "last": today, "g": g}
        elif g.get("state") == "done":
            registry[str(a)]["done"] = g["done"]

    page_list = sorted(pages.values(), key=lambda x: (-(x.get("j") or 0), x.get("r") or 9999))

    def others(g, n=8):
        st = g.get("state") or status_of(g)
        same = [o for o in page_list if o["a"] != g["a"] and st != "none" and (o.get("state") or status_of(o)) != "none"]
        rest = [o for o in page_list if o["a"] != g["a"] and o not in same]
        return (same[:4] + rest)[:n]

    tpl = open(os.path.join(BASE, "templates", "asobitai_game.html"), encoding="utf-8").read()
    ctx = {"fetched_ja": fetched_ja, "template": tpl, "others": others, "noja": len(games)}
    game_root = os.path.join(BASE, "asobitai", "game")
    os.makedirs(game_root, exist_ok=True)
    for a, g in pages.items():
        os.makedirs(os.path.join(game_root, str(a)), exist_ok=True)
        open(os.path.join(game_root, str(a), "index.html"), "w", encoding="utf-8").write(game_page(g, ctx))
    for name in os.listdir(game_root):  # 台帳にない古いフォルダだけを片づける（台帳にあるページは消さない）
        if name.isdigit() and int(name) not in pages:
            shutil.rmtree(os.path.join(game_root, name))
    json.dump(registry, open(os.path.join(BASE, "data", "game_pages.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    for g in games:
        if g["a"] in pages:
            g["pg"] = 1
    first_day = min([f[:-5] for f in os.listdir(os.path.join(BASE, "data", "history")) if f.endswith(".json")] or [fetched[:10]])
    data = {"g": games, "f": first_day,
            "a": [{"name": x["name"], "url": x["url"], "date": x["date"], "jr": x.get("ja_reviews_before"),
                   "pg": 1 if x["appid"] in pages else 0, "id": x["appid"]} for x in added]}
    links = []
    for g in page_list:
        st = g.get("state") or status_of(g)
        meta = BADGE[st][1] if st != "none" else f'日本語レビュー {g["j"]:,}件'
        links.append(f'      <li><a href="game/{g["a"]}/">{esc(g["n"])}</a><span class="m">{esc(meta)}</span></li>')
    page_html = open(os.path.join(BASE, "templates", "asobitai.html"), encoding="utf-8").read()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page_html = (page_html.replace("__NOJA__", str(len(games))).replace("__WITHREV__", str(with_rev))
                 .replace("__NEWSJA__", str(news_ja)).replace("__NEWSPLAN__", str(news_plan))
                 .replace("__PAGES__", str(len(page_list))).replace("__GAMELINKS__", "\n".join(links))
                 .replace("__FETCHED__", fetched_ja).replace("__DATA__", payload))
    os.makedirs(os.path.join(BASE, "asobitai"), exist_ok=True)
    open(os.path.join(BASE, "asobitai", "index.html"), "w", encoding="utf-8").write(page_html)

    urls = ["/", "/asobitai/", "/log/"] + [f"/asobitai/game/{a}/" for a in sorted(pages)]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"  <url><loc>{SITE_URL}{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    open(os.path.join(BASE, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(sm) + "\n")
    print(f"built: no_ja={len(games)} with_rev={with_rev} added={len(added)} news_ja={news_ja} news_plan={news_plan} game_pages={len(pages)}")


if __name__ == "__main__":
    main()
