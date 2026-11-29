"""開発元の公式のお知らせ（Steamのニュース）から、日本語の追加・予定の記載を見つける。

Steamの対応言語の欄に日本語がなくても、ゲームの中では日本語（ベータ・一部）を選べることがある。
その手がかりとして、開発元が Steam に出したお知らせ（steam_community_announcements）だけを読む。
判定は控えめにし、ページには根拠のお知らせへのリンクを必ず添える。
"""
import datetime
import json
import re
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; mouhitori-studio data bot)"}
JST = datetime.timezone(datetime.timedelta(hours=9))

BREAK = re.compile(r"\[/?(?:\*|p|br|list|olist|h1|h2|h3|hr|li|ul|ol)\]|<br\s*/?>|</?(?:p|li|ul|ol|h1|h2|h3)>|\n", re.I)
TAG = re.compile(r"\[/?[a-zA-Z0-9_*]+(?:=[^\]]*)?\]|\{STEAM_CLAN_IMAGE\}\S*|<[^>]+>")
JA = re.compile(r"\bJapanese\b|日本語", re.I)
LANGWORD = re.compile(r"languag|locali[sz]|translat|subtitle|\btext\b|\binterface\b|\bUI\b|\bbeta\b|言語|翻訳|字幕", re.I)
TITLE_LANGWORD = re.compile(r"languag|locali[sz]|translat|subtitle|言語|翻訳|字幕", re.I)
# 文字の表示・入力・OSの設定の話は、日本語への翻訳ではないので除く
CHARSET = re.compile(r"characters?\b|non-unicode|system locale|\blocale\b|nicknames?|usernames?|player names?|\bchat\b|\bIME\b|keyboard|\binput\b|文字化け", re.I)
# 日本語の「声」や題材の話は、文字の日本語対応ではないので除く
NOISE_AFTER = re.compile(
    r"^\W{0,3}(voice|voices|voiced|voice[- ]?over|dub|dubbing|audio|spotter|pack|packs|dlc|unit|units|campaign|track|tracks|"
    r"city|cities|car|cars|map|maps|culture|cultural|mythology|art|artist|word|term|trade|fans?|players?|community|"
    r"servers?|yen|style|styled|theme|themed|setting|garden|castle|food|cuisine|names?|guide|wiki|fonts?|keyboard|ime|"
    r"input|version of|release of|publisher|partner|studio|developer|government|army|navy|forces|empire|history|"
    r"anime|manga|rpgs?|idea|concept|aesthetic|inspired|tradition|countryside|railways?|license|plates?|"
    r"challenge|programme|program|emblematic|reisen|lancer|samurai|lighthouse|ground|anti-air|hands)\b", re.I)
NOISE_BEFORE = re.compile(r"(\bthe|\bby|\bwith|\bin|\bof|\bto|\bfor)\s+(a\s+)?$", re.I)
OTHER_PLATFORM = re.compile(r"\b(switch|ps4|ps5|playstation|xbox|console|consoles|mobile|ios|android)\b", re.I)
VOICE_ONLY = re.compile(r"Japanese\s+(voices?|voice[- ]?over|audio|dub)", re.I)
MT = re.compile(r"machine[- ]translat", re.I)
NOT_YET = re.compile(r"not (yet )?(officially )?supported|not available yet|isn't available|is not available", re.I)
ADDED = re.compile(
    r"(\badded\b|\badding\b|\bnow (supports?|includes?|available|in)\b|\bintroduc\w*|\bimplemented\b|\bis live\b|"
    r"\bavailable\b|\bpartial support\b|\bbeta (translations?|locali[sz]ations?|versions?)\b|追加|対応しました|実装)", re.I)
# 「直した・更新した」は、日本語がすでにあることの弱い手がかり
ADDED_WEAK = re.compile(r"(\bupdated\b|\bimproved\b|\bfixed\b|\brefined\b|\bcorrect(ly|ed)\b|\bno longer\b)", re.I)
PLANNED = re.compile(
    r"(\bplan(s|ned|ning)?\b|\bwill (add|offer|support|include|be (adding|added|available|localized|translated))\b|"
    r"\bcoming\b|\bupcoming\b|\bfuture\b|\blater\b|\bworking on\b|\bcurrently translating\b|\bin progress\b|"
    r"\broadmap\b|\blooking into\b|\bconsidering\b|\bwill be localized\b|\bconfirmed\b|\bwill come\b|"
    r"\bthroughout the early access\b|予定)", re.I)
FONT = re.compile(r"\bfonts?\b|フォント", re.I)
PLANNED_MAX_DAYS = 540  # 古い「予定」は当てにならないので、1年半より前のものは使わない


def clean(s):
    # 箇条書き・段落・改行は文の区切りとして扱う（別の項目の言葉で誤って判定しない）
    s = BREAK.sub(" . ", s or "")
    return re.sub(r"\s+", " ", TAG.sub(" ", s)).strip()


SPLIT = re.compile(r"\s\.\s|(?<=[.!?。])\s+")
SCORE = {"added": 4, "added_weak": 3, "mt": 2, "planned": 1}


def classify(title, contents):
    """お知らせ1件から (区分, 根拠の抜き書き) を返す。区分は added・added_weak・mt・planned・None。"""
    segs = [x.strip() for x in SPLIT.split(clean(title) + " . " + clean(contents)) if x and x.strip(" .")]
    ttl = clean(title)
    best = None
    for i, seg in enumerate(segs):
        for m in JA.finditer(seg):
            if NOISE_AFTER.search(seg[m.end():m.end() + 40]):
                continue
            sent = seg
            if len(seg.split()) <= 4:  # 箇条書きの1項目（言語名だけ）なら、直前の見出しの文を足して読む
                j = i - 1
                while j >= 0 and len(segs[j].split()) <= 4 and i - j <= 14:
                    j -= 1
                if j >= 0:
                    sent = segs[j] + " : " + seg
            if not LANGWORD.search(sent) and not TITLE_LANGWORD.search(ttl):
                continue
            if CHARSET.search(sent):
                continue
            tail = seg[m.start():m.end() + 25]
            if VOICE_ONLY.search(tail) and not re.search(r"text|subtitle|interface|\bUI\b|translation|locali", sent, re.I):
                continue
            if OTHER_PLATFORM.search(sent) or FONT.search(sent):
                continue
            if MT.search(sent):
                st = "mt"
            elif PLANNED.search(sent) and not re.search(r"\b(have|has) been added\b|\bwe'?ve added\b|\bnow available\b", sent, re.I):
                st = "planned"
            elif ADDED.search(sent) and not NOT_YET.search(sent):
                st = "added"
            elif ADDED_WEAK.search(sent) and not NOT_YET.search(sent):
                st = "added_weak"
            else:
                continue
            if best is None or SCORE[st] > SCORE[best[0]]:
                # 根拠は、日本語に触れた部分を中心に260字まで残す（長い段落の先頭だけを残すと、根拠が読めない）
                mm = JA.search(sent)
                lo = max(0, mm.start() - 110) if mm else 0
                if lo > 0:  # 単語の途中から始めない
                    sp = sent.find(" ", lo)
                    lo = sp + 1 if 0 <= sp < mm.start() else lo
                best = (st, ("…" if lo > 0 else "") + sent[lo:lo + 260])
    return best if best else (None, None)


def check_app(appid, count=100, get=None):
    url = ("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=%d&count=%d&maxlength=0"
           "&feeds=steam_community_announcements&format=json" % (appid, count))
    raw = get(url) if get else urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "replace")
    items = json.loads(raw).get("appnews", {}).get("newsitems", [])
    found = None
    now = time.time()
    for it in items:  # 新しい順
        st, quote = classify(it.get("title", ""), it.get("contents", ""))
        if not st:
            continue
        if st == "planned" and now - it.get("date", 0) > PLANNED_MAX_DAYS * 86400:
            continue
        cand = {"st": "added" if st == "added_weak" else st, "strong": st != "added_weak",
                "dt": datetime.datetime.fromtimestamp(it["date"], JST).strftime("%Y-%m-%d"),
                "t": clean(it.get("title", ""))[:120], "u": it.get("url", ""), "q": quote}
        if found is None or SCORE[st] > found[0]:
            found = (SCORE[st], cand)
        if st == "added":  # はっきり「追加した」と書いたお知らせが見つかれば十分
            break
    return found[1] if found else None


def update(cache, appids, today, full_after_days=7, sleep=0.25, get=None, log=print):
    """cache: {appid(str): {...,"checked":日付,"full":日付}}。7日ごとに100件、それ以外は新しい20件だけ読む。"""
    for a in appids:
        k = str(a)
        c = cache.get(k) or {}
        full = c.get("full")
        need_full = not full or (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(full)).days >= full_after_days
        try:
            hit = check_app(int(a), count=100 if need_full else 20, get=get)
        except Exception as e:  # 1本の失敗で全体を止めない
            log("news", a, "error", e)
            continue
        rec = {k2: v for k2, v in c.items() if k2 in ("st", "strong", "dt", "t", "u", "q")}
        if hit:
            old = {"added": 3, "mt": 2, "planned": 1}.get(rec.get("st"), 0) + (0.5 if rec.get("strong") else 0)
            new = {"added": 3, "mt": 2, "planned": 1}[hit["st"]] + (0.5 if hit.get("strong") else 0)
            if new >= old:
                rec = hit
        elif need_full:
            rec = {}  # 100件を読み直して何もなければ消す（お知らせが消えた・判定を直した場合）
        rec["checked"] = today
        rec["full"] = today if need_full else full
        cache[k] = rec
        time.sleep(sleep)
    return cache
