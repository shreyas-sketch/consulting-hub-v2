"""Extra pages a member can add to a hosted website: the 14 page types, their questions and writing briefs."""

RULE = """
MODE "MATERIAL GIVEN": build the page from "MATERIAL FOR THIS PAGE". Keep its facts, names and figures exactly as written and present them as real work. Do not add typical, hypothetical or extra items beyond what was given; a page with one real item is fine. Ignore the NO-MATERIAL line.
MODE "NO MATERIAL": write general content from the niche and follow the NO-MATERIAL line exactly.
General content never contains made-up client names, quotes, figures, fees, awards, articles, events or people.
Return this JSON object: {"sections": [section objects in the order given], "seo": "one sentence under 155 characters for search engines"}
The first section must carry "eyebrow", "headline" and "lede"; it becomes the page heading."""


def _q(qid: str, label: str, example: str) -> dict:
    return {"id": qid, "label": label, "example": example}


# key: (menu label, what it holds, allowed opening sections, questions, brief)
PAGE_TYPES = {
    "case-studies": ("Case Studies", "Client stories: the problem, what was done, the outcome", ("offers",), [
        _q("cases", "Describe one to three pieces of client work", "A Pune auto-parts maker had 9 days of stock-outs a month. I rebuilt their reorder rules in 6 weeks. Stock-outs fell to 2 days."),
        _q("naming", "Can clients be named?", "No names. Say 'a mid-sized auto-parts maker in Pune'."),
        _q("results", "Any other results you want shown", "Working capital released: ₹1.2 crore across three clients."),
    ], """PAGE: Case Studies / Results. Sections: offers (one item per case: "name" = a short title of the situation, "for" = the kind of client, "text" = the problem and what was done, "includes" = the outcomes as short lines; no price, duration or format), compare (before and after the work), cta.
NO-MATERIAL: there are no real cases. Headline says these are typical situations the consultant is called into. Every item is worded as typical ("A typical situation: ..."), never as a past client, and "includes" lists what the work aims at, not achieved results."""),
    "testimonials": ("Testimonials", "What clients said", ("testimonials", "gains"), [
        _q("quotes", "Paste what clients said, with their name and role", "\"Our month-end close went from 12 days to 5.\" - Meera Shah, CFO, a logistics firm"),
        _q("permission", "Any quotes to show without a name?", "Show the second quote as 'Plant head, packaging company'."),
    ], """PAGE: Testimonials. Sections: testimonials (every quote given, word for word, with name and role as given), gains (what clients value in the work), cta.
NO-MATERIAL: no quotes were given, so there is NO testimonials section. Open with gains: headline about what clients can expect from working with the consultant, items are short promises about how they work. Then steps (how the working relationship runs), cta. Show no quotes."""),
    "faq": ("FAQ", "Common questions and the member's answers", ("faq",), [
        _q("questions", "Questions clients ask you most, with your answers", "Do you work on site? Yes, two days a week at the plant, the rest remote."),
        _q("objections", "Doubts people raise before hiring you", "We already have an ERP. Why do we need you?"),
        _q("terms", "Anything on fees, timelines or contracts you want answered", "Engagements start with a 2-week review. 50% advance."),
    ], """PAGE: FAQ. Sections: faq (8 to 10 items {q, a}; use the member's questions and answers first), cta.
NO-MATERIAL: write the questions a buyer in this niche would ask about fit, approach, involvement needed from their team and how to start. Answers stay general: no fees, durations or guarantees."""),
    "pricing": ("Pricing", "Named packages, what is included, the fee", ("pricing", "steps"), [
        _q("packages", "Package names and the fee for each", "Diagnostic Review - ₹1.5 lakh. Implementation Sprint - ₹6 lakh. Monthly Retainer - ₹75,000 per month."),
        _q("includes", "What each package includes", "Diagnostic: 2 site days, data review, a written report with priorities."),
        _q("terms", "Payment terms, GST or other notes", "GST extra. 50% advance, balance on the report."),
    ], """PAGE: Pricing / Packages. Sections: pricing ("headline", "eyebrow", "lede", "plans" [{name, price, period, text, includes[3-6], featured}] with fees exactly as given, "note" for terms only if given), gains (what every engagement includes), faq (3-4 questions about fees and scope), cta.
NO-MATERIAL: no fees were given, so there is NO pricing section and no amounts anywhere. Open with steps: headline on how an engagement is scoped and priced after a first conversation. Then gains, faq, cta inviting an enquiry."""),
    "insights": ("Insights", "Short articles the member supplies", ("faq",), [
        _q("articles", "Paste one to four short articles or posts", "Why most reorder levels are wrong: they were set once, years ago, and nobody owns them..."),
        _q("topics", "Topics you hold a strong view on", "Safety stock is a management decision, not a formula."),
    ], """PAGE: Blog / Insights, a single page of short reads. Sections: faq (3 to 5 items where "q" is the title of the piece and "a" is the piece itself in 3-5 sentences; use the member's articles, shortened, in their words), principles (the beliefs behind the work), cta.
NO-MATERIAL: write short points of view on the niche drawn from the niche material. Opinions and reasoning only: no statistics, studies, client stories or anecdotes."""),
    "how-i-work": ("How I Work", "The member's process, step by step", ("steps",), [
        _q("steps", "Your steps, from first call to finish", "1. Two-week review. 2. Agree three priorities. 3. Weekly working sessions. 4. Hand over with a tracker."),
        _q("involvement", "What you need from the client's team", "One owner from operations and two hours a week from finance."),
        _q("rules", "How you prefer to work", "I work with the people who run the process, not only with the owner."),
    ], """PAGE: How I Work. Sections: steps (4-6 items; the member's steps as given), principles (working rules), faq (3-4 practical questions), cta.
NO-MATERIAL: describe a sensible sequence for this niche (understand, agree priorities, do the work together, hand over) without durations, counts or deliverable names."""),
    "industries": ("Industries", "The sectors and types of company the member works with", ("gains",), [
        _q("sectors", "Sectors you work with", "Auto components, packaging, FMCG distribution."),
        _q("size", "Size and type of company", "Family-owned manufacturers with ₹50 to ₹500 crore turnover."),
        _q("why", "Why these sectors", "I spent 20 years in auto-component plants."),
    ], """PAGE: Industries I Serve. Sections: gains (the sectors as short lines), for (items {title, text}: one per sector or company type, saying the problem the consultant solves there), cta.
NO-MATERIAL: use only the sectors and company types the niche material names; if it names one, write about that one and its kinds of company. Do not add sectors."""),
    "who-i-work-with": ("Who I Work With", "The ideal client, and who is not a fit", ("compare",), [
        _q("ideal", "Your ideal client", "Owner-led manufacturers who want numbers they can trust every Monday."),
        _q("not_fit", "Who is not a fit", "Firms looking for a one-day training or a software recommendation."),
        _q("signs", "Signs that someone needs you now", "Stock value keeps rising while sales are flat."),
    ], """PAGE: Who I Work With. Sections: compare ("before" = {title: "Not the right fit", items}, "after" = {title: "A good fit", items}), for (items {title, text}: signs it is time to talk), cta.
NO-MATERIAL: derive the fit from the niche material; the not-a-fit list stays polite and general."""),
    "free-resources": ("Free Resources", "A guide, checklist or template visitors can ask for", ("offers",), [
        _q("resources", "What can visitors ask you for?", "A 12-point inventory health checklist (PDF). A reorder-level calculator (Excel)."),
        _q("who", "Who is each one for?", "Plant heads and finance heads of manufacturers."),
    ], """PAGE: Free Resources. Visitors request a resource through the form on this page. Sections: offers (one item per resource: "name", "for", "text", "includes" = what is inside; no price, duration or format), steps (3 items: write in with the form below, the consultant sends it personally, a short call if useful), cta.
NO-MATERIAL: no resource exists, so offer none by name. One offers item: "Notes on request" - the consultant will share their thinking on a question from this niche when a visitor writes in. "includes" lists the kinds of question they can help with."""),
    "speaking": ("Speaking", "Talks and training the member offers", ("offers",), [
        _q("topics", "Talks or workshops you offer", "Half-day workshop: Working capital for plant managers."),
        _q("audience", "Who they are for", "Industry associations, leadership teams, MBA programmes."),
        _q("past", "Where you have spoken (only real events)", "CII Pune manufacturing conclave 2024."),
    ], """PAGE: Speaking & Workshops. Sections: offers (one item per talk or workshop: "name", "for" = audience, "text", "format" and "duration" only if given, "includes" = what the audience takes away; no price), gains (past events exactly as given; leave this section out if none were given), cta.
NO-MATERIAL: offer two or three talk topics drawn from the niche, worded as available topics. No past events, audiences sizes or organisers."""),
    "book-a-call": ("Book a Call", "What happens on the first call and how to book it", ("steps",), [
        _q("call", "What happens on the first call?", "30 minutes. You describe the problem, I ask about your numbers, we decide if a review makes sense."),
        _q("prepare", "What should they keep ready?", "Last 3 months of stock and sales figures."),
        _q("who", "Who should join?", "The owner or CFO, and the person who runs operations."),
    ], """PAGE: Book a Call. Sections: steps (3-4 items: what happens on the first call, as given), gains (what to keep ready and who should join), cta (invites them to book).
NO-MATERIAL: describe a first conversation in general terms (they describe the problem, the consultant asks questions, both decide the next step). No call length, no "free", no promises of a report."""),
    "media": ("Media", "Articles, interviews, awards and memberships", ("gains",), [
        _q("mentions", "Articles, interviews or podcasts (only real ones)", "Interviewed by The Economic Times on MSME credit, March 2024."),
        _q("awards", "Awards and recognitions", "Best Operations Leader, ISCM 2019."),
        _q("memberships", "Professional memberships", "Fellow, Institute of Cost Accountants of India."),
    ], """PAGE: Media & Recognition. Sections: gains (every mention, award and membership exactly as given, one per line), for (items {title, text}: topics the consultant can comment on), cta.
NO-MATERIAL: there are no mentions or awards, so list none. Headline is about topics the consultant can speak to for journalists and event organisers; gains lists those topics; then for, cta."""),
    "team": ("Team", "People the member works with", ("gains",), [
        _q("people", "Names and roles of your team or associates", "Anil Kulkarni - data analyst. Priya Nair - process trainer."),
        _q("how", "How you work together", "I lead every engagement; associates join for data work and training."),
    ], """PAGE: Team & Associates. Sections: gains (one line per person: "Name - role", exactly as given), principles (how the team works with a client), cta.
NO-MATERIAL: no people were given, so name nobody. Say the client works with the consultant directly; gains lists what that means for the client; then principles, cta."""),
    "privacy": ("Privacy & Terms", "A standard policy page for a consultant's website", ("faq",), [
        _q("business", "Business or firm name to show (optional)", "Menon Advisory"),
    ], ""),
}
ORDER = list(PAGE_TYPES)


def label(key: str) -> str:
    return PAGE_TYPES[key][0]


def types_view() -> list:
    return [{"key": k, "label": v[0], "holds": v[1], "questions": v[3]} for k, v in PAGE_TYPES.items()]


def task(key: str) -> str:
    return PAGE_TYPES[key][4] + RULE


def privacy_sections(name: str, a: dict, business: str) -> list:
    who = business.strip() or name
    reach = " or ".join(x for x in (a.get("email"), a.get("phone")) if x) or "the contact page of this website"
    items = [
        ("Who runs this website", f"This website is run by {who}. For any question about this page, write to {reach}."),
        ("What information is collected", "Only what you choose to send through the enquiry form or by email, phone or WhatsApp: your name, contact details and your message."),
        ("How it is used", "To reply to your enquiry and, if you become a client, to deliver the work. It is not sold, rented or shared for marketing."),
        ("Who can see it", f"{who} and the service providers that host this website and deliver email. Information is shared further only when the law requires it."),
        ("How long it is kept", "Enquiries are kept for as long as needed to respond and to maintain business records, and are deleted on request."),
        ("Your choices", f"You can ask to see, correct or delete the information held about you by writing to {reach}."),
        ("Use of this website", "The content here is general information, not professional advice for your situation. Advice is given only under a signed engagement."),
        ("Engagement terms", "Scope, fees, confidentiality and timelines for any work are set out in a written proposal or agreement, which takes priority over this page."),
        ("Changes", "This page may be updated from time to time. The current version is always the one shown here."),
    ]
    return [{"type": "faq", "eyebrow": "Privacy & Terms", "headline": "Privacy Policy and Terms of Use",
             "lede": f"How {who} handles the information you share through this website. This is a standard page and is not legal advice; it should be reviewed before you rely on it.",
             "items": [{"q": q, "a": t} for q, t in items]},
            {"type": "cta", "headline": "A question about your information?", "text": f"Write to {reach} and you will get a reply."}]
