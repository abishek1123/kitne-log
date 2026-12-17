import pytest
from kitnelog.counting import chase_list, count_function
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
    assert c["plates"] == 9  # 4.5 + 2*0.5 + 6*0.5 = 8.5, rounded up
    assert c["food"]["jain"] == 2
    assert c["families"] == {"coming": 1, "not_coming": 1, "unsure": 1, "waiting": 1}
    assert c["spread_cost"] == 9 * 800


def test_chase_biggest_first_and_settled_families_left_out():
    guests = [g("small", 1), g("big", 8), g("sure", 4, Reading("coming", 4, 4))]
    assert [r["name"] for r in chase_list(W, guests)] == ["big", "small"]


@pytest.mark.parametrize("r", [
    Reading("coming", 5, 4), Reading("coming", 0, 3), Reading("maybe", 1, 1),
    Reading("coming", 2, 2, veg=2, jain=1), Reading("coming", 61, 61), Reading("coming", 1, 1, veg=-1),
])
def test_impossible_readings_rejected(r):
    with pytest.raises(BadReading):
        r.check()
