from contextvars import ContextVar
from time import perf_counter

timeline: ContextVar[dict[str, float] | None] = ContextVar("timeline", default=None)


def mark(name: str) -> None:
    data = timeline.get()
    if data is not None:
        data.setdefault(name, perf_counter())


pairs = {
    "asr_finalization": ("end", "final"),
    "endpoint": ("end", "decision"),
    "memory": ("memory_start", "memory_end"),
    "context": ("context_start", "context_end"),
    "graph": ("graph_start", "graph_end"),
    "llm_ttft": ("llm_start", "llm_token"),
    "tool": ("tool_start", "tool_end"),
    "tts": ("tts_start", "frame"),
    "first_audio": ("decision", "frame"),
    "barge_detection": ("barge", "detected"),
    "playback_stop": ("detected", "stop"),
}


def durations(data: dict[str, float]) -> dict[str, float]:
    return {
        k: round((data[b] - data[a]) * 1000, 3)
        for k, (a, b) in pairs.items()
        if a in data and b in data
    }
