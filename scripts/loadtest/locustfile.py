"""Webinar load test: the moment Akshat says "scan the QR and open your account".

Each simulated attendee: opens the page, signs up by OTP, then uses the webinar tools in the order the webinar
runs them (Readiness Score → Niche Snapshot → Goal Map → live case → Meeting Brief → LinkedIn Score → File).

Second scenario, Member: existing paid members (from seed_accounts.py → members.csv) log in and use paid tools
at the same time: home, Action Hub chat, Akshat AI, decks (made and downloaded), cases, plan.

Run against a STAGING copy with a real MongoDB and QA_MODE=true (fake vendors, OTP code returned by the API):

    python ../scripts/loadtest/seed_accounts.py 10000                     # 10,000 existing accounts
    QA_MODE=true LLM_FAKE_LATENCY_MS=6000 uvicorn server:app --workers 2 --port 8001
    locust -f scripts/loadtest/locustfile.py --host http://localhost:8001 -u 500 -r 10 -t 5m --headless Attendee
    locust -f scripts/loadtest/locustfile.py --host http://localhost:8001 -u 500 -r 10 -t 5m --headless Member

LLM_FAKE_LATENCY_MS makes each fake AI answer take as long as a real one and go through the same queue,
so the test shows what real AI latency does to waiting times.
"""
import csv
import itertools
import random
from pathlib import Path

from locust import HttpUser, between, events, task

LIMITS_HIT: dict[str, int] = {}


@events.test_stop.add_listener
def _report_limits(**_):
    if LIMITS_HIT:
        print("Correctly refused at the monthly limit (402, counted as success):", LIMITS_HIT)

_CSV = Path(__file__).with_name("members.csv")
_PAID = [r for r in csv.DictReader(_CSV.open())] if _CSV.exists() else []
_PAID = [r for r in _PAID if r["plan"] != "free"]
random.Random(3).shuffle(_PAID)
_NEXT = itertools.count()

ANSWER = ("The real problem is margin leakage: profit fell from 4% to 1.5% as the new stores opened. Objective: from "
          "1.5% to 3% in 90 days. Framework: margin leak check. Do first: fresh produce ordering. Owner: ops head; "
          "track wastage % weekly.")


# 40 companies: some repeat across attendees (as at a real webinar), so the 6-hour news cache helps but not fully.
COMPANIES = ["Haldiram's", "Tata Motors", "Marico", "Zydus", "Asian Paints", "Bajaj Auto", "Dabur", "Godrej Consumer",
             "Havells", "Pidilite", "Titan", "Britannia", "Mahindra Logistics", "Blue Dart", "Delhivery", "Cipla",
             "Lupin", "Apollo Hospitals", "Max Healthcare", "Infosys BPM", "Wipro", "Mphasis", "Zomato", "Nykaa",
             "Polycab", "Voltas", "Crompton", "Bikaji", "Jubilant FoodWorks", "Trent", "DMart", "Relaxo", "Page Industries",
             "Arvind", "Raymond", "Sun Pharma", "Torrent Power", "Thermax", "Kirloskar", "Amul"]


class Attendee(HttpUser):
    wait_time = between(2, 8)

    def on_start(self):
        self.client.get("/", name="page /")
        phone = "9" + "".join(random.choice("0123456789") for _ in range(9))
        r = self.client.post("/api/auth/otp/request", json={"phone": phone}, name="otp request")
        d = r.json()
        self.client.post("/api/auth/otp/verify", json={"challenge_id": d["challenge_id"], "phone": phone,
                                                       "code": d.get("dev_code") or "000000", "name": "Load Test",
                                                       "utm": {"src": "webinar"}}, name="otp verify")
        self.step = 0

    @task
    def next_tool(self):
        s = self.step
        self.step += 1
        if s == 0:
            self.client.get("/api/me/home", name="home")
            self.client.post("/api/readiness", json={"scores": {k: random.randint(2, 9) for k in
                                                                ("diagnosis", "offer", "acquisition", "pricing", "delivery", "visibility")},
                                                     "potential": 8}, name="readiness")
        elif s == 1:
            self.client.post("/api/start/snapshot", json={"experiences": ["Supply chain", "Team leadership", "Cost cutting"],
                                                          "enjoy": [0], "industry": "FMCG", "years": 18}, name="snapshot (AI)")
        elif s == 2:
            self.client.post("/api/start/goal/preview", json={"monthly_goal_inr": 300000, "fee_inr": 50000}, name="goal preview")
            self.client.put("/api/start/goal", json={"monthly_goal_inr": 300000, "fee_inr": 50000}, name="goal save")
        elif s == 3:
            self.client.get("/api/cases", name="cases")
            self.client.post("/api/cases/retail-chain-margins/answer", json={"answer": ANSWER}, name="case answer (AI)")
        elif s == 4:
            self.client.post("/api/briefs", json={"company": random.choice(COMPANIES)},
                             name="brief (search + AI)")
        elif s == 5:
            self.client.post("/api/linkedin/check", json={"headline": "GM Operations at ABC Ltd", "about": "18 years in plants."},
                             name="linkedin score")
        else:
            self.client.get("/api/file", name="file")
            self.client.get("/api/me/plan", name="me/plan")


class Member(HttpUser):
    """An existing paid member during the day (₹1,999 / L1 / L2)."""
    wait_time = between(5, 20)

    def on_start(self):
        if not _PAID:
            raise RuntimeError("run seed_accounts.py first (members.csv)")
        row = _PAID[next(_NEXT) % len(_PAID)]
        self.plan = row["plan"]
        phone = row["phone"][3:]
        r = self.client.post("/api/auth/otp/request", json={"phone": phone}, name="otp request")
        d = r.json()
        self.client.post("/api/auth/otp/verify", json={"challenge_id": d["challenge_id"], "phone": phone,
                                                       "code": d.get("dev_code") or "000000", "name": "Load Test"}, name="otp verify")
        self.conv = None

    @task(4)
    def home(self):
        self.client.get("/api/me/home", name="home")
        self.client.get("/api/me/plan", name="me/plan")

    @task(2)
    def cases(self):
        self.client.get("/api/cases", name="cases")

    @task(3)
    def action_hub_chat(self):
        if self.plan not in ("l1", "l2"):
            return self.client.get("/api/gpts", name="gpts list")
        if not self.conv:
            r = self.client.post("/api/gpts/define-your-niche/conversations", json={}, name="gpt start (AI)")
            self.conv = (r.json() or {}).get("id") if r.ok else None
        if self.conv:
            self.client.post(f"/api/gpts/conversations/{self.conv}/messages",
                             json={"text": "I ran supply chain for an FMCG company for 18 years. What niche fits?"},
                             name="gpt message (AI)")

    @task(2)
    def akshat_ai(self):
        if self.plan in ("l1", "l2"):
            self.client.post("/api/akshat-ai/ask", json={"question": "How do I price my first project?"},
                             name="akshat ai (AI)")

    def _metered(self, path, body, name):
        """A 402 'monthly limit used' is the correct answer once a member has used their allowance: not a failure."""
        with self.client.post(path, json=body, name=name, catch_response=True) as r:
            if r.status_code == 402:
                r.success()
                LIMITS_HIT[name] = LIMITS_HIT.get(name, 0) + 1
            return r

    @task(1)
    def deck(self):
        if not getattr(self, "fw_proposal", False):     # decks are made from a framework proposal (for now the only source)
            self.client.put("/api/frameworks/concentration-risk/response", name="framework answer",
                            json={"percents": [60, 30, 10], "recommendation": "wait", "reason": "60% of revenue depends on one client.", "target_pct": 35, "months": 12})
            self.fw_proposal = self._metered("/api/frameworks/concentration-risk/proposal", {}, "framework proposal (AI)").ok
        r = self._metered("/api/decks", {"source": "framework", "id": "concentration-risk"}, "deck make (AI + render)")
        if r.ok and (r.json() or {}).get("id"):
            did = r.json()["id"]
            self.client.get(f"/api/decks/{did}/file?kind=pptx", name="deck download pptx")
            self.client.get(f"/api/decks/{did}/file?kind=pdf", name="deck download pdf")

    # ---- the rest of the paid tools (added 5 Nov) ----
    @task(2)
    def visual(self):
        self._metered("/api/visuals", {"kind": "process", "prompt": "Five steps to cut plant wastage"}, "visual make (AI)")

    @task(1)
    def inbox_file(self):
        self.client.get("/api/inbox", name="inbox")
        self.client.get("/api/file", name="file")

    @task(1)
    def offer_or_story(self):
        if self.plan not in ("l1", "l2"):
            return
        if random.random() < 0.5:
            self._metered("/api/offer-card", {"offer_name": "90-day plant reset", "what_you_get": "Diagnosis\nPlan\nWeekly reviews",
                                              "fee_from_inr": 300000, "fee_to_inr": 600000}, "offer card (AI)")
        else:
            self._metered("/api/stories/text", {"text": "In 2015 our Nashik plant lost 6% of output to wastage. I set up daily "
                                                        "reviews with shift heads, fixed the cold chain and changed ordering. "
                                                        "In 9 months wastage fell to 3.5%, saving two crore a year."},
                          "story (AI)")

    @task(2)
    def l2_tools(self):
        if self.plan != "l2":
            return
        pick = random.random()
        if pick < 0.3:
            self._metered("/api/outreach", {"name": "Meera Kapoor", "role": "COO", "company": "Sunrise Textiles",
                                            "relationship": "worked together at Arvind", "channel": "email",
                                            "goal": "diagnostic_call"}, "outreach (AI)")
        elif pick < 0.55:
            self._metered("/api/proposals", {"company": "Desai Pumps", "person": "Rahul Desai", "fee_low_inr": 150000,
                                             "fee_high_inr": 400000, "notes": "Sales flat for two years at 40 crore. "
                                             "Dealers in Gujarat complain about delivery times."}, "proposal (AI)")
        elif pick < 0.8:
            self._metered("/api/social/generate", {"count": 3}, "social posts (AI)")
        else:
            self._metered("/api/radar/run", {"industry": random.choice(["Pharma", "Auto parts", "FMCG"]), "city": "Pune"},
                          "radar (search + AI)")
