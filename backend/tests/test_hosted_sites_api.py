"""Website tab: the member API, the queue and writers, the public site, enquiries, extra pages (L2), Employz.ai code
and admin. Ported from the handoff's live-server tests (test_hosted_sites_api / _build / _admin_assets /
test_site_templates_admin) onto the test client, plus this hub's own wiring (plans, niche, blobs, inbox)."""
import pytest
from conftest import login, qa_login, run

from features.hosted_sites import service as S
from features.hosted_sites.engine import designs as sd
from features.hosted_sites.engine import industries as si
from features.hosted_sites.engine import pages as sp

ANSWERS = {"what_you_do": "I help owner-led pharma distributors in Pune cut stock-outs and free up working capital.",
           "services": "Inventory review - 6 weeks - ₹1.5 lakh\nMonthly retainer - ₹75,000 a month",
           "proof": "", "about": "22 years in pharma supply chain.", "email": "rajesh@example.com",
           "phone": "+91 98111 77701", "linkedin": "linkedin.com/in/rajesh", "city": "Pune", "booking_url": ""}
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def _build(c, slug="rajesh-menon", **over):
    return c.post("/api/my-website/build", json={"slug": slug, "answers": {**ANSWERS, **over}})


def _live(c, mdb, slug="rajesh-menon", **over):
    r = _build(c, slug, **over)
    assert r.status_code == 200, r.text
    run(S.drain(mdb))
    site = c.get("/api/my-website").json()["site"]
    assert site["status"] == "live", site
    return site


def test_free_account_gets_the_tab_without_niche(client):
    login(client)
    d = client.get("/api/my-website").json()
    assert d["site"] is None and d["has_niche"] is False and d["employz"] is False and d["page_types"] == []
    assert d["default_name"] == "Asha"
    assert client.get("/api/auth/me").json()["plan"]["features"]["my_website"] is True


def test_slug_checks(client):
    login(client)
    ok = client.get("/api/my-website/slug-available", params={"slug": "  Rajesh Menon!! "}).json()
    assert ok == {"slug": "rajesh-menon", "available": True, "message": None}
    for bad, words in (("admin", "reserved"), ("ab", "3 to 40")):
        r = client.get("/api/my-website/slug-available", params={"slug": bad}).json()
        assert r["available"] is False and words in r["message"]
    assert _build(client, "ab").status_code == 422


def test_build_needs_words_and_a_way_to_reach_them(client):
    login(client)
    r = _build(client, what_you_do="Consulting")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "what_you_do"
    r = _build(client, email="", phone="")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "contact"
    r = _build(client, booking_url='cal.com/me" onmouseover="alert(1)')
    assert r.status_code == 422 and r.json()["detail"]["code"] == "booking_url"
    assert _build(client, booking_url="javascript:alert(1)").json()["site"]["answers"]["booking_url"] == "https://javascript:alert(1)"


def test_queue_write_and_four_live_pages(client, mdb):
    login(client, name="Rajesh Menon")
    r = _build(client)
    site = r.json()["site"]
    assert site["status"] == "queued" and site["position"] == 1
    assert _build(client).status_code == 409                      # already being written
    assert run(S.drain(mdb)) == 1
    site = client.get("/api/my-website").json()["site"]
    assert site["status"] == "live" and site["online"] and 1 <= site["template"] <= 100
    assert site["industry"] == "healthcare" and site["answers"]["linkedin"] == "https://linkedin.com/in/rajesh"
    for page in ("", "/about", "/services", "/contact"):
        h = client.get(f"/i/rajesh-menon{page}")
        assert h.status_code == 200 and 'class="ed-site"' in h.text and "[EDIT" not in h.text and "Rajesh Menon" in h.text
    services = client.get("/i/rajesh-menon/services").text
    assert "₹1.5 lakh" in services                                 # a fee the member gave stays
    contact = client.get("/api/public/sites/rajesh-menon/page/contact")
    assert 'data-slug="rajesh-menon"' in contact.text and "wa.me/919811177701" in contact.text and "mailto:rajesh@example.com" in contact.text
    assert client.get("/i/rajesh-menon/pricing").status_code == 404
    assert client.get("/i/no-such-site").status_code == 404 and "not available" in client.get("/i/no-such-site").text


def test_name_taken_by_someone_else(client, mdb):
    login(client, phone="9876543210")
    _live(client, mdb)
    login(client, phone="9876543211", name="Other")
    assert client.get("/api/my-website/slug-available", params={"slug": "rajesh-menon"}).json()["available"] is False
    assert _build(client).status_code == 409


def test_same_name_in_the_same_instant_is_refused_by_the_index(client, mdb):
    from features.hosted_sites import _ensure
    login(client, phone="9876543210")
    a = run(mdb.users.find_one({"phone": "+919876543210"}))
    login(client, phone="9876543211", name="Other")
    b = run(mdb.users.find_one({"phone": "+919876543211"}))
    from indexes import ensure_indexes
    run(ensure_indexes(mdb))
    da, db_ = run(_ensure(a)), run(_ensure(b))
    run(mdb.hosted_sites.update_one({"id": da["id"]}, {"$set": {"slug": "same-name"}}))
    from pymongo.errors import DuplicateKeyError
    with pytest.raises(DuplicateKeyError):
        run(mdb.hosted_sites.update_one({"id": db_["id"]}, {"$set": {"slug": "same-name"}}))


def test_finalized_niche_is_used_and_answers_become_optional(client, mdb):
    login(client, name="Rajesh Menon")
    assert client.post("/api/start/snapshot", json={"experiences": ["Sales"], "industry": "Pharma", "years": 20}).status_code == 200
    d = client.get("/api/my-website").json()
    assert d["has_niche"] is True
    seen = []
    orig = S.write

    async def spy(kind, system, material, task, check, fake):
        seen.append(material)
        return await orig(kind, system, material, task, check, fake)
    S.write = spy
    try:
        r = _build(client, what_you_do="")
        assert r.status_code == 200, r.text
        run(S.drain(mdb))
    finally:
        S.write = orig
    assert seen and "FINALIZED NICHE BLUEPRINT" in seen[0]
    assert client.get("/api/my-website").json()["site"]["status"] == "live"


def test_failed_writes_go_back_in_line_then_fail_kindly(client, mdb, monkeypatch):
    login(client)
    _build(client)

    async def broken(*a, **k):
        raise ValueError("bad copy")
    monkeypatch.setattr(S, "write", broken)
    for attempt in (1, 2):
        run(S.work_once(mdb))
        assert run(mdb.hosted_sites.find_one({}))["status"] == "queued", attempt
    run(S.work_once(mdb))
    site = client.get("/api/my-website").json()["site"]
    assert site["status"] == "failed" and site["error"] == S.FAILED


def test_stale_builds_are_requeued(client, mdb):
    login(client)
    _build(client)
    run(mdb.hosted_sites.update_one({}, {"$set": {"status": "building", "attempts": 1,
                                                  "build_started_at": "2020-01-01T00:00:00+00:00"}}))
    run(S.requeue(mdb, True))
    assert run(mdb.hosted_sites.find_one({}))["status"] == "queued"
    run(mdb.hosted_sites.update_one({}, {"$set": {"status": "building"}}))
    run(S.requeue(mdb, False))                                    # a restart: back in line, the attempt given back
    d = run(mdb.hosted_sites.find_one({}))
    assert d["status"] == "queued" and d["attempts"] == 0


def test_rebuild_keeps_design_and_colours(client, mdb):
    login(client)
    first = _live(client, mdb)
    again = _live(client, mdb, what_you_do="I now help hospital groups in Maharashtra cut insurance claim rejections.")
    assert (again["template"], again["palette"], again["industry"]) == (first["template"], first["palette"], first["industry"])


def test_different_colours_never_repeat(client, mdb):
    login(client)
    site = _live(client, mdb)
    seen = {si.pal_key(site["palette"])}
    for _ in range(4):
        site = client.post("/api/my-website/colours").json()["site"]
        key = si.pal_key(site["palette"])
        assert key not in seen and site["template"] == site["template"]
        seen.add(key)


def test_two_members_in_one_industry_never_look_alike(client, mdb):
    sites = []
    for i in range(6):
        login(client, phone=f"98765432{10 + i}", name=f"Member {i}")
        sites.append(_live(client, mdb, slug=f"member-{i}"))
    assert len({s["template"] for s in sites}) == 6
    assert len({si.pal_key(s["palette"]) for s in sites}) == 6


def test_only_approved_templates_are_handed_out(client, mdb):
    qa_login(client, role="admin")
    for n in (3, 4):
        assert client.post(f"/api/admin/site-templates/{n}/status", json={"status": "approved"}).status_code == 200
    got = []
    for i in range(3):
        login(client, phone=f"98765432{20 + i}", name=f"Member {i}")
        got.append(_live(client, mdb, slug=f"approved-{i}")["template"])
    assert set(got) <= {3, 4} and set(got) == {3, 4}


def test_visibility_and_admin_take_down(client, mdb):
    login(client)
    site = _live(client, mdb)
    assert client.post("/api/my-website/visibility", json={"online": False}).json()["site"]["online"] is False
    assert client.get("/i/rajesh-menon").status_code == 404
    client.post("/api/my-website/visibility", json={"online": True})
    qa_login(client, role="admin")
    rows = client.get("/api/admin/hosted-sites").json()["sites"]
    assert rows[0]["slug"] == "rajesh-menon" and rows[0]["name"] == "Asha" and "answers" not in rows[0]
    assert client.post(f"/api/admin/hosted-sites/{site['id']}/visibility", json={"online": False}).status_code == 200
    qa_login(client, phone="9876543210")                         # back as the member (a second OTP would wait 30 s)
    r = client.post("/api/my-website/visibility", json={"online": True})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "admin_offline"
    _live(client, mdb)                                            # a rebuild does not bring it back either
    assert client.get("/i/rajesh-menon").status_code == 404


def test_admin_routes_are_admin_only(client):
    login(client)
    assert client.get("/api/admin/hosted-sites").status_code == 403
    assert client.get("/api/admin/site-templates").status_code == 403


def test_photo_logo_upload_and_remove(client, mdb):
    login(client)
    r = client.post("/api/my-website/asset/photo", files={"file": ("me.png", PNG, "image/png")})
    assert r.status_code == 200 and r.json()["site"]["photo"] is True
    site = r.json()["site"]
    img = client.get(f"/api/public/site-assets/{site['id']}/photo?v={site['asset_v']['photo']}")
    assert img.status_code == 200 and img.content == PNG and img.headers["content-type"] == "image/png"
    _live(client, mdb)
    assert f"site-assets/{site['id']}/photo" in client.get("/i/rajesh-menon").text
    assert client.post("/api/my-website/asset/logo", files={"file": ("x.txt", b"hello", "text/plain")}).status_code == 400
    assert client.post("/api/my-website/asset/logo", files={"file": ("big.png", b"0" * (5 * 1024 * 1024 + 1), "image/png")}).status_code == 400
    r = client.delete("/api/my-website/asset/photo")
    assert r.json()["site"]["photo"] is False
    assert client.get(f"/api/public/site-assets/{site['id']}/photo").status_code == 404
    assert run(mdb.blobs.count_documents({})) == 0


def test_enquiries_reach_the_member_and_are_rate_limited(client, mdb):
    login(client)
    _live(client, mdb)
    ok = {"name": "Meera Shah", "email": "meera@example.com", "message": "Can we talk about our stock-outs?"}
    assert client.post("/api/public/sites/rajesh-menon/enquiry", json={**ok, "website": "spam.example"}).json() == {"ok": True}
    assert run(mdb.site_enquiries.count_documents({})) == 0       # honeypot: silently dropped
    assert client.post("/api/public/sites/rajesh-menon/enquiry", json={**ok, "email": "nope"}).status_code == 422
    for _ in range(5):
        assert client.post("/api/public/sites/rajesh-menon/enquiry", json=ok).status_code == 200
    assert client.post("/api/public/sites/rajesh-menon/enquiry", json=ok).status_code == 429
    rows = client.get("/api/my-website/enquiries").json()["enquiries"]
    assert len(rows) == 5 and rows[0]["name"] == "Meera Shah" and "ip_hash" not in rows[0] and "ip" not in rows[0]
    assert client.get("/api/my-website").json()["site"]["enquiries"] == 5
    assert run(mdb.inbox.count_documents({"kind": "site_lead"})) == 5
    assert client.post("/api/public/sites/no-such-site/enquiry", json=ok).status_code == 404


def test_extra_pages_and_employz_are_l2(client, mdb):
    login(client)
    _live(client, mdb)
    r = client.post("/api/my-website/pages", json={"key": "faq", "answers": {}})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "locked"
    assert client.get("/api/my-website/employz", params={"origin": "https://hub.example"}).status_code == 403


def test_l2_extra_pages_written_in_the_same_design(client, mdb):
    qa_login(client, plan="l2")
    d = client.get("/api/my-website").json()
    assert d["employz"] is True and len(d["page_types"]) == 14
    assert client.post("/api/my-website/pages", json={"key": "faq"}).status_code == 400   # not live yet
    _live(client, mdb, slug="demo-member")
    site = client.post("/api/my-website/pages", json={"key": "privacy", "answers": {"business": "Menon Advisory"}}).json()["site"]
    assert site["extra_pages"][0]["status"] == "live"                                     # standard page, no AI
    r = client.post("/api/my-website/pages", json={"key": "pricing", "answers": {"packages": "Diagnostic Review - ₹1.5 lakh", "junk": "x"}})
    page = r.json()["site"]["extra_pages"][0]
    assert page["key"] == "pricing" and page["status"] == "queued" and page["answers"] == {"packages": "Diagnostic Review - ₹1.5 lakh"}
    assert client.post("/api/my-website/pages", json={"key": "pricing"}).status_code == 409
    client.post("/api/my-website/pages", json={"key": "faq"})
    run(S.drain(mdb))
    site = client.get("/api/my-website").json()["site"]
    assert {p["key"]: p["status"] for p in site["extra_pages"]} == {"pricing": "live", "faq": "live", "privacy": "live"}
    home = client.get("/i/demo-member").text
    assert "/i/demo-member/pricing" in home and "ed-more-list" in home              # 3 extras: under More
    assert "Menon Advisory" in client.get("/i/demo-member/privacy").text
    assert "Diagnostic Review" in client.get("/i/demo-member/pricing").text
    code = client.get("/api/my-website/employz", params={"origin": "https://hub.example"}).json()["pages"]
    assert [p["path"] for p in code] == ["home", "about", "services", "contact"] + [k for k in sp.ORDER if k in ("pricing", "faq", "privacy")]
    contact = next(p for p in code if p["page"] == "contact")
    assert 'href="/about"' in contact["code"] and "hs-form" not in contact["code"] and len(contact["seo_title"]) <= 60
    assert client.get("/api/my-website/employz", params={"origin": "javascript:x"}).status_code == 400
    assert client.delete("/api/my-website/pages/pricing").status_code == 200
    assert client.get("/i/demo-member/pricing").status_code == 404
    assert client.delete("/api/my-website/pages/pricing").status_code == 404


def test_extra_page_without_material_never_invents_fees_or_quotes(mdb):
    from features.hosted_sites import copy as C
    for key in ("pricing", "testimonials"):
        d = C.fake_page("CONSULTANT NAME (shown on the site): A\n\nMATERIAL FOR THIS PAGE (their own words):\n(nothing given)", key)
        assert d["sections"][0]["type"] not in ("pricing", "testimonials")


def test_template_admin(client):
    qa_login(client, role="admin")
    d = client.get("/api/admin/site-templates").json()
    assert d["built"] == 100 and d["batch_size"] == 25 and len(d["templates"]) == 100 and d["approved"] == 0
    assert d["templates"][0]["status"] == "awaiting" and d["samples"] and "home" in d["pages"]
    assert client.post("/api/admin/site-templates/1/status", json={"status": "bogus"}).status_code == 422
    assert client.post("/api/admin/site-templates/101/status", json={"status": "approved"}).status_code == 422
    client.post("/api/admin/site-templates/7/status", json={"status": "rejected"})
    r = client.post("/api/admin/site-templates/approve-batch", json={"batch": 1}).json()
    assert r["skipped_rejected"] == [7] and len(r["approved"]) == 24
    assert client.post("/api/admin/site-templates/approve-batch", json={"batch": 5}).status_code == 404
    d = client.get("/api/admin/site-templates").json()
    assert d["approved"] == 24 and d["next"] == 1
    p = client.get("/api/admin/site-templates/42/preview", params={"sample": 1, "page": "services"})
    assert p.status_code == 200 and "layout" in p.json()["html"] or 'class="ed-site"' in p.json()["html"]
    for bad in ({"n": 0}, {"n": 101}, {"n": 1, "sample": 99}, {"n": 1, "page": "nope"}):
        n = bad.pop("n")
        assert client.get(f"/api/admin/site-templates/{n}/preview", params=bad).status_code == 404
    assert sd.BUILT == 100
