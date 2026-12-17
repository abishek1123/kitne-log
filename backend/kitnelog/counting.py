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


def count_function(wedding: Wedding, fn: Function, guests: list[Guest]) -> dict:
    low = high = 0
    expected = 0.0
    food = {"jain": 0, "veg": 0, "nonveg": 0}
    families = {"coming": 0, "not_coming": 0, "unsure": 0, "waiting": 0}
    for g in guests:
        lo, hi = guest_range(g, fn.id)
        low, high = low + lo, high + hi
        r = g.readings.get(fn.id)
        families[r.status if r else "waiting"] += 1
        if r and r.status == "coming":
            expected += (lo + hi) / 2
            for k in food:
                food[k] += getattr(r, k)
        else:
            expected += hi * wedding.show_up_rate
    plates = min(high, math.ceil(expected))
    return {
        "id": fn.id, "name": fn.name, "date": fn.date, "plate_cost": fn.plate_cost,
        "low": low, "high": high, "plates": plates, "food": food, "families": families,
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
