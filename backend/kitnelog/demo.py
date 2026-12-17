"""A made-up wedding so anyone can try the app. Every name and reply here is invented."""
from __future__ import annotations

from .models import Function, Guest, Reading as R

TITLE = "Ananya & Karthik"
FUNCTIONS = [Function("mehendi", "Mehendi", "22 Jan", 450), Function("wedding", "Wedding", "23 Jan", 900),
             Function("reception", "Reception", "24 Jan", 1100)]
NO = R("not_coming")


def C(lo, hi=None, **k):
    return R("coming", lo, hi or lo, **k)


# name, invited, reply, (mehendi, wedding, reception), answer, note
ROWS = [
    ("Sharma family", 5, "Haan ji sab aa rahe hain, 5 log, mummy papa Jain khana", (C(5, jain=2), C(5, jain=2), C(5, jain=2)), "Bahut accha, 5 log, 2 Jain. Milte hain!", ""),
    ("Meena Aunty", 3, "Reception mattum varom, 3 per", (NO, NO, C(3)), "Reception-ku 3 per, note panniten.", ""),
    ("Iyer family", 4, "We'll be 4, maybe 5 if my brother lands in time. All veg.", (C(4, 5, veg=4), C(4, 5, veg=4), C(4, 5, veg=4)), "Lovely, 4 or 5 of you, vegetarian.", "Mehendi, Wedding, Reception: up to 5 people, 4 invited"),
    ("Rohit & Neha", 2, "shaadi pakka, mehendi nahi ho payega office hai", (NO, C(2), None), "Shaadi mein 2 log, mehendi nahi. Noted!", ""),
    ("Fernandes family", 4, "Sorry, we are travelling that week. Wishing them the best!", (NO, NO, NO), "Thank you for telling us, you will be missed.", ""),
    ("Patel Uncle", 6, "Dekhte hain beta, ghutne ka operation hai, try karenge", (R("unsure", 0, 6), R("unsure", 0, 6), R("unsure", 0, 6)), "Koi baat nahi Uncle, jab pakka ho tab bata dijiye.", ""),
    ("Lakshmi Paati", 2, "கல்யாணத்துக்கு நாங்க ரெண்டு பேரும் வரோம். சக்கர நாற்காலி வேணும்", (None, C(2), None), "கல்யாணத்துக்கு ரெண்டு பேர், சக்கர நாற்காலி குறிச்சாச்சு.", "Needs a wheelchair at the wedding"),
    ("Khan family", 5, "InshaAllah all 5 for wedding and reception. 5 non veg please", (None, C(5, nonveg=5), C(5, nonveg=5)), "Noted, all 5 for the wedding and reception.", ""),
    ("Office: design team", 8, "6 of us for reception only", (NO, NO, C(6)), "6 for the reception, noted!", ""),
    ("Gupta family", 4, "hum 4 + dadi", (C(5), C(5), C(5)), "5 log, Dadi ke saath. Swagat hai!", "Mehendi, Wedding, Reception: up to 5 people, 4 invited"),
]
SILENT = [("Bua ji, Kanpur", 7), ("Venkatesh family", 5), ("College group", 10), ("Nair family", 4), ("Mama, Madurai", 6),
          ("Dr. Banerjee", 2), ("Reddy family", 4), ("Neighbours, 3B", 3), ("Chacha, Pune", 5), ("Simran", 1)]


def guests() -> list[Guest]:
    out = []
    for name, invited, text, readings, answer, note in ROWS:
        out.append(Guest("", name, invited,
                         readings={f.id: r for f, r in zip(FUNCTIONS, readings) if r},
                         messages=[{"from": "guest", "text": text}, {"from": "agent", "text": answer}],
                         notes=[note] if note else []))
    return out + [Guest("", n, i) for n, i in SILENT]
