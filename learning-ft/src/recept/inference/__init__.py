from typing import Any
from time import perf_counter
import torch
from pydantic import BaseModel, ConfigDict, Field
from recept.models import PRIMARY, SPEC, load
from recept.hardware import guard, memory, sync

Messages = list[dict[str, str]]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    limit: int = Field(default=32, ge=1, le=64)
    sample: bool = False
    temperature: float = Field(default=1.0, gt=0, le=10)
    top_k: int = Field(default=0, ge=0, le=SPEC.vocab)
    top_p: float = Field(default=1.0, gt=0, le=1)
    seed: int = Field(default=17, ge=0, le=2**32 - 1)
    cache: bool = True


class GenerationResult(BaseModel):
    text: str
    ids: list[int]
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model_id: str = PRIMARY
    revision: str = SPEC.revision
    device: str
    dtype: str
    config: Settings
    finish_reason: str
    latency_s: float
    prefill_s: float
    ttft_s: float
    decode_tps: float | None
    throughput_tps: float
    memory_bytes: dict[str, int]


def format_chat(
    tok: Any, messages: Messages, tools: list[dict[str, Any]] | None = None
) -> str:
    if not messages or messages[-1]["role"] != "user":
        raise ValueError("Expected final user")
    for i, m in enumerate(messages):
        if m["role"] not in ("user", "assistant", "system") or (
            i and m["role"] == "system"
        ):
            raise ValueError("Invalid role")
        if any(t in m["content"] for t in tok.all_special_tokens):
            raise ValueError("Reserved delimiter in message")
    return str(
        tok.apply_chat_template(
            messages, tools=tools, tokenize=False, add_generation_prompt=True
        )
    )


def probabilities(scores: Any, c: Settings) -> Any:
    x = scores.float().cpu() / c.temperature
    values, indices = x.sort(descending=True)
    if c.top_k:
        values[c.top_k :] = -torch.inf
    p = values.softmax(0)
    p = p / p.sum()
    if c.top_p < 1:
        values[p.cumsum(0) - p >= c.top_p] = -torch.inf
    weights = values.softmax(0)
    return torch.zeros_like(x).scatter(0, indices, weights / weights.sum())


def choose(scores: Any, c: Settings, rng: Any) -> int:
    if not c.sample:
        return int(scores.argmax().item())
    return int(torch.multinomial(probabilities(scores, c), 1, generator=rng).item())


def rate(n: int, first: float, last: float) -> float | None:
    return (n - 1) / (last - first) if n > 1 and last > first else None


def stopped(token: int, eos: list[int]) -> bool:
    return token in eos


class Engine:
    def __init__(self, device: str = "cpu", dtype: str = "auto"):
        self.model, self.tok, self.load_s = load(device, dtype)
        self.device = self.model.device.type
        self.dtype = str(self.model.dtype).split(".")[-1]
        self.eos = self.model.generation_config.eos_token_id

    def encode(self, messages: Messages) -> Any:
        text = format_chat(self.tok, messages)
        batch = self.tok(text, return_tensors="pt", add_special_tokens=False)
        if batch.input_ids.size(1) > 256:
            raise ValueError("Prompt exceeds 256 tokens")
        return batch.to(self.device)

    @torch.inference_mode()
    def generate(
        self, messages: Messages, generation_config: Settings
    ) -> GenerationResult:
        c = generation_config
        baseline = guard(self.device)
        rng = torch.Generator().manual_seed(c.seed)
        sync(self.device)
        start = perf_counter()
        batch = self.encode(messages)
        ids, mask = batch.input_ids, batch.attention_mask
        n = ids.size(1)
        tokens: list[int] = []
        past = None
        first = prefill = last = 0.0
        sync(self.device)
        before = perf_counter()
        for step in range(c.limit):
            if step and step % 4 == 0:
                guard(self.device, baseline)
            out = self.model(
                input_ids=ids,
                attention_mask=mask,
                past_key_values=past,
                use_cache=c.cache,
                logits_to_keep=1,
            )
            if step == 0:
                sync(self.device)
                prefill = perf_counter() - before
            token = choose(out.logits[0, -1], c, rng)
            sync(self.device)
            last = perf_counter()
            if step == 0:
                first = last
            tokens.append(token)
            past = out.past_key_values if c.cache else None
            del out
            if stopped(token, self.eos):
                break
            nxt = ids.new_tensor([[token]])
            ids = nxt if c.cache else torch.cat((ids, nxt), dim=1)
            mask = torch.cat((mask, mask.new_ones((1, 1))), dim=1)
        guard(self.device, baseline)
        text = self.tok.decode(
            tokens, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )
        sync(self.device)
        elapsed = perf_counter() - start
        return GenerationResult(
            text=text,
            ids=tokens,
            prompt_tokens=n,
            completion_tokens=len(tokens),
            total_tokens=n + len(tokens),
            device=self.device,
            dtype=self.dtype,
            config=c,
            finish_reason="eos" if stopped(tokens[-1], self.eos) else "length",
            latency_s=elapsed,
            prefill_s=prefill,
            ttft_s=first - start,
            decode_tps=rate(len(tokens), first, last),
            throughput_tps=len(tokens) / elapsed,
            memory_bytes=memory(self.device),
        )
