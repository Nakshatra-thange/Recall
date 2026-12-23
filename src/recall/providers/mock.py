import re
from datetime import date, timedelta
from typing import Any, Protocol, get_args

from recall.domain.travel import City, Decision, Schema, Trip


class Call(Schema):
    name: str
    args: dict[str, Any]


class Provider(Protocol):
    def personalize(self, trip: Trip, d: Decision, context: dict[str, Any]) -> Trip: ...
    def interpret(self, text: str, trip: Trip, today: date) -> object: ...
    def plan(self, name: str, args: dict[str, Any]) -> object: ...


class Mock:
    def personalize(self, trip: Trip, d: Decision, context: dict[str, Any]) -> Trip:
        from recall.memory.flow import defaults

        patch = {
            k: v
            for k, v in defaults(context).items()
            if getattr(trip, k) is None and k not in d.patch.model_fields_set
        }
        return Trip.model_validate(trip.model_dump() | patch)

    def plan(self, name: str, args: dict[str, Any]) -> object:
        return [Call(name=name, args=args)]

    def interpret(self, text: str, trip: Trip, today: date) -> Decision:
        t = text.lower().strip(" .?!")
        if re.search(
            r"\b(hotel|name|email|phone|address|meeting|restaurant|taxi)\b", t
        ):
            return Decision(intent="ambiguous")
        if (
            re.search(r"\b(details|availability|available)\b", t)
            and trip.mode
            and not re.search(r"\b(from|to|new)\b", t)
        ):
            return Decision(
                intent="availability" if "availab" in t else "details",
                option=int(find_number[0])
                if (find_number := re.findall(r"\d+", t))
                else 2
                if "second" in t
                else 1,
            )
        new = bool(re.search(r"\b(new|start over|reset)\b", t))
        if new:
            trip = Trip()
        p: dict[str, Any] = {}

        def find(pattern: str) -> str:
            m = re.search(pattern, t)
            return m[1] if m else ""

        mode = find(r"\b(flight|train)s?\b")
        if mode:
            p["mode"] = mode
        cities = "|".join(c.lower() for c in get_args(City))
        for key, prefix in [
            ("origin", "from|origin"),
            ("destination", "to|destination"),
        ]:
            city = find(rf"\b(?:{prefix}) (?:is |to )?({cities})\b")
            if city:
                p[key] = city.title()
        if "origin to " in t and "origin" in p:
            p.pop("destination", None)
        old = find(rf"instead of ({cities})\b").title()
        city = find(rf"\b({cities})\b").title()
        if "instead of" in t and city and not old:
            return Decision(intent="ambiguous")
        if old:
            keys = [k for k in ("origin", "destination") if getattr(trip, k) == old]
            if len(keys) != 1 or not city or city == old:
                return Decision(intent="ambiguous")
            p = {keys[0]: city}
        elif city and not ("origin" in p or "destination" in p):
            if (
                t != city.lower()
                or not trip.mode
                or bool(trip.origin) == bool(trip.destination)
            ):
                return Decision(intent="ambiguous")
            p["destination" if trip.origin else "origin"] = city
        day = find(r"\b(today|tomorrow|\d{4}-\d\d-\d\d)\b")
        if day:
            p["travel_date"] = (
                (today + timedelta(days=int(day == "tomorrow"))).isoformat()
                if day in ("today", "tomorrow")
                else date.fromisoformat(day).isoformat()
            )
        for k, pattern in [
            ("budget", r"(?:budget|under|max) (?:of |to |is )?₹?(-?\d+)"),
            ("passengers", r"(-?\d+) passengers?"),
        ]:
            if v := find(pattern):
                p[k] = int(v)
        if when := find(r"\b(morning|afternoon|evening|night)\b"):
            p["departure"] = when
        if clear := find(
            r"(?:clear|remove) (budget|departure|destination|origin|mode|date)"
        ):
            p["travel_date" if clear == "date" else clear] = None
        if new:
            return Decision(intent="new", patch=Trip(**p))
        if p:
            return Decision(
                intent="correct"
                if any(
                    getattr(trip, k) is not None and getattr(trip, k) != v
                    for k, v in p.items()
                )
                else "search",
                patch=Trip(**p),
            )
        if re.search("available|availability|details|first|second|option", t):
            return Decision(
                intent="availability" if "availab" in t else "details",
                option=int(find(r"(\d+)") or (2 if "second" in t else 1)),
            )
        return Decision(
            intent="ambiguous"
            if re.search("instead|actually|change|make it", t)
            else "general"
        )
