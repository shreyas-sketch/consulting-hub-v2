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


def test_restore_revoked_signups_since_a_day_and_open_both_builders(client, mdb, monkeypatch):
    monkeypatch.delenv("PRESENTATION_FOR_ALL", raising=False)
    monkeypatch.delenv("WEBSITE_FOR_ALL", raising=False)
    locked = _member(client, mdb, "9876500011", "Day Locked", IN_DAY)
    later = _member(client, mdb, "9876500012", "Locked Later", datetime(2026, 12, 12, 6, 0, tzinfo=timezone.utc))
    by_hand = _member(client, mdb, "9876500013", "Revoked By Hand", EARLY_IST)
    before = _member(client, mdb, "9876500014", "Joined Before", DAY_BEFORE)
    fine = _member(client, mdb, "9876500015", "Never Locked", IN_DAY)

    qa_login(client, role="admin")
    client.post("/api/admin/users/signup-lock", json={"date": DAY, "ids": [locked]})
    client.post("/api/admin/users/signup-lock", json={"date": "2026-12-12", "ids": [later]})
    for uid in (by_hand, before):
        client.post(f"/api/admin/users/{uid}/status", json={"status": "revoked"})

    p = client.get("/api/admin/users/restore-since", params={"date": DAY}).json()
    rows = {r["id"]: r for r in p["revoked"]}
    assert set(rows) == {locked, later, by_hand}                      # not the one who joined before, not the active one
    assert rows[locked]["lock_day"] == DAY and rows[by_hand]["by_hand"] is True
    assert p["tools"] == ["Presentation Builder", "Website"]

    r = client.post("/api/admin/users/restore-since", json={"date": DAY, "ids": [locked, later, by_hand, before, fine]})
    assert r.status_code == 200 and r.json()["restored"] == 3 and r.json()["revoked"] == []
    for uid in (locked, later, by_hand):
        u = run(mdb.users.find_one({"name": {"$in": ["Day Locked", "Locked Later", "Revoked By Hand"]}, "_id": __import__("bson").ObjectId(uid)}))
        assert u["status"] == "active" and set(u["opened_tools"]) == {"presentation", "my_website"} and "lock_batch" not in u
    assert run(mdb.users.find_one({"name": "Joined Before"}))["status"] == "revoked"
    assert "opened_tools" not in run(mdb.users.find_one({"name": "Never Locked"}))
    assert client.post("/api/admin/users/restore-since", json={"date": DAY, "ids": [locked]}).status_code == 400

    qa_login(client, phone="9876500011")                                # back in, with both builders open on a free account
    me = client.get("/api/auth/me").json()
    assert me["plan"]["features"]["presentation"] and me["plan"]["features"]["my_website"] and me["plan"]["team_locked"] == []


def test_restore_can_leave_out_the_tools_and_is_admin_only(client, mdb):
    a = _member(client, mdb, "9876500021", "Locked", IN_DAY)
    qa_login(client, role="admin")
    client.post("/api/admin/users/signup-lock", json={"date": DAY, "ids": [a]})
    r = client.post("/api/admin/users/restore-since", json={"date": DAY, "ids": [a], "open_tools": False})
    assert r.json()["restored"] == 1 and "opened_tools" not in run(mdb.users.find_one({"name": "Locked"}))
    login(client, phone="9876500022")
    assert client.get("/api/admin/users/restore-since", params={"date": DAY}).status_code == 403
    assert client.post("/api/admin/users/restore-since", json={"date": DAY, "ids": [a]}).status_code == 403


def test_revoke_by_hand_after_a_day_lock_counts_as_by_hand(client, mdb):
    a = _member(client, mdb, "9876500031", "Locked Then By Hand", IN_DAY)
    qa_login(client, role="admin")
    client.post("/api/admin/users/signup-lock", json={"date": DAY, "ids": [a]})
    client.post(f"/api/admin/users/{a}/status", json={"status": "active"})
    client.post(f"/api/admin/users/{a}/status", json={"status": "revoked"})

    row = client.get("/api/admin/users/restore-since", params={"date": DAY}).json()["revoked"][0]
    assert row["id"] == a and row["by_hand"] is True and row["lock_day"] is None
    r = client.post("/api/admin/users/signup-unlock", json={"date": DAY, "ids": []})      # the day's unlock leaves it alone
    assert r.json()["unlocked"] == 0
    assert run(mdb.users.find_one({"name": "Locked Then By Hand"}))["status"] == "revoked"
