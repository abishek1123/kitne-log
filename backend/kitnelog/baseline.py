"""Keyword reader: what a simple RSVP bot would do. No AI.

Used in two places: as the score to beat in eval/, and as the offline reader for local
development without AWS. It is never used in the deployed app.
"""
from __future__ import annotations

import copy
import re

from .models import Guest, Reading, Wedding

NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7, "aath": 8,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7, "आठ": 8,
    "rendu": 2, "moonu": 3, "naalu": 4, "anju": 5, "aaru": 6,
    "ரெண்டு": 2, "இரண்டு": 2, "மூணு": 3, "மூன்று": 3, "நாலு": 4, "நான்கு": 4, "அஞ்சு": 5, "ஐந்து": 5, "ஆறு": 6,
}
NO = ["can't", "cant", "cannot", "won't", "wont", "not coming", "unable", "sorry", "nahi", "नहीं",
      "mudiyadhu", "varala", "முடியாது", "வரல"]
MAYBE = ["maybe", "try", "not sure", "shayad", "शायद", "dekhte", "paakkalaam", "பார்க்கலாம்"]
NAMES = {"mehendi": ["mehendi", "mehndi", "मेहंदी", "மெஹந்தி"],
         "wedding": ["wedding", "shaadi", "shadi", "शादी", "kalyanam", "muhurtham", "கல்யாண", "முகூர்த்த"],
         "reception": ["reception", "रिसेप्शन", "ரிசப்ஷன்"]}


def read_reply(wedding: Wedding, guest: Guest, text: str, model=None) -> Guest:
    g = copy.deepcopy(guest)
    t = text.lower()
    nums = []
    for w in re.findall(r"\d+|[^\W\d_]+(?:[\u0900-\u0dff]+)*", t):
        if w.isdigit():
            nums.append(int(w))
        elif w in NUMBERS:
            nums.append(NUMBERS[w])
    nums = [n for n in nums if 0 < n <= 60]
    n = nums[0] if nums else guest.invited
    named = [f.id for f in wedding.functions if any(k in t for k in NAMES.get(f.id, [f.name.lower()]))]
    for fid in named or [f.id for f in wedding.functions]:
        if any(k in t for k in NO):
            g.readings[fid] = Reading("not_coming")
        elif any(k in t for k in MAYBE):
            g.readings[fid] = Reading("unsure", 0, n)
        else:
            g.readings[fid] = Reading("coming", n, n)
    g.messages += [{"from": "guest", "text": text},
                   {"from": "agent", "text": "Noted, thank you. (offline keyword reader)"}]
    return g
