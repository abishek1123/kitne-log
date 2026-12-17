"""Plate maths. No model is involved here: same readings in, same numbers out."""
from __future__ import annotations

import math

from .models import Function, Guest, Wedding


def guest_range(guest: Guest, function_id: str) -> tuple[int, int]:
    """Fewest and most plates this family could need for a function."""
    r = guest.readings.get(function_id)
    if r is None:
        return 0, guest.invited
    if r.status == "not_coming":
        return 0, 0
    if r.status == "unsure":
        return 0, r.people_max or guest.invited
    return r.people_min, r.people_max


def family_odds(wedding: Wedding, guest: Guest, function_id: str) -> tuple[float, int, int]:
    """Chance this family turns up, and the fewest and most people if they do."""
    r = guest.readings.get(function_id)
    lo, hi = guest_range(guest, function_id)
    if r is None:
        return wedding.rates["waiting"] / 100, hi, hi
    if r.status == "unsure":
        return wedding.rates["unsure"] / 100, hi, hi
    if r.status == "not_coming":
        return 0.0, 0, 0
    return wedding.rates["coming"] / 100, lo, hi


def turnout(odds: list[tuple[float, int, int]]) -> list[float]:
    """Chance of exactly 0, 1, 2... people, when each family comes or stays home as one.

    Exact: families are added one at a time. Past 4,000 people it uses a normal curve,
    which is indistinguishable at that size and keeps the dashboard fast.
    """
    odds = [(p, lo, hi) for p, lo, hi in odds if p > 0 and hi > 0]
    top = sum(hi for _, _, hi in odds)
    if top > 4000:
        mean = sum(p * (lo + hi) / 2 for p, lo, hi in odds)
        var = sum(p * sum(n * n for n in range(lo, hi + 1)) / (hi - lo + 1) - (p * (lo + hi) / 2) ** 2
                  for p, lo, hi in odds)
        sd = math.sqrt(max(var, 0.25))
        raw = [math.exp(-0.5 * ((n - mean) / sd) ** 2) for n in range(top + 1)]
        total = sum(raw)
        return [x / total for x in raw]
    dist = [1.0]
    for p, lo, hi in odds:
        new = [x * (1 - p) for x in dist] + [0.0] * hi
        each = p / (hi - lo + 1)
        for n in range(lo, hi + 1):
            for i, x in enumerate(dist):
                new[i + n] += x * each
        dist = new
    return dist


def plates_for(dist: list[float], safety: int) -> int:
    """Smallest order that is enough with the chosen chance."""
    total = 0.0
    for n, p in enumerate(dist):
        total += p
        if total >= safety / 100 - 1e-9:
            return n
    return len(dist) - 1


def curve(dist: list[float], points: int = 48) -> list[float]:
    """The turnout shape, squeezed to a few points for drawing. Tallest point is 1."""
    size = max(1, math.ceil(len(dist) / points))
    bins = [sum(dist[i:i + size]) for i in range(0, len(dist), size)]
    peak = max(bins)
    return [round(b / peak, 3) for b in bins]


def count_function(wedding: Wedding, fn: Function, guests: list[Guest]) -> dict:
    low = high = said_yes = 0
    food = {"jain": 0, "veg": 0, "nonveg": 0}
    families = {"coming": 0, "not_coming": 0, "unsure": 0, "waiting": 0}
    for g in guests:
        lo, hi = guest_range(g, fn.id)
        low, high = low + lo, high + hi
        r = g.readings.get(fn.id)
        families[r.status if r else "waiting"] += 1
        if r and r.status == "coming":
            said_yes += hi
            for k in food:
                food[k] += getattr(r, k)
    dist = turnout([family_odds(wedding, g, fn.id) for g in guests])
    invited = sum(g.invited for g in guests)
    plates = plates_for(dist, wedding.rates["safety"])
    return {
        "id": fn.id, "name": fn.name, "date": fn.date, "plate_cost": fn.plate_cost,
        "low": low, "high": high, "plates": plates, "said_yes": said_yes,
        "likely": round(sum(n * p for n, p in enumerate(dist))),
        "food": food, "families": families, "curve": curve(dist), "curve_top": len(dist) - 1,
        "cost": plates * fn.plate_cost, "saved": max(0, invited - plates) * fn.plate_cost,
        "spread_cost": (high - low) * fn.plate_cost,
    }


def chase_list(wedding: Wedding, guests: list[Guest]) -> list[dict]:
    """Families to call first: the ones whose answer moves the count most."""
    rows = []
    for g in guests:
        plates = cost = 0
        for fn in wedding.functions:
            lo, hi = guest_range(g, fn.id)
            plates += hi - lo
            cost += (hi - lo) * fn.plate_cost
        if plates:
            why = "asked, waiting for an answer" if g.question else (
                "no reply yet" if not g.messages else "answer still open")
            rows.append({"guest_id": g.id, "name": g.name, "plates": plates, "cost": cost, "why": why})
    return sorted(rows, key=lambda r: (-r["plates"], -r["cost"], r["name"]))


def summary(wedding: Wedding, guests: list[Guest]) -> dict:
    return {
        "functions": [count_function(wedding, f, guests) for f in wedding.functions],
        "chase": chase_list(wedding, guests),
        "invited": sum(g.invited for g in guests),
        "families": len(guests),
        "replied": sum(1 for g in guests if g.messages),
    }
