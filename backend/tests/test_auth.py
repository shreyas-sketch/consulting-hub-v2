
from conftest import login, run



def test_otp_signup_creates_free_account_no_trial(client, mdb):
    out = login(client, utm={"src": "webinar"})
    assert out["is_new"] is True
    assert out["user"]["phone"] == "+919876543210" and out["user"]["name"] == "Asha"
    me = client.get("/api/auth/me").json()
    assert me["plan"]["plan"] == "free" and me["plan"]["source"] == "free"
    u = run(mdb.users.find_one({"phone": "+919876543210"}))
    assert u["acquisition"]["source"] == "webinar"
    assert "trial_ends_at" not in u


def test_second_login_is_not_new(client, mdb):
    login(client)
    client.post("/api/auth/logout")
    run(mdb.otp_challenges.delete_many({}))      # skip the 30 s resend cooldown
    assert client.get("/api/auth/me").status_code == 401
    out = login(client)
    assert out["is_new"] is False


def test_request_reports_new_or_existing(client):
    r = client.post("/api/auth/otp/request", json={"phone": "9123456780"}).json()
    assert r["is_new"] is True and r["sent_to"].startswith("+91 91")


def test_bad_phone_and_wrong_code(client):
    assert client.post("/api/auth/otp/request", json={"phone": "12345"}).status_code == 400
    d = client.post("/api/auth/otp/request", json={"phone": "9876500000"}).json()
    wrong = "111111" if d["dev_code"] != "111111" else "222222"
    r = client.post("/api/auth/otp/verify", json={"challenge_id": d["challenge_id"], "phone": "9876500000", "code": wrong,
                                                  "name": "Asha"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "wrong_code"


def test_qa_bypass_code(client):
    d = client.post("/api/auth/otp/request", json={"phone": "9876500001"}).json()
    r = client.post("/api/auth/otp/verify", json={"challenge_id": d["challenge_id"], "phone": "9876500001", "code": "000000",
                                                  "name": "Asha"})
    assert r.status_code == 200


def test_admin_phone_gets_admin(client):
    out = login(client, phone="9000000002")
    assert out["user"]["role"] == "admin"


def test_staff_login(mdb, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "staff@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "s3cret-pass")
    import server
    from fastapi.testclient import TestClient
    app = server.create_app(mdb, start_jobs=False, seed=False, serve_spa=False)
    with TestClient(app) as c:
        assert c.post("/api/auth/staff/login", json={"email": "staff@example.com", "password": "nope"}).status_code == 401
        r = c.post("/api/auth/staff/login", json={"email": "STAFF@example.com", "password": "s3cret-pass"})
        assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
        assert c.get("/api/admin/pulse").status_code == 200


def test_revoked_user_blocked(client, mdb):
    login(client)
    run(mdb.users.update_one({"phone": "+919876543210"}, {"$set": {"status": "revoked"}}))
    assert client.get("/api/auth/me").status_code == 403


def test_profile_update(client):
    login(client)
    r = client.patch("/api/auth/profile", json={"name": "Asha K", "email": "asha@example.com"})
    assert r.status_code == 200 and r.json()["user"]["email"] == "asha@example.com"


def test_refresh(client):
    login(client)
    assert client.post("/api/auth/refresh").status_code == 200


def test_whatsapp_only_setup_never_offers_or_breaks_on_sms(client):
    """AiSensy-only launch (no MSG91): codes go by WhatsApp, the reply says SMS isn't available, and an SMS
    request is delivered on WhatsApp instead of failing."""
    from accounts import routes
    from accounts.otp_providers import ConsoleSender, Senders
    wa = ConsoleSender("whatsapp")
    routes.use_senders(Senders(whatsapp=wa, sms=None))
    try:
        r = client.post("/api/auth/otp/request", json={"phone": "9876500111"})
        assert r.status_code == 200, r.text
        assert r.json()["channel"] == "whatsapp" and r.json()["sms_available"] is False
        r = client.post("/api/auth/otp/request", json={"phone": "9876500112", "channel": "sms"})
        assert r.status_code == 200, r.text
        assert r.json()["channel"] == "whatsapp" and len(wa.sent) == 2
    finally:
        routes.use_senders(None)


def test_a_new_account_needs_a_name_and_the_code_still_works(client, mdb):
    phone = "9876500042"
    d = client.post("/api/auth/otp/request", json={"phone": phone}).json()
    body = {"challenge_id": d["challenge_id"], "phone": phone, "code": d["dev_code"]}
    for name in (None, "", "   ", "12."):
        r = client.post("/api/auth/otp/verify", json={**body, "name": name})
        assert r.status_code == 400 and r.json()["detail"]["code"] == "name_required", r.text
    assert run(mdb.users.count_documents({"phone": "+91" + phone})) == 0
    r = client.post("/api/auth/otp/verify", json={**body, "name": " रमेश "})               # same code, not used up
    assert r.status_code == 200 and r.json()["is_new"] and r.json()["user"]["name"] == "रमेश"
    run(mdb.otp_challenges.delete_many({}))                                                 # skip the resend wait
    assert login(client, phone=phone, name=None)["is_new"] is False                        # later logins don't ask
