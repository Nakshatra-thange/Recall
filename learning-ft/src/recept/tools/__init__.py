"""Strict public wire types. Identity, approval and retry key are server inputs."""

from typing import Literal, Annotated, get_args, cast
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
import json


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Empty(Record):
    pass


class Slot(Record):
    service: Literal["dental", "vision", "physio", "skin"]
    at: str = Field(
        pattern=r"^2027-01-(?:0[5-9]|[12][0-9]|3[01])T(?:09|10|11|1[4-7]):00$"
    )


class Ref(Record):
    ref: str = Field(pattern=r"^B[0-9]{5}$")


class Move(Slot, Ref):
    pass


class ListServices(Record):
    name: Literal["list_services"]
    arguments: Empty


class Check(Record):
    name: Literal["check_availability"]
    arguments: Slot


class Create(Record):
    name: Literal["create_booking"]
    arguments: Slot


class Lookup(Record):
    name: Literal["lookup_booking"]
    arguments: Ref


class Reschedule(Record):
    name: Literal["reschedule_booking"]
    arguments: Move


class Cancel(Record):
    name: Literal["cancel_booking"]
    arguments: Ref


class Handoff(Record):
    name: Literal["request_human_handoff"]
    arguments: Empty


Call = Annotated[
    ListServices | Check | Create | Lookup | Reschedule | Cancel | Handoff,
    Field(discriminator="name"),
]
CALL: TypeAdapter[Call] = TypeAdapter(Call)


class Result(Record):
    status: Literal[
        "services",
        "available",
        "busy",
        "found",
        "unknown",
        "created",
        "moved",
        "cancelled",
        "queued",
        "timeout",
        "invalid",
        "conflict",
        "denied",
    ]
    slot: Slot | None = None
    ref: str | None = None
    receipt: str | None = None
    services: list[str] | None = None


def wire(obj: object) -> str:
    return json.dumps(
        obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False
    )


TOOLS = {
    get_args(cls.model_fields["name"].annotation)[0]: cast(
        type[Record], cls.model_fields["arguments"].annotation
    ).model_json_schema()
    for cls in (ListServices, Check, Create, Lookup, Reschedule, Cancel, Handoff)
}
