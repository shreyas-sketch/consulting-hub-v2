"""The Consulting Direction Report: rules, Claude's lines and their checks, the standard text, the 4-page PDF, and the
coach's flow (open, edit, write again, download, mark shared). The sample is Rajesh Menon's report."""
import io
import json
from datetime import datetime, timezone

import pytest
from conftest import run
from pypdf import PdfReader
from test_coaching import FULL, _use, world  # noqa: F401  (world is a fixture)

import appsettings
import llm
from features.coaching import direction as dr
from features.coaching import direction_pdf, direction_prompts

RAJESH = {"situation": "job", "experience": "15_25", "salary": "20l_35l", "industry_role": "Pharma, Regional Sales Head",
          "known_for": "Turning around loss-making territories", "paid_before": "never", "why": "alongside_job",
          "income_goal": "1l_2l", "first_client": "6_months", "have": ["first_clients", "linkedin"], "blocker": "get_clients"}
SAMPLE = json.loads(direction_prompts.SYSTEM.split("Output:\n", 1)[1])     # the sample report's written lines
CFG = appsettings.DEFAULTS["direction_report"]
AT = datetime(2027, 1, 9, 6, 0, tzinfo=timezone.utc)


def _text(data: bytes) -> str:
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def _doc(answers, generated, name="Rajesh Menon", coach="Neha Kulkarni", edits=()):
    doc = {"generated": generated, "fallback": [], "edits": list(edits), "at": AT, "version": 1}
    return dr.document(doc, answers=answers, user={"name": name}, coach_name=coach, cfg=CFG, brand="Consultant's Desk")


# ------------------------------------------------------------------------------------------------- rules ----
def test_money_words_and_how_many_clients_reach_the_goal():
    assert [dr.money(x) for x in (25_000, 75_000, 100_000, 150_000, 1_500_000, 20_000_000)] == \
        ["₹25,000", "₹75,000", "₹1 lakh", "₹1.5 lakh", "₹15 lakh", "₹2 crore"]
    assert dr.clients_line("1l_2l", (100_000, 500_000)) == \
        "At these levels, a single ongoing client can match the ₹1 lakh to ₹2 lakh a month you are aiming for."
    assert "one client at the top of this range" in dr.clients_line("5l_plus", (100_000, 500_000))
    assert dr.clients_line("2l_5l", (50_000, 150_000)).startswith("At these levels, two to four ongoing clients")


def test_rajesh_reads_as_the_sample():
    d = _doc(RAJESH, {k: SAMPLE[k] for k in dr.FIELDS})
    assert dict(d["starting"]) == {"Role and industry": "Regional Sales Head, Pharma", "Experience": "15 to 25 years",
                                   "Current salary": "₹20 lakh to ₹35 lakh a year",
                                   "Best known for": "Turning around loss-making territories",
                                   "What you are aiming for": "₹1 lakh to ₹2 lakh a month from consulting, alongside your job"}
    assert d["client_line"] == "Owner-led pharma and healthcare companies with ₹5 crore to ₹200 crore in revenue."
    assert d["fee_main"] == "₹1 lakh to ₹5 lakh" and d["fee_sub"] == "Indicative fees for sales and growth consulting with mid-sized Indian businesses."
    assert [r[1] for r in d["fee_rows"]] == ["₹1 lakh to ₹5 lakh", "₹3 lakh to ₹15 lakh", "₹25,000 to ₹75,000"]
    assert d["event_when"] == "Sunday, 10 January 2027, 11:00 am to 6:00 pm, on Zoom."
    assert d["steps"][2][1] == "How to get from where you are today to your first paying client, alongside your job."
    assert d["note"].startswith("Rajesh, this is a first look at where your years in pharma sales could take you")
    assert d["prepared_on"] == "9 January 2027" and d["filename"] == "Consulting_Direction_Report_Rajesh_Menon.pdf"
    data, pages = direction_pdf.render(d)
    t = _text(data)
    assert pages == 4
    for line in ("Consulting", "Direction Report", "Rajesh Menon", "Sales and growth consulting, for pharma and healthcare businesses.",
                 "Who hires you:", "₹3 lakh to ₹15 lakh", "a single ongoing client can match", "Neha Kulkarni, your coach",
                 "A laptop, with your Consultant's Desk login", "Consulting Direction Report | Rajesh Menon"):
        assert line in t, line


def test_the_sample_lines_pass_every_check():
    assert dr.check(dr.normalise(SAMPLE), dr.input_digits(RAJESH)) == {}


def test_the_checks_catch_each_rule():
    bad = dict(SAMPLE, area_line="Sales consulting for firms with 50 crore revenue", area_kind="Sales consulting",
               who_hires="The owner!", experience_phrase="years in pharma", companies=["Only one"],
               pay_for=["A", "B", "C", "D"], client_kind="Companies with ₹10 crore in revenue")
    bad.pop("area_why")
    p = dr.check(dr.normalise(bad), dr.input_digits(RAJESH))
    assert p["area_why"] == ["missing"]
    assert any("number not in their answers" in x for x in p["area_line"]) and any("crore" in x for x in p["area_line"])
    assert any("full stop" in x for x in p["area_line"])
    assert p["area_kind"] == ["must start with a small letter"]
    assert any("!" in x for x in p["who_hires"]) and any("small letter" in x for x in p["who_hires"])
    assert p["experience_phrase"] == ['must start with "your"']
    assert "needs 3 to 4 items, has 1" in p["companies"] and "needs 3 to 3 items, has 4" in p["pay_for"]
    assert any("₹" in x for x in p["client_kind"])
    assert "role_line" not in p and "known_for_clean" not in p


def test_a_typed_number_or_lakh_in_known_for_is_theirs():
    a = dict(RAJESH, known_for="Took a 40 crore territory to 120 crore")
    out = dict(SAMPLE, known_for_clean="Took a 40 crore territory to 120 crore")
    assert dr.check(dr.normalise(out), dr.input_digits(a)) == {}


def test_retry_then_standard_text_for_what_still_fails(monkeypatch):
    calls = []

    async def fake(**kw):
        calls.append(kw["prompt"])
        if len(calls) == 1:
            return dict(SAMPLE, area_line="Sales consulting!", companies=["one"])
        return dict(SAMPLE, area_line="Sales and growth consulting, for pharma businesses.", companies=["still one"])
    monkeypatch.setattr(llm, "mode", lambda: "live")
    monkeypatch.setattr(llm, "complete_json", fake)
    r = run(dr.write(RAJESH, "Rajesh Menon"))
    assert len(calls) == 2 and "These fields failed the rules" in calls[1] and "- area_line:" in calls[1]
    assert r["generated"]["area_line"] == "Sales and growth consulting, for pharma businesses."   # fixed on the retry
    assert r["generated"]["companies"] == dr.FALLBACK["companies"] and r["fallback"] == ["companies"]
    assert r["source"] == "ai" and {p["field"] for p in r["problems"]} == {"area_line", "companies"}


def test_unclear_answers_are_flagged_and_the_area_is_standard(monkeypatch):
    a = dict(RAJESH, industry_role="na", known_for="...")
    monkeypatch.setattr(llm, "mode", lambda: "live")

    async def fake(**kw):
        return dict(SAMPLE, role_line="", known_for_clean="", flags=["industry_role_unclear", "known_for_unclear"])
    monkeypatch.setattr(llm, "complete_json", fake)
    r = run(dr.write(a, "Meera Iyer"))
    g = r["generated"]
    assert r["flags"] == ["industry_role_unclear", "known_for_unclear"]
    assert g["role_line"] == "" and g["known_for_clean"] == ""
    assert all(g[f] == dr.FALLBACK[f] for f in dr.AREA_FIELDS)        # nothing to base an area on
    data, pages = direction_pdf.render(_doc(a, g, name="Meera Iyer"))
    assert pages == 4 and "KNOWN FOR" not in _text(data).split("2\n")[0]


def test_with_ai_off_every_part_is_the_standard_text(monkeypatch):
    monkeypatch.setattr(llm, "mode", lambda: "off")
    r = run(dr.write(RAJESH, "Rajesh Menon"))
    assert r["source"] == "standard" and r["fallback"] == list(dr.FIELDS)
    assert r["generated"]["role_line"] == "Pharma, Regional Sales Head"
    assert direction_pdf.render(_doc(RAJESH, r["generated"]))[1] == 4


@pytest.mark.parametrize("exp,sit,why,goal", [("under_10", "between", "freedom", "50k_1l"), ("10_15", "business", "replace_job", "2l_5l"),
                                              ("25_plus", "retired", "after_retirement", "5l_plus"), ("15_25", "consulting", "alongside_job", "1l_2l")])
def test_every_kind_of_attendee_fits_4_pages_at_the_longest_text_allowed(exp, sit, why, goal):
    words = ("When a distributor asks for credit terms the answer often waits until the evening because the owner checks "
             "stock and prices before anything goes out and by then the order has gone elsewhere").split() * 3
    long = {"role_line": "Regional Head of Institutional Sales and Key Accounts, Pharma"[:60],
            "known_for_clean": ("Building institutional sales teams across eleven states and turning around loss-making "
                                "territories for mid-sized pharma companies with field forces")[:150],
            "area_line": " ".join(words[:19]) + ".", "area_short": "Sales and growth consulting, pharma and healthcare too"[:60],
            "area_kind": "institutional sales and growth consulting"[:45], "area_why": " ".join(words[:35]),
            "client_kind": "Owner-led pharma, healthcare, nutraceutical and medical device companies"[:80],
            "companies": [("Mid-sized pharma manufacturers with their own field force across several states")[:80]] * 4,
            "pay_for": [("Clarity on why sales are not growing the way they should in new territories")[:70]] * 3,
            "who_hires": "the owner or managing director, or the national sales head, or the chief commercial officer."[:100],
            "experience_phrase": "your years leading institutional pharma sales teams"[:50]}
    a = dict(RAJESH, experience=exp, situation=sit, why=why, income_goal=goal)
    d = _doc(a, long, name="Venkataraman Subramaniam Iyer", coach="Priyadarshini Venkatesh")
    assert direction_pdf.render(d)[1] == 4


# ----------------------------------------------------------------------------------------- the coach's flow ----
def test_the_coach_opens_edits_writes_again_downloads_and_shares(client, world, mdb):  # noqa: F811  (the world fixture)
    _use(client, world["coach_a_c"])
    r = client.get(f"/api/coach/attendees/{world['asha']}/report")
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["pages"] == 4 and v["overflow"] is False and v["version"] == 1 and v["shared_at"] is None
    by = {f["field"]: f for f in v["fields"]}
    assert by["role_line"]["value"] == "Sales Head, Pharma" and by["coach_note"]["value"].startswith("Asha, this is a first look")
    assert v["preview"]["fees"] == "₹1 lakh to ₹5 lakh"                       # 15 to 25 years

    # edits: a line, a list (one per line), the note; the PDF carries them
    r = client.put(f"/api/coach/attendees/{world['asha']}/report", json={"edits": {
        "area_line": "Sales leadership consulting, for pharma companies.",
        "companies": "Regional pharma brands\nOTC companies\n\nDiagnostics chains",
        "coach_note": "Asha, read this before our call tonight."}})
    assert r.status_code == 200, r.text
    by = {f["field"]: f for f in r.json()["fields"]}
    assert by["area_line"]["edited"] and by["companies"]["value"] == ["Regional pharma brands", "OTC companies", "Diagnostics chains"]
    pdf = client.get(f"/api/coach/attendees/{world['asha']}/report.pdf")
    assert pdf.status_code == 200 and "Consulting_Direction_Report_Asha_Rao.pdf" in pdf.headers["content-disposition"]
    t = _text(pdf.content)
    assert "Sales leadership consulting, for pharma companies." in t and "Diagnostics chains" in t
    assert "Asha, read this before our call tonight." in t and "Coach Anil, your coach" in t

    bad = client.put(f"/api/coach/attendees/{world['asha']}/report", json={"edits": {"area_line": "  "}})
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "edit"
    back = client.put(f"/api/coach/attendees/{world['asha']}/report", json={"edits": {"area_line": None}})
    assert not {f["field"]: f for f in back.json()["fields"]}["area_line"]["edited"]

    # writing it again keeps the edits unless the coach throws them away; not twice in a few seconds
    again = client.post(f"/api/coach/attendees/{world['asha']}/report/regenerate", json={"keep_edits": True})
    assert again.status_code == 429 and again.json()["detail"]["code"] == "report_wait"
    run(_age(mdb, world["asha"]))
    again = client.post(f"/api/coach/attendees/{world['asha']}/report/regenerate", json={"keep_edits": True})
    assert again.status_code == 200 and again.json()["version"] == 2
    assert {f["field"]: f for f in again.json()["fields"]}["coach_note"]["edited"]
    run(_age(mdb, world["asha"]))
    fresh = client.post(f"/api/coach/attendees/{world['asha']}/report/regenerate", json={"keep_edits": False}).json()
    assert not any(f["edited"] for f in fresh["fields"])

    shared = client.post(f"/api/coach/attendees/{world['asha']}/report/shared", json={"shared": True}).json()
    assert shared["shared_at"]
    rows = {x["id"]: x for x in client.get("/api/coach/attendees").json()["items"]}
    assert rows[world["asha"]]["report"] == "shared" and rows[world["ravi"]]["report"] is None


async def _age(db, user_id):
    from datetime import timedelta
    doc = await db.direction_reports.find_one({"_id": user_id})
    await db.direction_reports.update_one({"_id": user_id}, {"$set": {"at": doc["at"] - timedelta(minutes=5)}})


def test_who_can_see_a_report(client, world):  # noqa: F811  (the world fixture)
    _use(client, world["coach_a_c"])
    r = client.get(f"/api/coach/attendees/{world['ravi']}/report")              # no questionnaire yet
    assert r.status_code == 404 and r.json()["detail"]["code"] == "no_questionnaire"
    _use(client, world["coach_b_c"])
    assert client.get(f"/api/coach/attendees/{world['asha']}/report").status_code == 404      # not their attendee
    assert client.get(f"/api/coach/attendees/{world['asha']}/report.pdf").status_code == 404
    _use(client, world["asha_c"])
    assert client.get(f"/api/coach/attendees/{world['asha']}/report").status_code == 403      # members never
    _use(client, world["admin_c"])
    assert client.get(f"/api/coach/attendees/{world['asha']}/report").status_code == 200


def test_the_report_is_made_once_when_the_questionnaire_is_sent(client, world):  # noqa: F811  (the world fixture)
    _use(client, world["coach_a_c"])
    v = client.get(f"/api/coach/attendees/{world['asha']}/report").json()
    assert v["version"] == 1                                                    # the background one, not a second


def test_admin_sets_the_event_and_the_fees(client, world):  # noqa: F811  (the world fixture)
    _use(client, world["admin_c"])
    cur = client.get("/api/admin/coaches").json()["direction_report"]
    assert cur["event_date"] == "Sunday, 10 January 2027"
    fees = json.loads(json.dumps(cur["fees"]))
    fees["15_25"]["retainer"] = [150_000, 600_000]
    r = client.put("/api/admin/coaches/report-settings", json={"direction_report": {"event_date": "Sunday, 7 February 2027", "fees": fees}})
    assert r.status_code == 200, r.text
    assert r.json()["direction_report"]["event_start"] == "11:00 am"           # the rest is kept
    bad = dict(fees, under_10={**fees["under_10"], "day": [50_000, 10_000]})
    r = client.put("/api/admin/coaches/report-settings", json={"direction_report": {"fees": bad}})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "bad_setting"
    _use(client, world["coach_a_c"])
    t = _text(client.get(f"/api/coach/attendees/{world['asha']}/report.pdf").content)
    assert "Sunday, 7 February 2027" in t and "₹1.5 lakh to ₹6 lakh" in t


@pytest.mark.parametrize("role,known,flags", [
    ("hsbd", "sdsds", ["industry_role_unclear", "known_for_unclear"]),            # what a real attendee typed
    ("na", "Turning around branches", ["industry_role_unclear"]),
    ("HR, IT services", "asdf", ["known_for_unclear"]),
    ("Pharma, Sales Head", "Hiring and training field teams", []),
    ("फार्मा, सेल्स हेड", "टीम बनाना", []),                                          # other scripts are left to the AI
])
def test_code_flags_answers_that_are_not_real(role, known, flags):
    assert dr.unclear_flags(dict(RAJESH, industry_role=role, known_for=known)) == flags


def test_gibberish_never_reaches_a_shared_report_even_if_the_ai_tidies_it(monkeypatch):
    a = dict(RAJESH, industry_role="hsbd", known_for="sdsds")
    calls = []

    async def fake(**kw):
        calls.append(1)
        return dict(SAMPLE, role_line="Hsbd", known_for_clean="Sdsds", flags=[])
    monkeypatch.setattr(llm, "mode", lambda: "live")
    monkeypatch.setattr(llm, "complete_json", fake)
    r = run(dr.write(a, "Dishita Sankhe"))
    assert len(calls) == 1 and r["flags"] == ["industry_role_unclear", "known_for_unclear"]
    g = r["generated"]
    assert g["role_line"] == "" and g["known_for_clean"] == "" and g["area_line"] == dr.FALLBACK["area_line"]
    d = _doc(a, g, name="Dishita Sankhe")
    t = _text(direction_pdf.render(d)[0])
    assert "Hsbd" not in t and "hsbd" not in t and "sdsds" not in t.lower()
    assert dict(d["starting"])["Role and industry"] == "To fill in with your coach"


@pytest.mark.parametrize("value,row", [
    ("50l_1cr", "₹50 lakh to ₹1 crore a year"),
    ("no_salary", "Not drawing a salary right now"),
    ("rather_not", None),
    (None, None),                        # sent before the question existed
])
def test_salary_is_in_the_starting_point_but_never_sent_to_the_ai(value, row):
    a = dict(RAJESH, salary=value) if value else {k: v for k, v in RAJESH.items() if k != "salary"}
    p = direction_prompts.prompt(direction_prompts.payload(a, dr.facts(a), "Rajesh"))
    assert "salary" not in p and "50 lakh" not in p
    d = _doc(a, SAMPLE)
    assert dict(d["starting"]).get("Current salary") == row
    assert [k for k, _ in d["starting"]][:2] == ["Role and industry", "Experience"]
    pdf, pages = direction_pdf.render(d)
    assert pages == 4
    if row:
        assert "Current salary" in _text(pdf)
