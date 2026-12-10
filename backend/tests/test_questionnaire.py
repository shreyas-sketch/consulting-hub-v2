"""Event questionnaire: due straight after sign-up for free accounts, saved as it goes, submitted once, read-only."""
from conftest import login, qa_login, run

FULL = {
    "situation": "job", "experience": "15_25", "salary": "20l_35l", "industry_role": "Pharma, Sales Head",
    "known_for": "Turning around loss-making branches", "paid_before": "never", "why": "replace_job",
    "income_goal": "1l_2l", "first_client": "3_months", "have": ["proposal", "niche"], "blocker": "get_clients",
}


def _detail(r):
    return r.json()["detail"]


def test_new_account_is_sent_to_the_questionnaire(client):
    login(client)
    d = client.get("/api/questionnaire").json()
    assert d["due"] is True and d["status"] == "not_started" and d["answers"] == {}
    assert len(d["questions"]) == 11
    assert [q["kind"] for q in d["questions"]].count("line") == 2
    assert [q["n"] for q in d["questions"]] == list(range(1, 12))
    have = next(q for q in d["questions"] if q["key"] == "have")
    assert have["kind"] == "many" and have["none"] == "none" and len(have["options"]) == 10
    salary = next(q for q in d["questions"] if q["key"] == "salary")
    assert salary["n"] == 3 and salary["title"] == "Your current annual salary" and salary["kind"] == "one"
    assert [o["value"] for o in salary["options"]][-2:] == ["no_salary", "rather_not"]
    assert d["done_message"] == "Done. Your coach will share your blueprint with you before the event."


def test_answers_are_saved_as_they_go_and_survive_a_reload(client, mdb):
    login(client)
    r = client.put("/api/questionnaire", json={"answers": {"situation": "retired", "industry_role": "  Banking,   Branch Head "}})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "in_progress" and r.json()["due"] is True
    d = client.get("/api/questionnaire").json()
    assert d["answers"] == {"situation": "retired", "industry_role": "Banking, Branch Head"}
    # Change one, clear another; a question the form doesn't have is ignored.
    client.put("/api/questionnaire", json={"answers": {"situation": "between", "industry_role": "", "old_q": "x"}})
    assert client.get("/api/questionnaire").json()["answers"] == {"situation": "between"}
    assert run(mdb.events.count_documents({"name": "questionnaire_started"})) == 1


def test_bad_answers_get_a_plain_sentence(client):
    login(client)
    r = client.put("/api/questionnaire", json={"answers": {"experience": "40_plus"}})
    assert r.status_code == 422 and _detail(r)["code"] == "experience"
    r = client.put("/api/questionnaire", json={"answers": {"have": ["none", "niche"]}})
    assert r.status_code == 422 and "None of these yet" in _detail(r)["msg"]
    r = client.put("/api/questionnaire", json={"answers": {"known_for": "x" * 121}})
    assert r.status_code == 422 and _detail(r)["code"] == "known_for"
    r = client.put("/api/questionnaire", json={"answers": {"have": ["made_up"]}})
    assert r.status_code == 422


def test_ticks_are_kept_in_the_forms_order_without_repeats(client):
    login(client)
    r = client.put("/api/questionnaire", json={"answers": {"have": ["website_deck", "niche", "niche"]}})
    assert r.json()["answers"]["have"] == ["niche", "website_deck"]


def test_every_question_is_needed_to_submit(client):
    login(client)
    partial = {k: v for k, v in FULL.items() if k not in ("known_for", "blocker")}
    r = client.post("/api/questionnaire/submit", json={"answers": partial})
    assert r.status_code == 422
    assert _detail(r)["code"] == "known_for" and _detail(r)["missing"] == ["known_for", "blocker"]
    assert "question 5" in _detail(r)["msg"]
    assert client.get("/api/questionnaire").json()["status"] == "not_started"


def test_submit_once_then_read_only(client, mdb):
    login(client)
    client.put("/api/questionnaire", json={"answers": {"situation": "retired"}})
    r = client.post("/api/questionnaire/submit", json={"answers": FULL})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "submitted" and d["due"] is False and d["submitted_at"]
    assert d["answers"]["situation"] == "job"                       # the submitted answers win over the draft
    assert d["done_message"].startswith("Done.")
    again = client.post("/api/questionnaire/submit", json={"answers": {**FULL, "situation": "retired"}})
    assert again.status_code == 409 and _detail(again)["code"] == "already_submitted"
    edit = client.put("/api/questionnaire", json={"answers": {"situation": "retired"}})
    assert edit.status_code == 409
    after = client.get("/api/questionnaire").json()
    assert after["status"] == "submitted" and after["due"] is False and after["answers"]["situation"] == "job"
    ev = run(mdb.events.find_one({"name": "questionnaire_submitted"}))
    assert ev["props"]["blocker"] == "get_clients" and "known_for" not in ev["props"]     # no free text in analytics


def test_none_of_these_yet_alone_is_fine(client):
    login(client)
    r = client.post("/api/questionnaire/submit", json={"answers": {**FULL, "have": ["none"]}})
    assert r.status_code == 200 and r.json()["answers"]["have"] == ["none"]


def test_paid_members_and_the_team_are_never_sent_to_it(client):
    qa_login(client, plan="member")
    assert client.get("/api/questionnaire").json()["due"] is False
    client.post("/api/auth/logout")
    qa_login(client, role="admin")
    assert client.get("/api/questionnaire").json()["due"] is False


def test_switch_off_sends_nobody(client, mdb):
    from core import flags
    login(client)
    run(flags.set_flag(mdb, "EVENT_QUESTIONNAIRE", False, by="test"))
    assert client.get("/api/questionnaire").json()["due"] is False
    run(flags.set_flag(mdb, "EVENT_QUESTIONNAIRE", None, by="test"))           # back to the default: on
    assert client.get("/api/questionnaire").json()["due"] is True


def test_admin_sees_the_answers_in_words_and_members_cannot(client):
    member = login(client)
    uid = member["user"]["id"]
    client.post("/api/questionnaire/submit", json={"answers": FULL})
    assert client.get(f"/api/admin/questionnaire/{uid}").status_code == 403
    client.post("/api/auth/logout")
    qa_login(client, role="admin")
    d = client.get(f"/api/admin/questionnaire/{uid}").json()
    assert d["status"] == "submitted" and d["blocker"] == "I don't know how to get clients"
    by = {q["key"]: q for q in d["questions"]}
    assert by["income_goal"]["answer"] == "₹1 lakh to ₹2 lakh"
    assert by["have"]["answer"] == ["A clear niche: who I help and with what", "A proposal I can send to a client"]
    assert by["industry_role"]["answer"] == "Pharma, Sales Head"
    assert client.get("/api/admin/questionnaire/nobody").json()["status"] == "not_started"


def test_salary_is_needed_and_checked_and_old_answers_still_read(client, mdb):
    login(client)
    r = client.put("/api/questionnaire", json={"answers": {"salary": "a lot"}})
    assert r.status_code == 422
    r = client.post("/api/questionnaire/submit", json={"answers": {k: v for k, v in FULL.items() if k != "salary"}})
    assert r.status_code == 422 and _detail(r)["code"] == "salary" and "question 3" in _detail(r)["msg"]
    assert client.post("/api/questionnaire/submit", json={"answers": FULL}).status_code == 200
    # Someone who sent the questionnaire before question 3 existed: it reads as not answered.
    from features.questionnaire.schemas import readable
    old = {k: v for k, v in FULL.items() if k != "salary"}
    row = next(x for x in readable(old) if x["key"] == "salary")
    assert row["n"] == 3 and row["answer"] is None
