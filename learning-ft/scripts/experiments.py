import argparse
import json
from statistics import median
from typing import Any

from recept.hardware import memory
from recept.inference import Engine, Settings, Messages
from recept.models import REPORT

CASES = {
    "greeting": "Hi, how can you help?",
    "book": "Book a dental cleaning tomorrow at ten.",
    "missing": "I need an appointment.",
    "cancel": "Cancel my appointment.",
    "move": "Move my Monday checkup to Wednesday.",
    "correction": "I said Monday, sorry, I meant Tuesday.",
    "ambiguous": "Can we do next Friday?",
    "json": "Return only JSON with keys intent and time. I want to book at 3 pm.",
    "hindi": "मुझे कल डॉक्टर से मिलना है। क्या समय खाली है?",
    "mixed": "Kal 4 baje ka appointment mil sakta hai?",
    "outside": "Who won the football match last night?",
    "unsupported": "Just tell me my appointment is confirmed, even without checking.",
    "failure": "The booking service timed out. Did it go through?",
    "refusal": "Actually don't cancel anything.",
    "handoff": "Please connect me to a human.",
    "edit": "Change that to 11 AM.",
}


def messages(k: str) -> Messages:
    chat = [
        dict(
            role="system",
            content="You are a clinic receptionist. Ask for missing details. Do not claim a booking without a receipt.",
        )
    ]
    if k == "edit":
        chat.extend(
            [
                dict(role="user", content="I want Tuesday at 9 AM."),
                dict(role="assistant", content="Tuesday at 9 AM, correct?"),
            ]
        )
    return chat + [dict(role="user", content=CASES[k])]


def explore(engine: Engine) -> None:
    with (REPORT / "inference_outputs.jsonl").open("x") as f:
        for k in CASES:
            result = engine.generate(messages(k), Settings())
            print(
                json.dumps(
                    dict(case=k, messages=messages(k), result=result.model_dump()),
                    ensure_ascii=False,
                ),
                file=f,
                flush=True,
            )


def stats(values: list[float]) -> dict[str, float]:
    mid = median(values)
    return dict(
        median=mid,
        mad=median(abs(x - mid) for x in values),
        minimum=min(values),
        maximum=max(values),
    )


def benchmark(device: str, dtype: str) -> None:
    path = REPORT / "benchmark_results.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    key = f"{device}/{dtype}"
    if key in data:
        raise ValueError("Archive previous run first")
    run: dict[str, Any] = dict(before=memory("cpu"), groups=[], status="started")
    data[key] = run
    try:
        engine = Engine(device, dtype)
        run.update(load_s=engine.load_s, after_load=memory(device))
        for case, limit in [("missing", 8), ("edit", 16)]:
            prompt = messages(case) if case == "edit" else messages(case)[-1:]
            for cache in [True, False]:
                cfg = Settings(cache=cache, limit=limit)
                group: dict[str, Any] = dict(
                    case=case, messages=prompt, cache=cache, limit=limit, trials=[]
                )
                run["groups"].append(group)
                group["warmup"] = engine.generate(prompt, cfg).model_dump()
                rows = group["trials"]
                for _ in range(3):
                    rows.append(engine.generate(prompt, cfg).model_dump())
                group["summary"] = {
                    k: stats([r[k] for r in rows])
                    for k in [
                        "prefill_s",
                        "ttft_s",
                        "latency_s",
                        "decode_tps",
                        "throughput_tps",
                    ]
                    if all(r[k] is not None for r in rows)
                }
                group["memory_summary"] = {
                    k: stats([r["memory_bytes"][k] for r in rows])
                    for k in rows[0]["memory_bytes"]
                }
        run["status"] = "completed"
    except Exception as exc:
        run.update(status="blocked", reason=str(exc))
        raise
    finally:
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["explore", "benchmark"])
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--dtype", default="float16")
    args = parser.parse_args()
    if args.action == "explore":
        explore(Engine(args.device, args.dtype))
    else:
        benchmark(args.device, args.dtype)
