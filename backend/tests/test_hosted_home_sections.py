"""Website Builder home page: an About section, an FAQ and (from real client quotes only) testimonials, on the home
page alone. Quotes the member never gave are dropped, and a section the writer leaves out is borrowed from the About
or Services page."""
from conftest import login, run

from features.hosted_sites import copy as C
from features.hosted_sites import service as S
from features.hosted_sites.engine import designs as sd
from features.hosted_sites.engine.render import render_page, seed_from

ANSWERS = {"what_you_do": "I help owner-led pharma distributors in Pune cut stock-outs and free up working capital.",
           "services": "Inventory review - 6 weeks - ₹1.5 lakh", "proof": "", "about": "22 years in pharma supply chain.",
           "email": "rajesh@example.com", "phone": "+91 98111 77701", "city": "Pune", "booking_url": ""}
QUOTE = '"Rajesh cut our stock-outs from nine days a month to two." - Anil Shah, Owner, Shah Pharma'
MATERIAL = ("CONSULTANT NAME (shown on the site): Rajesh Menon\n\nPROOF: RESULTS, CLIENT QUOTES, NUMBERS (their own words):\n"
            + QUOTE)
HERO = {"type": "hero", "headline": "Fewer stock-outs"}
CTA = {"type": "cta", "headline": "Talk to Rajesh"}
REST = {"about": [{"type": "story", "headline": "Why", "paragraphs": ["One.", "Two.", "Three.", "Four."]}, CTA],
        "services": [{"type": "offers", "items": [{"name": "Review"}]}, {"type": "faq", "items": [{"q": "How?", "a": "Talk."}]}, CTA]}


def kinds(sections):
    return [s["type"] for s in sections]


def _site(client, mdb, **over):
    login(client, name="Rajesh Menon")
    r = client.post("/api/my-website/build", json={"slug": "rajesh-menon", "answers": {**ANSWERS, **over}})
    assert r.status_code == 200, r.text
    run(S.drain(mdb))
    return run(mdb.hosted_sites.find_one({"slug": "rajesh-menon"}))


def test_home_gets_about_and_faq_and_no_testimonials_without_quotes(client, mdb):
    site = _site(client, mdb)
    home = kinds(site["pages"]["home"])
    assert home[0] == "hero" and home[-1] == "cta" and "story" in home and "faq" in home and "testimonials" not in home
    html = client.get("/i/rajesh-menon").text
    assert "d-story" in html and "d-faq" in html and "d-quotes" not in html
    for page in ("about", "services", "contact"):            # only the home page changes
        assert "testimonials" not in kinds(site["pages"][page])
    assert kinds(site["pages"]["contact"]).count("story") == 0 and kinds(site["pages"]["services"]).count("story") == 0


def test_real_quotes_become_testimonials_on_the_home_page(client, mdb):
    site = _site(client, mdb, proof=QUOTE)
    t = next(s for s in site["pages"]["home"] if s["type"] == "testimonials")
    assert t["items"] == [{"quote": "Rajesh cut our stock-outs from nine days a month to two.", "name": "Anil Shah",
                           "role": "Owner, Shah Pharma"}]
    html = client.get("/i/rajesh-menon").text
    assert "d-quotes" in html and "Anil Shah" in html and "nine days a month to two" in html
    assert "testimonials" not in kinds(site["pages"]["about"])


def test_invented_quotes_are_dropped_and_unknown_names_hidden():
    made_up = {"quote": "Rajesh transformed our whole business and we doubled revenue.", "name": "Priya Rao", "role": "CEO"}
    stitched = {"quote": "Shah Pharma cut days to two with Rajesh.", "name": "Anil Shah"}            # their words, reordered
    reworded = {"quote": "Rajesh cut our stock-outs from nine days a month to two!", "name": "Someone Else", "role": "Owner"}
    home = [HERO, {"type": "testimonials", "items": [made_up, stitched, reworded]}, CTA]
    out = C.home_sections(home, REST, MATERIAL)
    t = next(s for s in out if s["type"] == "testimonials")
    assert t["items"] == [{"quote": reworded["quote"], "name": "A client", "role": "Owner"}]
    only_fake = C.home_sections([HERO, {"type": "testimonials", "items": [made_up]}, CTA], REST, MATERIAL)
    assert "testimonials" not in kinds(only_fake)                    # nothing real left: the section goes


def test_missing_about_and_faq_are_borrowed_and_placed():
    out = C.home_sections([HERO, {"type": "compare"}, {"type": "steps"}, CTA], REST, MATERIAL)
    assert kinds(out) == ["hero", "story", "compare", "steps", "faq", "cta"]
    assert out[1]["paragraphs"] == ["One.", "Two.", "Three."]        # a short About on the home page
    assert len(REST["about"][0]["paragraphs"]) == 4                  # the About page keeps its full story
    dup = C.home_sections([HERO, {"type": "story", "paragraphs": ["A"]}, {"type": "story"}, {"type": "faq"}, {"type": "faq"}, CTA], REST, MATERIAL)
    assert kinds(dup) == ["hero", "story", "faq", "cta"]


def test_every_template_keeps_its_flow_and_renders_the_new_home_sections():
    home = [HERO, {"type": "story", "eyebrow": "About", "headline": "Why", "paragraphs": ["One.", "Two."]},
            {"type": "compare", "before": {"items": ["a", "b", "c"]}, "after": {"items": ["d", "e", "f"]}},
            {"type": "steps", "items": [{"title": "x", "text": "y"}] * 3},
            {"type": "testimonials", "headline": "What clients say", "items": [{"quote": "Real words.", "name": "Anil Shah"}]},
            {"type": "faq", "headline": "Questions", "items": [{"q": "How?", "a": "Talk."}]}, CTA]
    for flow in range(len(sd.FLOWS)):
        got = kinds(sd._reorder(home, flow))
        assert got[0] == "hero" and got[-2:] == ["faq", "cta"]
        assert got[1:-2] == [k for k in sd.FLOWS[flow] if k in ("story", "compare", "steps", "testimonials")]
    spec = {"industry": "healthcare", "brand": {"name": "Rajesh Menon"}, "sections": home}
    for n in range(1, sd.BUILT + 1):
        page, _ = render_page(spec, seed_from("u"), {"v": 2, "n": n})
        assert "d-story" in page and "d-quotes" in page and "d-faq" in page, n


def test_owner_preview_shows_sample_testimonials_the_public_never_sees(client, mdb):
    _site(client, mdb)
    assert client.get("/api/my-website").json()["site"]["sample_testimonials"] is True
    preview = client.get("/api/my-website/preview/home")
    assert preview.status_code == 200 and "d-quotes" in preview.text and "Sample section" in preview.text
    assert "Only you see this" in preview.text and "d-story" in preview.text and "d-faq" in preview.text
    for url in ("/i/rajesh-menon", "/api/public/sites/rajesh-menon/page/home"):
        public = client.get(url).text
        assert "d-quotes" not in public and "Sample section" not in public and "Client name" not in public
    assert "Sample section" not in client.get("/api/my-website/preview/about").text      # home page only
    assert client.get("/api/my-website/preview/pricing").status_code == 404


def test_preview_needs_the_owner(client, mdb):
    _site(client, mdb)
    client.cookies.clear()
    assert client.get("/api/my-website/preview/home").status_code == 401
    login(client, phone="9876500099", name="Someone Else")
    assert client.get("/api/my-website/preview/home").status_code == 404


def test_real_quotes_replace_the_samples(client, mdb):
    _site(client, mdb, proof=QUOTE)
    assert client.get("/api/my-website").json()["site"]["sample_testimonials"] is False
    preview = client.get("/api/my-website/preview/home").text
    assert "Anil Shah" in preview and "Sample section" not in preview
    assert C.with_sample_testimonials([HERO, {"type": "faq"}, CTA])[1]["type"] == "testimonials"
