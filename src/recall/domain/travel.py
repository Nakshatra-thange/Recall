from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Mode = Literal["flight", "train"]
City = Literal[
    "Pune",
    "Mumbai",
    "Bangalore",
    "Delhi",
    "Goa",
    "Chennai",
    "Hyderabad",
    "Kolkata",
    "Jaipur",
]
Time = Literal["morning", "afternoon", "evening", "night"]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Trip(Schema):
    mode: Mode | None = None
    origin: City | None = None
    destination: City | None = None
    travel_date: str | None = None
    passengers: int | None = Field(None, ge=1, le=9)
    departure: Time | None = None
    budget: int | None = Field(None, gt=0)

    def missing(self, today: date) -> list[str]:
        fields = [
            k
            for k, v in self.model_dump().items()
            if k in ("mode", "origin", "destination", "travel_date") and not v
        ]
        if self.origin and self.origin == self.destination:
            fields.insert(0, "destination")
        if self.travel_date and date.fromisoformat(self.travel_date) < today:
            fields.insert(0, "travel_date")
        return fields


class Decision(Schema):
    intent: Literal[
        "search", "correct", "general", "details", "availability", "ambiguous", "new"
    ]
    patch: Trip = Field(default_factory=Trip)
    option: int = Field(1, ge=1)


def merge(old: Trip, d: Decision) -> Trip:
    base = {} if d.intent == "new" else old.model_dump()
    return Trip.model_validate(base | d.patch.model_dump(exclude_unset=True))
