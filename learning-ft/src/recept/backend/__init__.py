"""Single-process, isolated synthetic appointments. No external effects."""

from typing import Literal
from hashlib import sha256
from recept.tools import Call, Record, Result, Slot, wire


class Booking(Record):
    owner: str
    slot: Slot


class State(Record):
    owner: str
    clock: Literal["2027-01-04T08:00"] = "2027-01-04T08:00"
    zone: Literal["Asia/Kolkata"] = "Asia/Kolkata"
    inventory: list[Slot]
    bookings: dict[str, Booking]
    next_ref: str
    receipts: dict[str, str] = {}
    fault: Literal["timeout", "invalid", "conflict", "lost_reply"] | None = None
    handoff: bool = False


class Simulator:
    def __init__(self, initial: State):
        self.state = initial.model_copy(deep=True)
        self.revision = 0
        self.checked: Slot | None = None
        self.approval: tuple[str, int, str] | None = None
        self.ledger: dict[str, tuple[str, Result]] = {}

    def correct(self) -> None:
        self.revision += 1
        self.approval = None
        self.checked = None

    def authorize(self, owner: str, requested: Call, revision: int) -> None:
        if owner != self.state.owner or revision != self.revision:
            raise PermissionError("stale or foreign approval")
        self.approval = (owner, revision, wire(requested.model_dump()))

    def execute(self, owner: str, call: Call, key: str) -> Result:
        s = self.state
        denied = Result(status="denied")
        if owner != s.owner:
            return denied
        name = call.name
        args = call.arguments.model_dump()
        payload = wire(call.model_dump())
        if name == "list_services":
            return Result(
                status="services", services=["dental", "vision", "physio", "skin"]
            )
        ref = args.get("ref", s.next_ref)
        existing = s.bookings.get(ref)
        if name == "lookup_booking":
            if not existing or existing.owner != owner:
                return Result(status="unknown")
            return Result(status="found", ref=ref, slot=existing.slot.model_copy())
        if name == "check_availability":
            self.checked = None
            self.approval = None
            if s.fault == "timeout":
                s.fault = None
                return Result(status="timeout")
            slot = Slot.model_validate(args)
            if slot not in s.inventory or any(
                b.slot == slot for b in s.bookings.values()
            ):
                return Result(status="busy", slot=slot)
            self.checked = slot
            return Result(status="available", slot=slot.model_copy())
        if not key:
            return denied
        if key in self.ledger:
            old, replayed = self.ledger[key]
            return replayed.model_copy(deep=True) if old == payload else denied
        if self.approval != (owner, self.revision, payload):
            return denied
        self.approval = None
        if name in ("cancel_booking", "reschedule_booking") and (
            not existing or existing.owner != owner
        ):
            return denied
        if name == "create_booking" and existing:
            return Result(status="conflict")
        if name in ("create_booking", "reschedule_booking"):
            slot = Slot(service=args["service"], at=args["at"])
            if slot != self.checked:
                return denied
            self.checked = None
            if (
                slot not in s.inventory
                or any(b.slot == slot for b in s.bookings.values())
                or s.fault == "conflict"
            ):
                if s.fault == "conflict":
                    s.fault = None
                    if slot in s.inventory:
                        s.inventory.remove(slot)
                return Result(status="conflict")
            if s.fault == "invalid":
                s.fault = None
                return Result(status="invalid")
            s.bookings[ref] = Booking(owner=owner, slot=slot)
            result = Result(
                status="created" if name == "create_booking" else "moved",
                slot=slot.model_copy(),
                ref=ref,
            )
        elif name == "cancel_booking":
            del s.bookings[ref]
            result = Result(status="cancelled", ref=ref)
        else:
            s.handoff = True
            result = Result(status="queued")
        result.receipt = (
            "R" + sha256(wire([owner, key, payload]).encode()).hexdigest()[:12]
        )
        s.receipts[key] = result.receipt
        self.ledger[key] = (payload, result.model_copy(deep=True))
        if s.fault == "lost_reply":
            s.fault = None
            return Result(status="timeout")
        return result
