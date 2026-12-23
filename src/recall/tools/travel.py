import asyncio
from datetime import date
from typing import Any

from langchain_core.tools import StructuredTool
from langgraph.prebuilt import ToolNode
from pydantic import Field, model_validator

from recall.domain.travel import City, Schema, Time


class Search(Schema):
    origin: City
    destination: City
    travel_date: str
    passengers: int | None = Field(None, ge=1, le=9)
    departure: Time | None = None
    budget: int | None = Field(None, gt=0)

    @model_validator(mode="after")
    def validate_route(self) -> "Search":
        date.fromisoformat(self.travel_date)
        if self.origin == self.destination:
            raise ValueError("same city")
        return self


class Lookup(Schema):
    itinerary_id: str = Field(pattern=r"^[FT][12]$")


class Option(Lookup):
    price_inr: int = Field(gt=0)
    departure: Time
    available: bool


class Result(Schema):
    options: list[Option]


schemas: dict[str, type[Schema]] = {
    "search_flights": Search,
    "search_trains": Search,
    "get_flight_details": Lookup,
    "get_train_details": Lookup,
    "check_availability": Lookup,
}


class Temporary(Exception):
    pass


def retryable(exc: Exception) -> bool:
    return isinstance(exc, (Temporary, TimeoutError))


def registry(faults: list[str]) -> ToolNode:
    def make(name: str, schema: type[Schema]) -> StructuredTool:
        async def run(**args: Any) -> str:
            fault = faults.pop(0) if faults else ""
            if fault == "timeout":
                await asyncio.sleep(10)
            if fault == "temporary":
                raise Temporary()
            if fault == "permanent":
                raise ValueError()
            if fault == "malformed":
                return "{}"
            ids = (
                [args["itinerary_id"]]
                if "itinerary_id" in args
                else [("F" if "flight" in name else "T") + i for i in "12"]
            )
            rows = []
            for code in ids:
                price = (
                    (3000 if code.startswith("F") else 800)
                    + 100 * int(code[1])
                    + (500 if fault == "changed" else 0)
                )
                if fault == "empty" or (
                    args.get("budget") is not None and price > args["budget"]
                ):
                    continue
                rows.append(
                    Option(
                        itinerary_id=code,
                        price_inr=price,
                        departure=args.get("departure")
                        or ("morning" if code.endswith("1") else "evening"),
                        available=fault != "unavailable",
                    )
                )
            return Result(options=rows).model_dump_json()

        return StructuredTool.from_function(
            coroutine=run,
            name=name,
            args_schema=schema,
            description="Simulated read-only travel data",
        )

    return ToolNode([make(n, s) for n, s in schemas.items()], handle_tool_errors=False)
