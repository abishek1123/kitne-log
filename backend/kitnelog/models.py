"""Plain data shapes shared by the agent, the counter and the store."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

STATUSES = ("coming", "not_coming", "unsure")
MAX_PARTY = 60


class BadReading(ValueError):
    """A reading that cannot be true. The message goes back to the agent so it can fix it."""


@dataclass
class Reading:
    """What one guest family said about one function."""

    status: str
    people_min: int = 0
    people_max: int = 0
    jain: int = 0
    veg: int = 0
    nonveg: int = 0

    def check(self) -> "Reading":
        if self.status not in STATUSES:
            raise BadReading(f"status must be one of {', '.join(STATUSES)}")
        if min(self.people_min, self.people_max, self.jain, self.veg, self.nonveg) < 0:
            raise BadReading("counts cannot be negative")
        if self.status == "not_coming":
            return Reading("not_coming")
        if self.people_min > self.people_max:
            raise BadReading("people_min is larger than people_max")
        if self.people_max > MAX_PARTY:
            raise BadReading(f"more than {MAX_PARTY} people in one family; ask the guest to confirm")
        if self.status == "coming" and self.people_min < 1:
            raise BadReading("status is coming, so people_min must be at least 1")
        if self.jain + self.veg + self.nonveg > self.people_max:
            raise BadReading("food counts add up to more than people_max")
        return self


@dataclass
class Function:
    id: str
    name: str
    date: str = ""
    plate_cost: int = 0


@dataclass
class Guest:
    id: str
    name: str
    invited: int = 1
    token: str = ""
    readings: dict[str, Reading] = field(default_factory=dict)
    messages: list[dict] = field(default_factory=list)  # {"from": "guest"|"agent", "text": ...}
    question: str = ""  # open follow-up question, if any
    notes: list[str] = field(default_factory=list)  # things the family should see

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Guest":
        d = dict(d)
        d["invited"] = int(d.get("invited", 1))
        d["readings"] = {
            k: Reading(v["status"], *(int(v.get(f, 0)) for f in
                       ("people_min", "people_max", "jain", "veg", "nonveg")))
            for k, v in d.get("readings", {}).items()
        }
        return cls(**d)


# Chance, in percent, that a family turns up given what they said. These are assumptions the
# hosts can change, not measurements. "safety" is how sure they want to be of enough food.
DEFAULT_RATES = {"coming": 90, "unsure": 50, "waiting": 50, "safety": 90}


@dataclass
class Wedding:
    id: str
    title: str
    family_key: str
    functions: list[Function]
    share: str = ""  # token of the read-only caterer sheet
    rates: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_RATES))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Wedding":
        d = dict(d)
        d["rates"] = {k: int(v) for k, v in d["rates"].items()}
        d["functions"] = [
            Function(f["id"], f["name"], f.get("date", ""), int(f.get("plate_cost", 0)))
            for f in d["functions"]
        ]
        return cls(**d)
