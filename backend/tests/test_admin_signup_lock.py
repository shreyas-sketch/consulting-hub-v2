"""Admin › Members: lock every free member who signed up on one IST day, and undo it."""
from datetime import datetime, timezone

from conftest import login, qa_login, run

DAY = "2026-12-10"
IN_DAY = datetime(2026, 12, 10, 5, 0, tzinfo=timezone.utc)           # 10:30 IST on the 10th
EARLY_IST = datetime(2026, 12, 9, 19, 0, tzinfo=timezone.utc)        # 00:30 IST on the 10th (still the 10th in India)
DAY_BEFORE = datetime(2026, 12, 9, 18, 0, tzinfo=timezone.utc)       # 23:30 IST on the 9th


def _member(client, mdb, phone, name, at):
    login(client, phone=phone, name=name)
    run(mdb.users.update_one({"phone": f"+91{phone}"}, {"$set": {"created_at": at}}))
    return str(run(mdb.users.find_one({"phone": f"+91{phone}"}))["_id"])


def test_lock_free_signups_of_one_day_and_undo(client, mdb):
    a = _member(client, mdb, "9876500001", "Free One", IN_DAY)
    b = _member(client, mdb, "9876500002", "Free Early", EARLY_IST)
    paid = _member(client, mdb, "9876500003", "Paid One", IN_DAY)
    run(mdb.plan_grants.insert_one({"user_id": paid, "plan": "member", "ends_at": datetime(2030, 1, 1, tzinfo=timezone.utc)}))
    _member(client, mdb, "9876500004", "Day Before", DAY_BEFORE)
    by_hand = _member(client, mdb, "9876500005", "Revoked By Hand", IN_DAY)

    qa_login(client, role="admin")
    client.post(f"/api/admin/users/{by_hand}/status", json={"status": "revoked"})
    p = client.get("/api/admin/users/signup-lock", params={"date": DAY}).json()
    assert {r["id"] for r in p["free"]} == {a, b}
    assert p["paid_skipped"] == 1 and p["already_locked"] == 1 and p["locked_by_this"] == 0

    r = client.post("/api/admin/users/signup-lock", json={"date": DAY, "ids": [a, b, paid]})
    assert r.status_code == 200 and r.json()["locked"] == 2 and r.json()["free"] == [] and r.json()["locked_by_this"] == 2
    assert run(mdb.users.find_one({"_id": run(mdb.users.find_one({"name": "Paid One"}))["_id"]}))["status"] == "active"
    assert client.post("/api/admin/users/signup-lock", json={"date": DAY, "ids": [a]}).status_code == 400

    qa_login(client, phone="9876500001")  # a locked member can't get in (a second OTP would wait 30 s)
    assert client.get("/api/auth/me").status_code in (401, 403)

    qa_login(client, role="admin")
    u = client.post("/api/admin/users/signup-unlock", json={"date": DAY}).json()
    assert u["unlocked"] == 2 and {r["id"] for r in u["free"]} == {a, b}
    assert run(mdb.users.find_one({"name": "Revoked By Hand"}))["status"] == "revoked"   # hand revokes stay


def test_signup_lock_is_admin_only(client):
    login(client)
    assert client.get("/api/admin/users/signup-lock", params={"date": DAY}).status_code == 403
    assert client.post("/api/admin/users/signup-lock", json={"date": DAY, "ids": []}).status_code == 403
