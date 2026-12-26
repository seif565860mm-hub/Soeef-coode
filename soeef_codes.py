"""Soeef Chat - أكواد هدايا اسبوعية (يشتغل على GitHub Actions مرة كل اسبوع).
- يسوي 30 كود لقب + 30 كود تأثير، كل كود يستخدمه اول لاعب فقط
- ينحفظ بالقاعدة فقط بصمة SHA-256 للكود (مو الكود نفسه) علمود ما يطلعونها من القاعدة
- الاكواد الحقيقية تنزل بقناة ديسكورد عن طريق Webhook
- ينظف الاكواد القديمة
سر مطلوب: DISCORD_WEBHOOK
"""
import hashlib
import json
import os
import secrets
import sys
import time
import urllib.request

DB = os.environ.get("SOEEF_DB", "https://soeef-hub-chet-default-rtdb.firebaseio.com/soeef_chat")
WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "").strip()
DRY = os.environ.get("DRY_RUN") == "1"

N_TITLES = int(os.environ.get("N_TITLES", "30"))
N_EFFECTS = int(os.environ.get("N_EFFECTS", "30"))
DAYS = int(os.environ.get("CODE_DAYS", "7"))
# الالقاب الي تنعطى (ماكو admin ولا vip: vip يفتح الموسيقى للكل)
TITLE_POOL = ["qadih", "fahl", "harbaka"]
TITLE_NAMES = {"qadih": "قادح", "fahl": "فحل", "harbaka": "حربكه"}
EFFECT_POOL = ["water", "ice", "bomb", "fire", "hole", "bolt",
               "ghost", "tornado", "diamond", "gold", "love", "skull"]
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # بدون حروف مشابهة


def http(url, method="GET", body=None, headers=None, timeout=20):
    h = {"User-Agent": "soeef-codes/1.0"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def new_code():
    # 12 حرف (3 مجاميع) علمود ما ينفع تخمينها من البصمة المخزنة
    parts = ["".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3)]
    return "XR9-" + "-".join(parts)


def sha(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def post_discord(content):
    if DRY or not WEBHOOK:
        print("[discord]", content)
        return
    body = {"content": content, "allowed_mentions": {"parse": []}}
    http(WEBHOOK, "POST", body)
    time.sleep(1.2)


def cleanup(now):
    try:
        raw = http(DB + "/codes.json")
        d = json.loads(raw) if raw and raw != "null" else {}
    except Exception:
        d = {}
    n = 0
    for k, v in (d or {}).items():
        if isinstance(v, dict) and float(v.get("exp", 0)) < now - 86400:
            if not DRY:
                http("%s/codes/%s.json" % (DB, k), "DELETE")
            n += 1
    return n


def main():
    now = int(time.time())
    exp = now + DAYS * 86400
    removed = cleanup(now)
    titles, effects = [], []
    used = set()

    def make(kind, pool, bucket):
        while True:
            c = new_code()
            if c not in used:
                used.add(c)
                break
        v = secrets.choice(pool)
        entry = {"k": kind, "v": v, "exp": exp, "ts": now}
        if not DRY:
            http("%s/codes/%s.json" % (DB, sha(c)), "PUT", entry)
        bucket.append(c)

    for _ in range(N_TITLES):
        make("t", TITLE_POOL, titles)
    for _ in range(N_EFFECTS):
        make("e", EFFECT_POOL, effects)

    end_ts = "<t:%d:F>" % exp  # وقت محلي لكل شخص بديسكورد
    post_discord(
        "**🎁 اكواد الهدايا الاسبوعية — XR9**\n"
        "اكتب بالشات داخل السكربت: `هدية <الكود>`\n"
        "كل كود يستخدمه **اول واحد** بس، والهدية عشوائية.\n"
        "تنتهي: %s" % end_ts)

    def send_list(title, codes):
        chunk = []
        size = 0
        head = "**%s**\n" % title
        for c in codes:
            line = "`%s`\n" % c
            if size + len(line) > 1500:
                post_discord(head + "".join(chunk))
                head, chunk, size = "", [], 0
            chunk.append(line)
            size += len(line)
        if chunk:
            post_discord(head + "".join(chunk))

    send_list("اكواد الالقاب (%d)" % len(titles), titles)
    send_list("اكواد التأثيرات (%d)" % len(effects), effects)
    print("done: %d titles, %d effects, cleaned %d old" % (len(titles), len(effects), removed))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("error:", e)
        sys.exit(1)
