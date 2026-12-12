"""Claude calls behind one helper, with a deterministic fake for tests and QA.

    await complete_json(task="niche_snapshot", system=..., prompt=..., fake=lambda: {...})

Every caller passes `fake`: the shape the feature expects, built from the same inputs,
so QA mode and tests run with no key and no network. Live mode asks for JSON only and
parses the first JSON object in the reply.

Models (env): LLM_MODEL_FAST (default claude-haiku-5-5), LLM_MODEL_STRONG
(claude-sonnet-5-5), LLM_MODEL_VISION (claude-opus-5-5).
Output room (env): LLM_MAX_OUTPUT_TOKENS (default 15,000) for every tool and every call shape; the max_tokens a
caller passes is ignored (see out_tokens).
"""
from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import random
import re
import time
from contextlib import contextmanager
from typing import Any, Callable, Optional

from core.settings import settings
from core.vendors import vendor_mode

log = logging.getLogger("llm")

MODELS = {
    "fast": lambda: settings.llm.model("fast"),
    "strong": lambda: settings.llm.model("strong"),
    "vision": lambda: settings.llm.model("vision"),
}


class LLMError(RuntimeError):
    """retry=False: trying again soon can't help (the AI isn't set up, the account's monthly spend cap is reached, or the
    call already waited its full turn in the queue)."""

    def __init__(self, msg: str = "", retry: bool = True):
        super().__init__(msg)
        self.retry = retry


# Concurrency guard (load test, 3 Nov): a webinar puts hundreds of people on X-Ray / Ask at the same second.
# At most LLM_MAX_CONCURRENCY (48) calls are in flight per worker; the rest queue for a slot, first come first served
# (asyncio's semaphore wakes waiters in order). Background work waits up to LLM_QUEUE_WAIT_S (15 s) or its own
# `queue_wait`, then fails fast. A tool a member pressed (anything run through features.common.run_metered) waits
# up to LLM_MEMBER_QUEUE_WAIT_S (150 s): at an event 100+ people press the same button in the same minute, and a
# longer wait in line beats "busy". Each call has a hard time budget (time_budget). Anthropic's own 429 (rate and ramp
# limits) and 529 (overloaded) are retried by the SDK, LLM_MAX_RETRIES (4) times, waiting as long as retry-after says.
_SEM: dict = {"sem": None, "n": None}
_MEMBER = contextvars.ContextVar("llm_member_request", default=False)


@contextmanager
def member_request():
    """Calls made inside wait in line as long as a member's own request may (LLM_MEMBER_QUEUE_WAIT_S)."""
    token = _MEMBER.set(True)
    try:
        yield
    finally:
        _MEMBER.reset(token)


def _wait_kw(queue_wait: Optional[float]) -> dict:
    """Pass queue_wait on to _guarded only when the caller set it (keeps _guarded's 3-argument call shape)."""
    return {"queue_wait": queue_wait} if queue_wait else {}


def _sem() -> asyncio.Semaphore:
    n = settings.llm.max_concurrency
    if _SEM["sem"] is None or _SEM["n"] != n:
        _SEM["sem"], _SEM["n"] = asyncio.Semaphore(n), n
    return _SEM["sem"]


async def _guarded(coro_fn, task: str, timeout: Optional[float] = None, queue_wait: Optional[float] = None):
    sem = _sem()
    wait = queue_wait or settings.llm.queue_wait_s
    if _MEMBER.get():
        wait = max(wait, settings.llm.member_queue_wait_s)
    t0 = time.monotonic()
    try:
        await asyncio.wait_for(sem.acquire(), timeout=wait)
    except (asyncio.TimeoutError, TimeoutError):
        log.warning("LLM task %s: queue full after %.0f s, using fallback", task, wait)
        raise LLMError("AI is busy right now.", retry=False)
    waited = time.monotonic() - t0
    if waited > 5:
        log.info("LLM task %s waited %.1f s in the queue", task, waited)
    try:
        limit = timeout or settings.llm.timeout_s
        return await asyncio.wait_for(coro_fn(), timeout=limit)
    except (asyncio.TimeoutError, TimeoutError):
        log.warning("LLM task %s timed out", task)
        raise LLMError("AI took too long.")
    finally:
        sem.release()


def out_tokens(_requested: Optional[int] = None) -> int:
    """Output room for every AI answer: one setting for all tools, LLM_MAX_OUTPUT_TOKENS (default 15,000).
    Capped at 21,000: the Anthropic SDK refuses non-streaming calls above about 21,300 (expected time > 10 minutes).
    The max_tokens a tool passes is ignored on purpose. It is a ceiling: Anthropic bills the tokens actually written,
    and an answer cut off half-way can't be used at all (the member saw "AI is busy")."""
    return settings.llm.max_output_tokens


def time_budget(max_tokens: int, timeout: Optional[float] = None) -> float:
    """Seconds a call may take. A long answer from the strong model streams at roughly 30-60 tokens a second, so a
    flat 45 s cut off long briefings and scripts half-way (they then worked on the retry). The budget grows with
    the answer's length: LLM_TIMEOUT_S at least, plus about a second per 30 tokens, at most 180 s."""
    if timeout:
        return timeout
    return min(180.0, max(settings.llm.timeout_s, 20 + max_tokens / 30))


async def _call_text(*, model: str, max_tokens: int, system: str, content) -> str:
    resp = await _client().messages.create(model=MODELS[model](), max_tokens=max_tokens, system=system,
                                           messages=[{"role": "user", "content": content}])
    if getattr(resp, "stop_reason", None) == "max_tokens":
        log.warning("LLM reply cut at max_tokens=%s (model %s); raise LLM_MAX_OUTPUT_TOKENS", max_tokens, model)
    return "".join(getattr(b, "text", "") for b in resp.content)


def mode() -> str:
    return vendor_mode("anthropic")


_CLIENT: dict = {"c": None}


def _client():
    """One shared client per worker (connection pooling) instead of a new one per call. The SDK retries 429 (rate and
    ramp limits), 529 (overloaded), 5xx and dropped connections itself, with backoff and the server's retry-after."""
    if _CLIENT["c"] is None:
        import anthropic
        _CLIENT["c"] = anthropic.AsyncAnthropic(api_key=settings.llm.api_key, max_retries=settings.llm.max_retries)
    return _CLIENT["c"]


def vendor_error(task: str, e: Exception) -> LLMError:
    """An Anthropic error after the SDK's own retries, as an LLMError. The monthly spend cap can't be retried (the
    429 says so in error.details.error_code): it is logged as an error, because every AI tool stops until it's raised."""
    body = getattr(e, "body", None)
    err = body.get("error", body) if isinstance(body, dict) else {}
    code = ((err or {}).get("details") or {}).get("error_code") if isinstance(err, dict) else None
    if code == "enforced_spend_limit_reached":
        log.error("LLM task %s: Anthropic monthly spend cap reached; every AI tool fails until it is raised", task)
        return LLMError("AI spend cap reached", retry=False)
    log.warning("LLM task %s failed: %s", task, e)
    return LLMError(f"AI call failed: {type(e).__name__}")


def _parse(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if m:
        text = m.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise LLMError("no JSON in reply")
    return json.loads(text[start:end + 1])


async def complete_json(*, task: str, system: str, prompt: str, fake: Callable[[], Any], model: str = "fast",
                        max_tokens: int = 1200, images: Optional[list[tuple[str, bytes]]] = None,
                        fallback_on_error: bool = False, timeout: Optional[float] = None,
                        queue_wait: Optional[float] = None) -> dict:
    """images: [(media_type, bytes)] for vision tasks. fallback_on_error: return fake() instead of raising.
    timeout: seconds for this call (default LLM_TIMEOUT_S, 45); long documents pass more.
    queue_wait: seconds to wait for a free slot before "busy" (default LLM_QUEUE_WAIT_S, 15)."""
    try:
        return await _complete_json(task=task, system=system, prompt=prompt, fake=fake, model=model,
                                    max_tokens=max_tokens, images=images, timeout=timeout, queue_wait=queue_wait)
    except LLMError:
        if fallback_on_error:
            return fake()
        raise


async def _fake_with_latency(fake: Callable[[], Any], task: str, queue_wait: Optional[float] = None):
    """LLM_FAKE_LATENCY_MS (load tests only): make fake answers take as long as real ones and go through the
    same concurrency guard, so a load test shows what the real Anthropic latency does to queues."""
    ms = settings.llm.fake_latency_ms
    fail = settings.llm.fake_fail_pct
    if ms <= 0 and fail <= 0:
        return fake()

    async def slow():
        await asyncio.sleep(ms / 1000 * random.uniform(0.5, 1.5))
        if fail > 0 and random.random() * 100 < fail:
            raise LLMError("AI call failed: fake vendor error (LLM_FAKE_FAIL_PCT)")
        return fake()
    return await _guarded(slow, task, **_wait_kw(queue_wait))


async def _complete_json(*, task, system, prompt, fake, model, max_tokens, images, timeout=None, queue_wait=None) -> dict:
    max_tokens = out_tokens(max_tokens)
    m = mode()
    if m == "fake":
        return await _fake_with_latency(fake, task, queue_wait)
    if m == "off":
        raise LLMError("AI is not configured (ANTHROPIC_API_KEY).", retry=False)
    content: list = []
    for media, data in images or []:
        import base64
        content.append({"type": "image", "source": {"type": "base64", "media_type": media,
                                                    "data": base64.b64encode(data).decode()}})
    content.append({"type": "text", "text": prompt + "\n\nReply with one JSON object only."})
    try:
        text = await _guarded(lambda: _call_text(model=model, max_tokens=max_tokens, system=system, content=content), task,
                              time_budget(max_tokens, timeout), **_wait_kw(queue_wait))
    except LLMError:
        raise
    except Exception as e:  # noqa: BLE001
        raise vendor_error(task, e) from e
    try:
        return _parse(text)
    except (LLMError, ValueError) as e:
        log.warning("LLM task %s: reply was not JSON (%s)", task, e)
        raise LLMError("AI reply was not JSON") from e


async def complete_text(*, task: str, system: str, prompt: str, fake: Callable[[], str], model: str = "strong",
                        max_tokens: int = 1200, queue_wait: Optional[float] = None) -> str:
    max_tokens = out_tokens(max_tokens)
    m = mode()
    if m == "fake":
        return await _fake_with_latency(fake, task, queue_wait)
    if m == "off":
        raise LLMError("AI is not configured (ANTHROPIC_API_KEY).", retry=False)
    try:
        text = await _guarded(lambda: _call_text(model=model, max_tokens=max_tokens, system=system, content=prompt), task,
                              time_budget(max_tokens), **_wait_kw(queue_wait))
        return text.strip()
    except LLMError:
        raise
    except Exception as e:  # noqa: BLE001
        raise vendor_error(task, e) from e


async def complete_chat(*, task: str, system: str, messages: list[dict], fake: Callable[[], str],
                        model: str = "fast", max_tokens: int = 2048, timeout: Optional[float] = None,
                        queue_wait: Optional[float] = None) -> str:
    """Multi-turn chat: messages = [{"role": "user"|"assistant", "content": str}, ...] ending with a user turn.
    Returns the assistant's text. Same queue, timeout and fake rules as complete_json."""
    max_tokens = out_tokens(max_tokens)
    m = mode()
    if m == "fake":
        return await _fake_with_latency(fake, task, queue_wait)
    if m == "off":
        raise LLMError("AI is not configured (ANTHROPIC_API_KEY).", retry=False)
    msgs = [{"role": x["role"], "content": str(x["content"])} for x in messages if x.get("content")]

    async def call():
        resp = await _client().messages.create(model=MODELS[model](), max_tokens=max_tokens, system=system, messages=msgs)
        if getattr(resp, "stop_reason", None) == "max_tokens":    # a chat keeps what was written; the log says it was cut
            log.warning("LLM chat reply cut at max_tokens=%s (task %s, model %s); raise LLM_MAX_OUTPUT_TOKENS",
                        max_tokens, task, model)
        return "".join(getattr(b, "text", "") for b in resp.content)
    try:
        return (await _guarded(call, task, time_budget(max_tokens, timeout), **_wait_kw(queue_wait))).strip()
    except LLMError:
        raise
    except Exception as e:  # noqa: BLE001
        raise vendor_error(task, e) from e


async def complete_with_tools(*, task: str, system: str, prompt: str, tools: list[dict], model: str = "fast",
                              max_tokens: int = 1200, timeout: Optional[float] = None, max_continues: int = 2,
                              queue_wait: Optional[float] = None, tool_choice: Optional[dict] = None) -> dict:
    """One live call that uses Anthropic's server-side tools (web search, web fetch: the API runs them itself).

    Returns the reply as plain JSON, not SDK objects, so newer block types (web_search_tool_result,
    web_fetch_tool_result, …) reach the caller intact whatever SDK version is pinned:
        {"content": [every block of every turn, in order], "stop_reason": str, "usage": [usage of each turn]}
    A "pause_turn" stop (long tool turns) is continued by sending the assistant turn back unchanged, up to
    max_continues times. The whole exchange holds one slot of the concurrency guard and one timeout
    (default LLM_TIMEOUT_S). No fake here: the caller checks its own vendor switch first and keeps its own fake.
    Raises LLMError on any failure."""
    max_tokens = out_tokens(max_tokens)
    choice = {"tool_choice": tool_choice} if tool_choice else {}   # e.g. {"type": "tool", "name": "web_search"}

    async def call():
        msgs: list = [{"role": "user", "content": prompt}]
        blocks: list = []
        usage: list = []
        stop = None
        for _ in range(max(0, max_continues) + 1):
            raw = await _client().messages.with_raw_response.create(
                model=MODELS[model](), max_tokens=max_tokens, system=system, messages=msgs, tools=tools,
                **(choice if not blocks else {}))           # forcing applies to the first turn only
            data = raw.http_response.json() or {}
            blocks.extend(b for b in (data.get("content") or []) if isinstance(b, dict))
            usage.append(data.get("usage") or {})
            stop = data.get("stop_reason")
            if stop != "pause_turn":
                break
            msgs = [{"role": "user", "content": prompt}, {"role": "assistant", "content": list(blocks)}]
        return {"content": blocks, "stop_reason": stop, "usage": usage}
    try:
        return await _guarded(call, task, timeout, **_wait_kw(queue_wait))
    except LLMError:
        raise
    except Exception as e:  # noqa: BLE001
        err = vendor_error(task, e)
        raise (err if not err.retry else LLMError(f"AI call failed: {type(e).__name__}: {str(e)[:200]}")) from e
