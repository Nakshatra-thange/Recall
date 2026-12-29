from typing import Literal, Any
from recept.tools import Record, Call, Result, TOOLS
from recept.backend import State


class Message(Record):
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    call_id: str | None = None


class Dialogue(Record):
    revision: int = 0
    service: str | None = None
    at: str | None = None
    ref: str | None = None
    hour: int | None = None
    checked: bool = False
    approved: bool = False


class Conversation(Record):
    schema_version: Literal["2.0"] = "2.0"
    conversation_id: str
    scenario_family: str
    scenario_group_id: str
    template_id: str
    split: Literal["train", "validation", "test", "challenge"]
    language: Literal["en", "hi", "mixed"]
    difficulty: Literal["easy", "medium", "hard"]
    provenance: dict[str, str]
    generation_seed: int
    initial_backend_state: State
    system_instructions: str
    available_tools: dict[str, dict[str, Any]] = TOOLS
    messages: list[Message]
    expected_dialogue_states: list[Dialogue]
    expected_tool_calls: list[Call]
    expected_tool_results: list[Result]
    expected_final_backend_state: State
    expected_outcome: str
    validation_status: Literal["candidate", "automated_pass"]
    events: list[str]
    variant: int
