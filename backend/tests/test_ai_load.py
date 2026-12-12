"""Event-day load on the AI: 100+ people press the same button in the same minute. Each waits their turn for an AI
slot (first come, first served), and an attempt that fails (a vendor error, an answer that fails the tool's checks)
is tried again before anyone sees "busy". Only what can't be helped by waiting fails, and gives the go back."""
import asyncio

import httpx
import pytest
from conftest import login, qa_login

import llm
from core.settings import settings

SNAP = {"experiences": ["Supply chain", "Team leadership"]}


def _used(c, meter="start"):
    return c.get("/api/me/plan").json()["limits"][meter]["used"]


def test_one_failed_attempt_is_tried_again_and_the_member_never_sees_it(seeded_client, monkeypatch):
    c = seeded_client
    qa_login(c, plan="free")
    real, calls = llm.complete_json, {"n": 0}

    async def flaky(**kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise llm.LLMError("AI call failed: OverloadedError")
        return await real(**kw)
    monkeypatch.setattr(llm, "complete_json", flaky)
    r = c.post("/api/start/snapshot", json=SNAP)
    assert r.status_code == 200, r.text
    assert calls["n"] == 2 and _used(c) == 1                     # counted once


def test_what_waiting_cannot_fix_is_not_retried(seeded_client, monkeypatch):
    c = seeded_client
    qa_login(c, plan="free")
    calls = {"n": 0}

    async def capped(**kw):
        calls["n"] += 1
        raise llm.LLMError("AI spend cap reached", retry=False)
    monkeypatch.setattr(llm, "complete_json", capped)
    r = c.post("/api/start/snapshot", json=SNAP)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "ai_busy"
    assert calls["n"] == 1 and _used(c) == 0


def test_the_spend_cap_is_told_apart_from_a_rate_limit():
    class Capped(Exception):
        body = {"type": "error", "error": {"type": "rate_limit_error", "details": {"error_code": "enforced_spend_limit_reached"}}}

    class Limited(Exception):
        body = {"type": "error", "error": {"type": "rate_limit_error", "details": {"error_code": "ramp_limit_exceeded"}}}
    assert llm.vendor_error("t", Capped()).retry is False
    assert llm.vendor_error("t", Limited()).retry is True
    assert llm.vendor_error("t", ValueError("x")).retry is True


def test_a_members_call_waits_its_turn_longer_than_background_work(monkeypatch):
    monkeypatch.setenv("LLM_MAX_CONCURRENCY", "1")
    monkeypatch.setenv("LLM_QUEUE_WAIT_S", "0.05")
    monkeypatch.setenv("LLM_MEMBER_QUEUE_WAIT_S", "5")

    async def scenario():
        async def slow():
            await asyncio.sleep(0.3)
            return "ok"
        hold = asyncio.create_task(llm._guarded(slow, "first"))
        await asyncio.sleep(0.01)
        with pytest.raises(llm.LLMError) as e:                       # background: gives up after 0.05 s
            await llm._guarded(slow, "background")
        assert e.value.retry is False
        with llm.member_request():                                   # a member: waits for the slot
            assert await llm._guarded(slow, "member") == "ok"
        await hold
    asyncio.run(scenario())


@pytest.mark.parametrize("people", [150])
def test_150_people_press_niche_snapshot_at_once_and_all_get_a_result(seeded_client, monkeypatch, people):
    """5 AI slots, answers taking 0.1-0.3 s, and 20% of AI calls failing like a vendor error: everybody still gets
    their snapshot, counted once each."""
    c = seeded_client
    cookies = []
    for i in range(people):
        c.cookies.clear()
        login(c, phone=f"98{i:08d}", name=f"Attendee {i}")
        cookies.append(dict(c.cookies))
    monkeypatch.setenv("LLM_MAX_CONCURRENCY", "5")
    monkeypatch.setenv("LLM_FAKE_LATENCY_MS", "200")
    monkeypatch.setenv("LLM_FAKE_FAIL_PCT", "20")
    monkeypatch.setenv("LLM_TOOL_ATTEMPTS", "6")    # 20% failing: 6 attempts all fail for 1 in 15,625 people
    app = c.app

    async def everyone():
        transport = httpx.ASGITransport(app=app)

        async def one(ck):
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver", cookies=ck) as h:
                r = await h.post("/api/start/snapshot", json=SNAP)
                return r.status_code, r.text[:200]
        return await asyncio.gather(*(one(ck) for ck in cookies))
    results = asyncio.run(everyone())
    bad = [r for r in results if r[0] != 200]
    assert not bad, f"{len(bad)} of {people} failed, e.g. {bad[:3]}"
    assert settings.llm.max_concurrency == 5
    c.cookies.clear()
    c.cookies.update(cookies[0])
    assert _used(c) == 1
