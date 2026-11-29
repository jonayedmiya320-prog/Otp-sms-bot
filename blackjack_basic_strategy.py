#!/usr/bin/env python3
"""
Blackjack বেসিক স্ট্র্যাটেজি: সিমুলেটর + পরামর্শদাতা

নিয়ম (সিমুলেশনে): ৬ ডেক, ডিলার soft 17-এ stand করে, Blackjack 3:2,
double after split চলবে, একবার split, split করা Ace-এ একটা কার্ড।

ব্যবহার:
  python blackjack_basic_strategy.py sim [হাত-সংখ্যা]   # সিমুলেশন (ডিফল্ট 500000)
  python blackjack_basic_strategy.py advise              # কোন হাতে কী করবেন
"""
import random
import sys

# ---------- বেসিক স্ট্র্যাটেজি টেবিল ----------
# ডিলারের আপ-কার্ড: 2..10, 11 (=Ace)

def hard_action(total, up):
    if total <= 8: return "H"
    if total == 9: return "D" if 3 <= up <= 6 else "H"
    if total == 10: return "D" if 2 <= up <= 9 else "H"
    if total == 11: return "D" if 2 <= up <= 10 else "H"
    if total == 12: return "S" if 4 <= up <= 6 else "H"
    if 13 <= total <= 16: return "S" if 2 <= up <= 6 else "H"
    return "S"

def soft_action(total, up):  # total = Ace ধরে (যেমন A+6 = 17)
    if total <= 14: return "D" if 5 <= up <= 6 else "H"       # A2, A3
    if total <= 16: return "D" if 4 <= up <= 6 else "H"       # A4, A5
    if total == 17: return "D" if 3 <= up <= 6 else "H"       # A6
    if total == 18:                                            # A7
        if 3 <= up <= 6: return "Ds"   # double, না পারলে stand
        if up in (2, 7, 8): return "S"
        return "H"
    return "S"                                                 # A8, A9

def split_action(rank, up):
    """True হলে split করুন।"""
    if rank == 11 or rank == 8: return True
    if rank == 10 or rank == 5 or rank == 4 and not (5 <= up <= 6): return False
    if rank == 9: return up in (2, 3, 4, 5, 6, 8, 9)
    if rank == 7: return 2 <= up <= 7
    if rank == 6: return 2 <= up <= 6
    if rank == 4: return 5 <= up <= 6
    if rank in (2, 3): return 2 <= up <= 7
    return False

def value(cards):
    t = sum(cards)
    aces = cards.count(11)
    while t > 21 and aces:
        t -= 10
        aces -= 1
    return t, aces > 0   # (মোট, soft কিনা)

def decide(cards, up, can_double=True, can_split=True):
    if can_split and len(cards) == 2 and cards[0] == cards[1] and split_action(cards[0], up):
        return "P"
    total, soft = value(cards)
    act = soft_action(total, up) if soft else hard_action(total, up)
    if act == "D":
        return "D" if can_double and len(cards) == 2 else "H"
    if act == "Ds":
        return "D" if can_double and len(cards) == 2 else "S"
    return act

# ---------- সিমুলেটর ----------
class Shoe:
    def __init__(self, decks=6):
        self.decks = decks
        self.shuffle()
    def shuffle(self):
        self.cards = ([2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 11] * 4) * self.decks
        random.shuffle(self.cards)
    def draw(self):
        if len(self.cards) < 52 * self.decks * 0.25:   # ~75% পরে নতুন শাফল
            self.shuffle()
        return self.cards.pop()

def dealer_play(shoe, hand):
    while True:
        t, soft = value(hand)
        if t < 17: hand.append(shoe.draw())
        else: return t   # soft 17-এ stand

def play_hand(shoe, cards, up, bet, split_ok, from_split_aces=False):
    """কয়েকটা (হাত, বেট) ফেরত দেয়।"""
    if from_split_aces:
        return [(cards, bet)]
    hands = []
    while True:
        act = decide(cards, up, can_double=True, can_split=split_ok)
        if act == "P":
            a, b = cards[0], cards[1]
            h1 = [a, shoe.draw()]
            h2 = [b, shoe.draw()]
            ace = (a == 11)
            r1 = play_hand(shoe, h1, up, bet, False, ace)
            r2 = play_hand(shoe, h2, up, bet, False, ace)
            return r1 + r2
        if act == "D":
            cards.append(shoe.draw())
            return [(cards, bet * 2)]
        if act == "H":
            cards.append(shoe.draw())
            if value(cards)[0] > 21: return [(cards, bet)]
            continue
        return [(cards, bet)]   # S

def play_round(shoe):
    player = [shoe.draw(), shoe.draw()]
    dealer = [shoe.draw(), shoe.draw()]
    up = dealer[0]
    p_bj = value(player)[0] == 21
    d_bj = value(dealer)[0] == 21
    if p_bj or d_bj:
        if p_bj and d_bj: return 0.0, 1
        return (1.5, 1) if p_bj else (-1.0, 1)
    hands = play_hand(shoe, player, up, 1.0, True)
    live = any(value(h)[0] <= 21 for h, _ in hands)
    d_total = dealer_play(shoe, dealer) if live else 0
    net = 0.0
    for h, bet in hands:
        t = value(h)[0]
        if t > 21: net -= bet
        elif d_total > 21 or t > d_total: net += bet
        elif t < d_total: net -= bet
    return net, len(hands)

def simulate(n):
    shoe = Shoe(6)
    total = 0.0
    wins = losses = pushes = 0
    sq = 0.0
    for _ in range(n):
        net, _ = play_round(shoe)
        total += net
        sq += net * net
        if net > 0: wins += 1
        elif net < 0: losses += 1
        else: pushes += 1
    mean = total / n
    sd = (sq / n - mean * mean) ** 0.5
    se = sd / n ** 0.5
    print(f"হাত খেলা হয়েছে : {n:,}")
    print(f"জিত / হার / ড্র   : {wins/n:.1%} / {losses/n:.1%} / {pushes/n:.1%}")
    print(f"প্রতি 1 বেটে গড় ফল: {mean:+.4f}  (হাউস এজ ≈ {-mean*100:.2f}% ± {1.96*se*100:.2f}%)")
    print(f"মোট ফল (1 ইউনিট বেটে): {total:+,.0f} ইউনিট")
    print("\nমানে: সঠিক বেসিক স্ট্র্যাটেজিতেও গড়ে হাউসই এগিয়ে থাকে; লোকসান শুধু ধীরে হয়।")

# ---------- পরামর্শদাতা ----------
NAMES = {"H": "HIT (কার্ড নিন)", "S": "STAND (থামুন)", "D": "DOUBLE (বেট দ্বিগুণ করে ১টা কার্ড)", "P": "SPLIT (ভাগ করুন)"}

def parse(tok):
    tok = tok.strip().upper()
    if tok in ("A", "ACE"): return 11
    if tok in ("J", "Q", "K"): return 10
    return int(tok)

def advise():
    print("আপনার কার্ড (যেমন: 10 6) এবং ডিলারের কার্ড (যেমন: 7) দিন। বের হতে খালি Enter।")
    while True:
        s = input("\nআপনার কার্ড: ").strip()
        if not s: break
        d = input("ডিলারের আপ-কার্ড: ").strip()
        try:
            cards = [parse(x) for x in s.replace(",", " ").split()]
            up = parse(d)
            act = decide(cards[:], up)
            print("→", NAMES.get(act, act))
        except Exception:
            print("ভুল ইনপুট, আবার দিন (সংখ্যা বা A/J/Q/K)।")

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "sim"
    if mode == "advise": advise()
    else: simulate(int(sys.argv[2]) if len(sys.argv) > 2 else 500000)
