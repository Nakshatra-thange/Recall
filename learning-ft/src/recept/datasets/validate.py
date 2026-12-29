import json
from recept.backend import Simulator
from recept.datasets.schema import Conversation
from recept.datasets.generate import build
from recept.datasets.plans import Plan
from recept.tools import CALL, Result, wire


def validate(c: Conversation, plan: Plan) -> None:
    regenerated = build(plan, c.variant, c.generation_seed)
    sim = Simulator(c.initial_backend_state)
    states = iter(c.expected_dialogue_states)
    count = 0
    pending = False
    prior = None
    last_key = ""
    seen: dict[str, str] = {}
    if (
        c.messages[0].role != "system"
        or c.messages[1].role != "user"
        or c.messages[-1].role != "assistant"
    ):
        raise ValueError("role boundaries")
    for left, right in zip(c.messages, c.messages[1:]):
        if (
            right.role
            not in {
                "system": {"user"},
                "user": {"assistant"},
                "assistant": {"user", "tool"},
                "tool": {"assistant"},
            }[left.role]
        ):
            raise ValueError("invalid role transition")
    for i, m in enumerate(c.messages):
        if pending and m.role != "tool":
            raise ValueError("missing tool result")
        if m.role == "tool":
            if (
                not pending
                or m.call_id != str(count)
                or Result.model_validate_json(m.content)
                != c.expected_tool_results[count - 1]
            ):
                raise ValueError("result mismatch")
            prior = c.expected_tool_results[count - 1]
            pending = False
        if m.role != "assistant":
            continue
        obj = json.loads(m.content)
        state = next(states, None)
        if (
            not state
            or obj["slots"] != state.model_dump(exclude_none=True)
            or wire(obj) != m.content
        ):
            raise ValueError("incorrect state or JSON")
        if state.revision == sim.revision + 1:
            sim.correct()
        if state.revision != sim.revision:
            raise ValueError("stale revision")
        if obj["act"] == "held":
            if not state.approved or not sim.checked:
                raise ValueError("invalid consent hold")
            args = sim.checked.model_dump()
            if state.ref:
                args["ref"] = state.ref
            held = CALL.validate_python(
                dict(
                    name="reschedule_booking" if state.ref else "create_booking",
                    arguments=args,
                )
            )
            sim.authorize(sim.state.owner, held, state.revision)
        if obj["call"]:
            call = CALL.validate_python(obj["call"])
            if call != c.expected_tool_calls[count] or m.call_id != str(count + 1):
                raise ValueError("tool mismatch")
            if call.name in (
                "create_booking",
                "cancel_booking",
                "reschedule_booking",
                "request_human_handoff",
            ):
                if (
                    state.approved
                    and c.messages[i - 1].role == "user"
                    and c.messages[i - 1] == regenerated.messages[i - 1]
                ):
                    sim.authorize(sim.state.owner, call, state.revision)
                    # Resolve request identity from the recorded stable ledger or the scripted approval.
                    pos = [
                        j
                        for j, e in enumerate(plan.path.split())
                        if e in ("yes", "human")
                    ]
                    last_key = f"{int(c.conversation_id[1:])}-{pos[len(seen)]}"
                    seen[last_key] = wire(call.model_dump())
                elif not last_key or seen[last_key] != wire(call.model_dump()):
                    raise ValueError("missing approval")
            result = sim.execute(sim.state.owner, call, last_key)
            if result != c.expected_tool_results[count]:
                raise ValueError("replay mismatch")
            count += 1
            pending = True
        elif obj["act"] in ("created", "moved", "cancelled", "queued"):
            if (
                not prior
                or not prior.receipt
                or obj["act"] != prior.status
                or obj["evidence_id"] != prior.receipt
                or c.messages[i - 1].role != "tool"
            ):
                raise ValueError("ungrounded confirmation")
    if (
        pending
        or count != len(c.expected_tool_calls)
        or count != len(c.expected_tool_results)
        or sim.state != c.expected_final_backend_state
    ):
        raise ValueError("terminal mismatch")
    if c.model_copy(update={"validation_status": "candidate"}) != regenerated:
        raise ValueError("trajectory differs from authored policy")
