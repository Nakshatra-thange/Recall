from typing import Annotated, Any, TypedDict


def history(a: list[str], b: list[str]) -> list[str]:
    return (a + b)[-20:]


class State(TypedDict):
    user_id: str
    thread_id: str
    request_id: str
    messages: Annotated[list[str], history]
    today: str
    intent: str
    trip: dict[str, Any]
    missing: list[str]
    results: list[dict[str, Any]]
    selected: str | None
    tool: str
    args: dict[str, Any]
    tool_status: str
    error: str
    retries: int
    calls: int
    steps: int
    response: str
    status: str
    event: dict[str, Any]
    inherited: list[str]
