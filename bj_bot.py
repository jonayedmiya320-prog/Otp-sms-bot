#!/usr/bin/env python3
"""
Blackjack বেসিক স্ট্র্যাটেজি — Telegram বট
(blackjack_basic_strategy.py একই ফোল্ডারে থাকতে হবে। কোনো pip প্যাকেজ লাগে না।)

চালানো:
  export BOT_TOKEN="BotFather-এর নতুন টোকেন"
  export ALLOWED_ID="আপনার Telegram user id"   # ঐচ্ছিক; দিলে শুধু আপনি ব্যবহার করতে পারবেন
  python bj_bot.py
"""
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request

import blackjack_basic_strategy as bj

TOKEN = os.environ.get("BOT_TOKEN", "8609593081:AAEHnIV9qvtZWNRKpK-57zVZHgD7owKQQ4A").strip()
ALLOWED = os.environ.get("ALLOWED_ID", "7318114944").strip()
if not TOKEN:
    sys.exit("BOT_TOKEN সেট করা নেই। যেমন: export BOT_TOKEN='123:ABC...'")

API = f"https://api.telegram.org/bot{TOKEN}/"
MAX_SIM = 300000
sim_lock = threading.Lock()

HELP = (
    "🃏 *Blackjack বেসিক স্ট্র্যাটেজি বট*\n\n"
    "/start চাপুন — বাটনে চেপে কার্ড বেছে নিন (টাইপ লাগবে না)।\n\n*অথবা লিখে জানতে:*\n"
    "`10 6 vs 7`  → আপনার কার্ড 10, 6; ডিলারের কার্ড 7\n"
    "`A 7 vs 9`  → Ace আর 7; ডিলারের 9\n"
    "`8 8 vs 10`  → জোড়া 8\n"
    "(Ace = `A`, রাজা/রানি/গোলাম = `K`/`Q`/`J` বা `10`)\n\n"
    "*সিমুলেশন:* `/sim` বা `/sim 100000`\n"
    "(সর্বোচ্চ 300000 হাত; দেখায় আসলে কত হারেন/জেতেন)\n\n"
    "⚠️ সঠিক বেসিক স্ট্র্যাটেজিতেও গড়ে হাউস প্রায় ০.৪–০.৫% এগিয়ে থাকে। "
    "এটা শেখার টুল, আয়ের উপায় নয়।"
)

ACTION = {
    "H": "👉 *HIT* — কার্ড নিন",
    "S": "✋ *STAND* — থামুন",
    "D": "💰 *DOUBLE* — বেট দ্বিগুণ করে ১টা কার্ড নিন (না পারলে HIT)",
    "P": "✂️ *SPLIT* — জোড়া ভাগ করুন",
}


def call(method, **params):
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(API + method, data=data)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def send(chat_id, text):
    try:
        call("sendMessage", chat_id=chat_id, text=text, parse_mode="Markdown")
    except Exception as e:
        print("send error:", e)


def advise_text(text):
    """'10 6 vs 7' → উত্তর টেক্সট; বুঝতে না পারলে None।"""
    t = text.lower().replace(",", " ").replace("/advise", " ")
    if "vs" not in t:
        return None
    left, right = t.split("vs", 1)
    try:
        cards = [bj.parse(x) for x in left.split()]
        up = bj.parse(right.split()[0])
    except Exception:
        return None
    if len(cards) < 2 or not all(2 <= c <= 11 for c in cards) or not (2 <= up <= 11):
        return None
    total, soft = bj.value(cards)
    if total > 21:
        return "💥 আপনি আগেই বাস্ট (21-এর বেশি)।"
    if total == 21 and len(cards) == 2:
        return "🎉 Blackjack! কিছু করার নেই, STAND।"
    act = decide_h17(cards, up)
    kind = "soft" if soft else "hard"
    return f"আপনার হাত: *{total}* ({kind}), ডিলার: *{up if up < 11 else 'A'}*\n{ACTION[act]}"



# ---------- H17 (ডিলার soft 17-এ hit করে) নিয়ম ----------
def decide_h17(cards, up):
    act = bj.decide(cards[:], up)
    if len(cards) == 2 and act in ("H", "S"):
        total, soft = bj.value(cards)
        if not soft and total == 11 and up == 11:
            return "D"
        if soft and total == 18 and up == 2:
            return "D"   # না পারলে Stand
        if soft and total == 19 and up == 6:
            return "D"   # না পারলে Stand
    return act

# ---------- বাটন ইন্টারফেস ----------
state = {}   # chat_id -> {"dealer": int|None, "dl": str, "cards": [int], "labels": [str]}

LABEL = {11: "A"}
def lab(c): return LABEL.get(c, str(c))

VAL = {"J": 10, "Q": 10, "K": 10, "A": 11}
def val_of(code):
    return VAL[code] if code in VAL else int(code)

def rank_rows(prefix):
    rows = [["2", "3", "4", "5", "6"], ["7", "8", "9", "10", "J"], ["Q", "K", "A"]]
    return [[{"text": c, "callback_data": f"{prefix}:{c}"} for c in row] for row in rows]

def screen(chat_id):
    st = state.setdefault(chat_id, {"dealer": None, "dl": "", "cards": [], "labels": []})
    if st["dealer"] is None:
        text = "🃏 *ডিলারের কার্ড কোনটা?*"
        kb = rank_rows("d") + [[{"text": "📊 সিমুলেশন (১ লাখ হাত)", "callback_data": "sim"}]]
        return text, kb
    d = st["dl"]
    cards = st["cards"]
    head = f"🎩 ডিলার: *{d}*\n🧑 আপনার কার্ড: " + (" ".join(f"*{x}*" for x in st["labels"]) if cards else "—")
    ctrl = [[
        {"text": "↩️ শেষ কার্ড মুছুন", "callback_data": "undo"},
        {"text": "🎩 ডিলার বদলান", "callback_data": "chd"},
        {"text": "🆕 নতুন হাত", "callback_data": "new"},
    ]]
    if len(cards) >= 2:
        total, soft = bj.value(cards)
        if total > 21:
            return head + f"\n\n💥 *বাস্ট* ({total})", [[{"text": "🆕 নতুন হাত", "callback_data": "new"}]]
        if total == 21 and len(cards) == 2:
            return head + "\n\n🎉 *Blackjack!* STAND", [[{"text": "🆕 নতুন হাত", "callback_data": "new"}]]
        act = decide_h17(cards, st["dealer"])
        kind = "soft" if soft else "hard"
        text = head + f"\n= *{total}* ({kind})\n\n{ACTION[act]}"
        if act == "H" or act == "D":
            text += "\n\n_কার্ড পেলে নিচ থেকে চাপুন:_"
        return text, rank_rows("p") + ctrl
    text = head + "\n\n_আপনার কার্ড চাপুন (কমপক্ষে ২টা):_"
    return text, rank_rows("p") + ctrl

def show(chat_id, message_id=None):
    text, kb = screen(chat_id)
    markup = json.dumps({"inline_keyboard": kb})
    try:
        if message_id:
            call("editMessageText", chat_id=chat_id, message_id=message_id,
                 text=text, parse_mode="Markdown", reply_markup=markup)
        else:
            call("sendMessage", chat_id=chat_id, text=text,
                 parse_mode="Markdown", reply_markup=markup)
    except Exception as e:
        if "not modified" not in str(e):
            print("show error:", e)

def handle_callback(cq):
    uid = str(cq.get("from", {}).get("id", ""))
    try:
        call("answerCallbackQuery", callback_query_id=cq["id"])
    except Exception:
        pass
    if ALLOWED and uid != ALLOWED:
        return
    msg = cq.get("message") or {}
    chat_id = msg.get("chat", {}).get("id")
    mid = msg.get("message_id")
    data = cq.get("data", "")
    st = state.setdefault(chat_id, {"dealer": None, "dl": "", "cards": [], "labels": []})
    if data.startswith("d:"):
        st["dl"] = data[2:]
        st["dealer"] = val_of(st["dl"])
    elif data.startswith("p:"):
        st["labels"].append(data[2:])
        st["cards"].append(val_of(data[2:]))
    elif data == "undo":
        if st["cards"]:
            st["cards"].pop()
            st["labels"].pop()
    elif data == "chd":
        st["dealer"] = None
    elif data == "new":
        st["dealer"] = None
        st["cards"] = []
        st["labels"] = []
    elif data == "sim":
        send(chat_id, "⏳ 100,000 হাত খেলছি...")
        threading.Thread(target=run_sim, args=(chat_id, 100000), daemon=True).start()
        return
    show(chat_id, mid)

def run_sim(chat_id, n):
    if not sim_lock.acquire(blocking=False):
        send(chat_id, "⏳ আরেকটা সিমুলেশন চলছে, একটু পরে চেষ্টা করুন।")
        return
    try:
        shoe = bj.Shoe(6)
        total = sq = 0.0
        w = l = p = 0
        for _ in range(n):
            net, _ = bj.play_round(shoe)
            total += net
            sq += net * net
            if net > 0: w += 1
            elif net < 0: l += 1
            else: p += 1
        mean = total / n
        se = ((sq / n - mean * mean) ** 0.5) / n ** 0.5
        send(chat_id,
             f"📊 *{n:,} হাতের সিমুলেশন*\n"
             f"জিত {w/n:.1%} | হার {l/n:.1%} | ড্র {p/n:.1%}\n"
             f"হাউস এজ ≈ *{-mean*100:.2f}%* (±{1.96*se*100:.2f}%)\n"
             f"প্রতি ১ ইউনিট বেটে মোট ফল: {total:+,.0f} ইউনিট\n\n"
             "মানে: নিখুঁত খেললেও দীর্ঘমেয়াদে গড়ে লোকসানই হয়।")
    finally:
        sim_lock.release()


def handle(msg):
    chat_id = msg["chat"]["id"]
    uid = str(msg.get("from", {}).get("id", ""))
    text = (msg.get("text") or "").strip()
    if ALLOWED and uid != ALLOWED:
        return
    if not text:
        return
    low = text.lower()
    if low.startswith("/start") or low.startswith("/menu"):
        state[chat_id] = {"dealer": None, "dl": "", "cards": [], "labels": []}
        show(chat_id)
    elif low.startswith("/help"):
        send(chat_id, HELP)
    elif low.startswith("/sim"):
        parts = text.split()
        try:
            n = int(parts[1]) if len(parts) > 1 else 100000
        except ValueError:
            n = 100000
        n = max(1000, min(n, MAX_SIM))
        send(chat_id, f"⏳ {n:,} হাত খেলছি...")
        threading.Thread(target=run_sim, args=(chat_id, n), daemon=True).start()
    else:
        ans = advise_text(text)
        send(chat_id, ans or "বুঝতে পারিনি। এভাবে লিখুন: `10 6 vs 7`\nসাহায্যের জন্য /help")


def main():
    me = call("getMe")
    print("চালু:", me.get("result", {}).get("username"))
    offset = 0
    while True:
        try:
            r = call("getUpdates", offset=offset, timeout=50)
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                if "message" in u:
                    handle(u["message"])
                elif "callback_query" in u:
                    handle_callback(u["callback_query"])
        except KeyboardInterrupt:
            break
        except Exception as e:
            print("poll error:", e)
            time.sleep(3)


if __name__ == "__main__":
    main()
