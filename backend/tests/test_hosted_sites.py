"""Website tab: the rules and the engine (ported from the handoff's test_hosted_sites.py and test_site_engine.py).
The API, queue and admin are in test_hosted_sites_api.py. The source hub's tests of its older v1 layouts need a fixture
the handoff did not include (fixtures/site_spec_sample.json); this hub only uses the v2 templates, which are covered."""
import json
import re
from pathlib import Path

from features.hosted_sites import copy as C
from features.hosted_sites import service as hs
from features.hosted_sites.engine import designs as sd
from features.hosted_sites.engine import industries as si
from features.hosted_sites.engine import pages as sp
from features.hosted_sites.engine.render import FAMILIES, render_page, seed_from
from features.hosted_sites.engine.templates import TEMPLATE_COUNT, get_template

SAMPLES = json.loads((Path(hs.__file__).parent / "engine" / "samples.json").read_text())




def test_slug_rules():
    assert hs.clean_slug("  Anita Deshmukh!! ") == "anita-deshmukh"
    assert hs.slug_problem("ab") and hs.slug_problem("admin") and not hs.slug_problem("anita-deshmukh")


def test_scrub_removes_placeholders():
    out = C.scrub([{"type": "hero", "headline": "Faster claims [EDIT: add number]", "stats": [{"n": "[ADD: figure]", "label": ""}]}])
    assert out == [{"type": "hero", "headline": "Faster claims"}]


def test_render_contact_page_has_form_and_site_links():
    site = {"id": "s1", "user_id": "u1", "slug": "demo-site", "template": 3, "palette": FAMILIES["finance"]["palettes"][1], "answers": {"display_name": "Demo Person", "email": "d@x.in"},
            "frame": {"industry": "finance", "tagline": "Cash for growing firms"},
            "pages": {"contact": [{"type": "contact", "headline": "Write to me", "steps": [{"title": "A", "text": "B"}]}, {"type": "cta", "headline": "Talk", "text": "Soon"}]}}
    page = hs.render_site_page(site, "contact")
    assert 'data-slug="demo-site"' in page and 'href="/i/demo-site/about"' in page and "mailto:d@x.in" in page
    assert "Employz" not in page.split("<style>")[0] and FAMILIES["finance"]["palettes"][1]["accent"] in page


def test_soften_removes_reach_and_proven_claims():
    m = "I help hospitals reduce claim rejections."
    assert C.soften("Based in Chennai, working with practitioners across India", m) == "Based in Chennai"
    assert C.soften(["Works with practitioners across India", "Focus on claims"], m) == ["Focus on claims"]
    assert C.soften("I am based in Indore but I work with agencies across India. The engagement can be remote.", m) == "I am based in Indore. The engagement can be remote."
    assert C.soften("Formalities work the same across India. Most of it is online.", m) == "Formalities work the same. Most of it is online."
    assert C.soften("Proven systems.", m) == "Tested systems."
    assert C.soften("Clients across India", "I work with clients across India") == "Clients across India"


def test_allocation_rules_hold_for_500_sites():
    import random
    random.seed(4)
    keys, existing, pool = list(si.INDUSTRIES), [], list(range(1, 101))
    for i in range(500):
        ind = random.choice(keys[:20])
        n, pal = si.allocate(ind, existing, pool, random.randrange(10 ** 6))
        existing.append({"industry": ind, "template": n, "pal": si.pal_key(pal)})
    assert sorted(e["template"] for e in existing[:100]) == pool  # first 100 sites: 100 different templates
    for ind in keys[:20]:
        mine = [e for e in existing if e["industry"] == ind]
        assert len({e["pal"] for e in mine}) == len(mine)
        assert len({e["template"] for e in mine}) == len(mine)  # under 100 per industry here
    for n in pool:
        on = [e["pal"] for e in existing if e["template"] == n]
        assert len(on) == len(set(on))


def test_53_industries_and_fallback():
    assert len(si.INDUSTRIES) == 53 and si.normalise("something odd") == "consulting" and si.normalise("Funeral Services") == "funeral"
    assert all(si.contrast(si.legible(si.palette(k, i))["accent"], si.palette(k, i)["ink"]) >= 3.9 for k in si.INDUSTRIES for i in range(12))


def test_soften_drops_sentences_with_figures_the_member_never_gave():
    m = "I help factories cut changeover time. Diagnostic review costs ₹2.5 lakh. One client improved by 30%."
    assert C.soften("I saw owners turning away ₹8-lakh orders. The issue was never skill.", m) == "The issue was never skill."
    assert C.soften("Review for ₹2.5 lakh. Results of 30% in six months.", m) == "Review for ₹2.5 lakh. Results of 30% in six months."
    assert C.soften([{"type": "stats", "stats": [{"n": "45%", "label": "less waste"}]}], m) == []


def _site_with_extras(keys):
    sec = [{"type": "faq", "eyebrow": "E", "headline": "H", "lede": "L", "items": [{"q": "Q", "a": "A"}]}, {"type": "cta", "headline": "Talk", "text": "Soon"}]
    return {"id": "s1", "user_id": "u1", "slug": "demo-site", "template": 40, "palette": FAMILIES["finance"]["palettes"][1], "answers": {"display_name": "Demo Person", "email": "d@x.in"},
            "frame": {"industry": "finance", "tagline": "Cash for growing firms"}, "pages": {p: sec for p in hs.PAGES},
            "extra": {k: {"status": "live", "sections": sp.privacy_sections("Demo Person", {"email": "d@x.in"}, "") if k == "privacy" else sec} for k in keys}}


def test_extra_pages_menu_and_more():
    two = _site_with_extras(["faq", "pricing"])
    assert [n["label"] for n in hs.nav_items(two, lambda p: p)] == ["Home", "About", "Services", "FAQ", "Pricing", "Contact"]
    many = _site_with_extras(["faq", "pricing", "team", "privacy"])
    nav = hs.nav_items(many, lambda p: p)
    assert [n["label"] for n in nav] == ["Home", "About", "Services", "Contact", "More"] and len(nav[-1]["more"]) == 4
    page = hs.render_site_page(many, "privacy")
    assert 'href="/i/demo-site/team"' in page and "ed-more-list" in page and "Privacy Policy and Terms of Use" in page and "d@x.in" in page
    assert "hs-form" in hs.render_site_page(_site_with_extras(["free-resources"]), "free-resources")
    assert [p["path"] for p in hs.employz_pages(many, "https://hub.example")][4:] == ["faq", "pricing", "team", "privacy"]


def test_member_photo_shows_on_home_and_about_for_every_template():
    for n in range(1, 101):
        site = _site_with_extras([])
        site.update(template=n, assets={"photo": {"v": "abc"}})
        site["pages"]["home"] = [{"type": "hero", "eyebrow": "E", "headline": "Head", "sub": "Sub"}, {"type": "cta", "headline": "Talk", "text": "Soon"}]
        site["pages"]["about"] = [{"type": "story", "headline": "H", "paragraphs": ["a", "b"]}, {"type": "cta", "headline": "Talk", "text": "Soon"}]
        assert "site-assets/s1/photo" in hs.render_site_page(site, "home"), n
        assert "site-assets/s1/photo" in hs.render_site_page(site, "about"), n


def test_100_templates_are_unique_layouts():
    keys = {(t["hero"], t["head"], t["flow"]) for t in (get_template(n) for n in range(1, TEMPLATE_COUNT + 1))}
    assert len(keys) == 100
    for n in range(1, 100):
        a, b = get_template(n), get_template(n + 1)
        assert a["hero"] != b["hero"] and a["flow"] != b["flow"]


def test_v2_openings_are_unique_and_neighbours_share_no_section_design():
    ts = [sd.get_template(n) for n in range(1, sd.BUILT + 1)]
    # (the source test still said BUILT == 25 openings; templates 26-100 pair each opening with another header)
    assert len({(t["hero"], t["head"]) for t in ts}) == sd.BUILT and len(sd.HEROES) == len(sd.HEADERS) == sd.OPENINGS
    assert all(len(v) >= 12 for v in sd.LIB.values()) and len(sd.CARDS) >= 12 and len(sd.KITS) == 20
    for a, b in zip(ts, ts[1:]):
        assert a["kit"] != b["kit"] and a["flow"] != b["flow"]
        assert all(a[k] != b[k] for k in sd._DIMS), (a["n"], [k for k in sd._DIMS if a[k] == b[k]])
        assert not {a["for"], a["principles"], a["dark"]} & {b["for"], b["principles"], b["dark"]}


def test_v2_every_template_renders_every_sample_page_cleanly():
    homes = set()
    for n in range(1, sd.BUILT + 1):
        for k, sample in enumerate(SAMPLES):
            for name, spec in sample["pages"].items():
                page, v = render_page(spec, seed_from("same-user"), {"v": 2, "n": n})
                css, body = page.split("<style>")[1].split("</style>")
                assert "§" not in page and "@BOX" not in page and "&{" not in css and "& ." not in css
                assert page.startswith('<link rel="preconnect"') and page.rstrip().endswith("</script>") and len(page) < 70000
                tones = "".join("D" if "ed-dark" in c else "L" for c in re.findall(r'<section class="(ed-sec[^"]*)"', body))
                assert "DD" not in tones, (n, k, name)
                assert "d-quotes" not in body or "d-q\"" in body  # no empty testimonial band
                if name == "home" and k == 0:
                    homes.add(re.sub(r">[^<]+<", "><", body))
    assert len(homes) == sd.BUILT


def test_v2_sparse_sample_drops_empty_sections_and_never_uses_a_portrait_standin():
    for n in range(1, 26):
        page, _ = render_page(SAMPLES[1]["pages"]["home"], seed_from("u"), {"v": 2, "n": n})
        assert "What clients say" not in page
