from itertools import product

import pytest
from kitnelog.counting import chase_list, count_function, plates_for, turnout
from kitnelog.models import BadReading, Function, Guest, Reading, Wedding

F = Function("wedding", "Wedding", plate_cost=800)
W = Wedding("w", "Test", "k", [F])


def g(name, invited, reading=None):
    return Guest(name, name, invited, readings={"wedding": reading} if reading else {})


def test_range_and_plates():
    guests = [g("a", 4, Reading("coming", 4, 5, jain=2)), g("b", 3, Reading("not_coming")),
              g("c", 4, Reading("unsure", 0, 2)), g("d", 6)]
    c = count_function(W, F, guests)
    assert (c["low"], c["high"]) == (4, 13)
    assert c["low"] <= c["likely"] <= c["plates"] <= c["high"]
    assert c["food"]["jain"] == 2
    assert c["families"] == {"coming": 1, "not_coming": 1, "unsure": 1, "waiting": 1}
    assert c["spread_cost"] == 9 * 800


def test_chase_biggest_first_and_settled_families_left_out():
    guests = [g("small", 1), g("big", 8), g("sure", 4, Reading("coming", 4, 4))]
    assert [r["name"] for r in chase_list(W, guests)] == ["big", "small"]


def test_turnout_matches_brute_force():
    odds = [(0.9, 4, 5), (0.5, 2, 2), (0.3, 1, 3)]
    want = [0.0] * 11
    for combo in product(*[[(1 - p, 0)] + [(p / (hi - lo + 1), n) for n in range(lo, hi + 1)] for p, lo, hi in odds]):
        chance = 1.0
        for c, _ in combo:
            chance *= c
        want[sum(n for _, n in combo)] += chance
    assert turnout(odds) == pytest.approx(want)


def test_plates_is_the_smallest_safe_order():
    dist = turnout([(0.5, 1, 1)] * 10)
    n = plates_for(dist, 90)
    assert sum(dist[:n + 1]) >= 0.9 > sum(dist[:n])
    assert plates_for(dist, 99) >= n >= plates_for(dist, 50)


def test_big_wedding_normal_curve_agrees_with_exact():
    exact = plates_for(turnout([(0.8, 4, 4)] * 900), 90)
    approx = plates_for(turnout([(0.8, 4, 4)] * 1100), 90)
    assert approx / 1100 == pytest.approx(exact / 900, rel=0.01)


def test_no_guests_need_no_plates():
    assert count_function(W, F, [])["plates"] == 0


@pytest.mark.parametrize("r", [
    Reading("coming", 5, 4), Reading("coming", 0, 3), Reading("maybe", 1, 1),
    Reading("coming", 2, 2, veg=2, jain=1), Reading("coming", 61, 61), Reading("coming", 1, 1, veg=-1),
])
def test_impossible_readings_rejected(r):
    with pytest.raises(BadReading):
        r.check()
