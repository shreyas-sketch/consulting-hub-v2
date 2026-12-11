"""The 53 industries a hosted website can belong to: label, hero motif, photo tags and a family of colour sets.
Each industry lists 3 dark base colours and 4 accents chosen to suit it; every pairing is one colour set (12 per
industry), and further sets are derived by shifting the accent hue, so an industry never runs out."""
from __future__ import annotations

import colorsys
import re

FALLBACK = "consulting"

# key: (label, motif, photo tags, 3 base colours, 4 accents)
INDUSTRIES: dict[str, tuple] = {
    "manufacturing": ("Manufacturing", "gears", "factory,industry,workshop", ["#0E1B2E", "#1B1F24", "#0B2F2A"], ["#F2A33A", "#E8542E", "#F6C445", "#3B82F6"]),
    "trading": ("Trading & Distribution", "arrow", "retail,india-city,meeting", ["#14213D", "#2A1A12", "#0F2E2E"], ["#E76F51", "#F4A261", "#2A9D8F", "#E9C46A"]),
    "it_software": ("IT, Software & Networking", "circuit", "tech,data,workspace", ["#0B1020", "#0F172A", "#1A1033"], ["#36D1C4", "#6C63FF", "#B6FF3B", "#38BDF8"]),
    "consulting": ("Consulting", "orbs", "meeting,workspace,conversation", ["#0C1C47", "#1A1A1A", "#132A3A"], ["#2F6BFF", "#FFB21E", "#FF6B4A", "#14B8A6"]),
    "healthcare": ("Healthcare, Pharma & Medical", "pulse", "healthcare,calm,hands", ["#0D3B4F", "#12324A", "#19323C"], ["#2BC4A8", "#FF7E6B", "#4FA3E0", "#7CC576"]),
    "engineering": ("Industrial Equipment & Engineering", "gears", "industry,tools,workshop", ["#111827", "#1F2933", "#0A2540"], ["#F97316", "#FACC15", "#22D3EE", "#EF4444"]),
    "food": ("Food, Spices & Restaurants", "orbs", "food,hands,craft", ["#3A1408", "#2B1D0E", "#4A1D1F"], ["#E2711D", "#D62828", "#F2B705", "#6A994E"]),
    "marketing": ("Marketing & Advertising", "orbs", "workspace,team,city", ["#1A1026", "#0E2433", "#2A1E16"], ["#FF4D6D", "#FFC857", "#7C3AED", "#00C2A8"]),
    "retail": ("Retail / Shops", "bars", "retail,india-city,hands", ["#1D1B38", "#2B1B2E", "#102A43"], ["#FF6B6B", "#FFA62B", "#4ECDC4", "#F72585"]),
    "textiles": ("Textiles, Garments & Apparel", "rings", "texture,craft,hands", ["#2D1B36", "#1B2A41", "#3B1F1A"], ["#E07A5F", "#D4A373", "#C9184A", "#3D9A8B"]),
    "ecommerce": ("E-commerce / Online Business", "arrow", "tech,desk,retail", ["#111133", "#0B132B", "#1F1147"], ["#FF9F1C", "#5BC0EB", "#9B5DE5", "#00F5D4"]),
    "finance": ("Finance, Insurance & Accounting", "bars", "finance,chart,desk", ["#0A2342", "#101828", "#1A1333"], ["#12B76A", "#C9A54B", "#2F6BFF", "#0FA3B1"]),
    "construction": ("Building Materials & Construction", "bars", "architecture,india-architecture,tools", ["#22262A", "#2B2118", "#1C2B36"], ["#F5A623", "#E4572E", "#C2B280", "#6B8F71"]),
    "design_interiors": ("Design, Architecture & Interiors", "rings", "architecture,texture,desk", ["#23211F", "#2E2A3B", "#1F2D2B"], ["#C8A27A", "#D97B66", "#8FA89B", "#B08BBB"]),
    "automobile": ("Automobile & Auto Accessories", "gears", "industry,workshop,journey", ["#101014", "#1A1F2B", "#2A0E12"], ["#E10600", "#FF8C00", "#00B4D8", "#FFD60A"]),
    "import_export": ("Import / Export", "arrow", "journey,india-city,business", ["#0B2545", "#13315C", "#0F3D3E"], ["#EE6C4D", "#F4D35E", "#3DA5D9", "#2EC4B6"]),
    "beauty_fmcg": ("Beauty, Personal Care & FMCG", "orbs", "calm,plants,hands", ["#3A1C32", "#2C1A2E", "#1F2A30"], ["#E5989B", "#F28482", "#84A59D", "#F6BD60"]),
    "metals": ("Metals, Iron & Steel", "gears", "factory,industry,texture", ["#1C1F22", "#2A2E33", "#16212B"], ["#FF6B00", "#FFB703", "#8D99AE", "#D62828"]),
    "electrical": ("Electrical, Electronics & Appliances", "circuit", "tech,energy,tools", ["#0A1128", "#1B1B3A", "#101820"], ["#FFD400", "#00A8E8", "#FF5400", "#2DD4BF"]),
    "agriculture": ("Agriculture & Agri-produce", "pulse", "nature,plants,hands", ["#1B3A1A", "#2C2A12", "#143229"], ["#F2B134", "#8CB369", "#E76F51", "#BC8A5F"]),
    "furniture": ("Furniture & Home Décor", "rings", "craft,texture,workshop", ["#2B1E16", "#33261D", "#1E2A26"], ["#C68B59", "#D9A441", "#7A9E7E", "#B5651D"]),
    "chemicals": ("Chemicals, Plastics & Polymers", "nodes", "industry,factory,data", ["#0B2B40", "#1A1F3D", "#0F2F2A"], ["#00B4D8", "#F15BB5", "#90BE6D", "#F9C74F"]),
    "logistics": ("Logistics, Freight & Transport", "arrow", "journey,industry,india-city", ["#0D1B2A", "#1B263B", "#26190F"], ["#FF7F11", "#FFC300", "#1B98E0", "#06D6A0"]),
    "gifting": ("Gifting & Stationery", "orbs", "notebook-pen,craft,desk", ["#32174D", "#1F2041", "#3D1A24"], ["#FF70A6", "#FFD670", "#70D6FF", "#FF9770"]),
    "education": ("Education, Coaching & Training", "book", "books,notebook-pen,team", ["#23223A", "#153B50", "#1F2A1C"], ["#FF9F1C", "#F25F5C", "#F2C94C", "#4D9DE0"]),
    "hospitality": ("Hospitality, Travel & Hotels", "orbs", "journey,india-architecture,calm", ["#0B3954", "#1D2D44", "#2D1E2F"], ["#FF6663", "#E0A458", "#2EC4B6", "#F4A259"]),
    "real_estate": ("Real Estate", "bars", "architecture,india-architecture,city", ["#14213D", "#1F2A2E", "#2B2D42"], ["#C9A227", "#EF8354", "#4F9D69", "#5C80BC"]),
    "jewellery": ("Jewellery, Gold & Diamonds", "rings", "craft,texture,hands", ["#0B3B2E", "#2A0A3D", "#3B0A1E"], ["#D4AF37", "#E6C76B", "#B76E79", "#CDA434"]),
    "events": ("Events & Weddings", "orbs", "night,team,india-architecture", ["#3C1053", "#4A0E2E", "#1B1B3A"], ["#F72585", "#FFB703", "#FF8FA3", "#4CC9F0"]),
    "solar": ("Solar & Energy", "circuit", "energy,nature,industry", ["#0B2A4A", "#12372A", "#1A1A2E"], ["#FFB400", "#FF7A00", "#7BD389", "#4EA8DE"]),
    "printing": ("Paper, Printing & Packaging", "rings", "craft,texture,workshop", ["#1A1A1A", "#0F2C3F", "#2B1B3D"], ["#00AEEF", "#EC008C", "#FFD100", "#FF6B35"]),
    "recruitment": ("Recruitment, Staffing & HR", "nodes", "team,conversation,meeting", ["#2B1E3A", "#163832", "#1B2A41"], ["#F28B6B", "#F2C14E", "#5BC0EB", "#9D8DF1"]),
    "legal": ("Legal Services", "rings", "books,notebook-pen,architecture", ["#14213D", "#1C1C1C", "#1F3A2E"], ["#C9A54B", "#A63D40", "#E0B15C", "#6E8898"]),
    "media": ("Photography, Film & Media", "orbs", "night,city,craft", ["#0F0F12", "#1C1326", "#10222B"], ["#FF3D3D", "#F5C518", "#00D1B2", "#B388FF"]),
    "publishing": ("Publishing & Books", "book", "books,notebook-pen,desk", ["#2A1F1A", "#1B2B34", "#2F1B25"], ["#C8553D", "#E3B23C", "#588B8B", "#A26769"]),
    "telecom": ("Telecom", "circuit", "tech,night,city", ["#0A0F3C", "#12122B", "#06283D"], ["#00C2FF", "#FF3366", "#7B61FF", "#47E5BC"]),
    "security_facility": ("Security & Facility Management", "nodes", "architecture,team,night", ["#0F1B2D", "#1A1D21", "#13293D"], ["#F9A620", "#3E92CC", "#D8315B", "#4CAF7A"]),
    "home_services": ("Cleaning & Home Services", "pulse", "hands,calm,tools", ["#0E3B43", "#1D3557", "#22333B"], ["#48CAE4", "#FFB703", "#80ED99", "#FB8500"]),
    "fitness": ("Fitness, Wellness & Yoga", "pulse", "calm,nature,plants", ["#14281D", "#1B1B1E", "#2D1E3E"], ["#C5F82A", "#FF5E5B", "#00CECB", "#FFAA33"]),
    "sports": ("Sports & Sports Academies", "arrow", "team,journey,energy", ["#0A1F44", "#111111", "#0B3D2E"], ["#FF4500", "#FFD23F", "#00E676", "#1E90FF"]),
    "astrology": ("Astrology & Spiritual Services", "orbs", "night,calm,nature", ["#1B103A", "#0D1B3E", "#2E0F38"], ["#E0B64A", "#B983FF", "#FF9E6D", "#6FD6E8"]),
    "pet_care": ("Pet Care", "pulse", "nature,hands,calm", ["#2B2140", "#173F3A", "#3A2618"], ["#FF8C42", "#FFD166", "#4ECDC4", "#F78FB3"]),
    "ngo": ("NGO / Non-profit", "nodes", "hands,team,conversation", ["#1F3B4D", "#2C2A4A", "#3A2A1E"], ["#F4A259", "#5B8E7D", "#BC4B51", "#F4E285"]),
    "waste_environment": ("Waste Management & Environmental", "pulse", "nature,plants,industry", ["#12372A", "#1B3022", "#0F2B3A"], ["#A7C957", "#52B788", "#F4A261", "#48BFE3"]),
    "aerospace": ("Aerospace, Aviation & Defence", "circuit", "journey,tech,industry", ["#0B132B", "#1C2541", "#14181F"], ["#5BC0BE", "#FCA311", "#E63946", "#A8DADC"]),
    "oil_gas": ("Oil & Gas / Petrochemicals", "gears", "energy,industry,factory", ["#101418", "#1E1B18", "#0C2233"], ["#F77F00", "#FCBF49", "#D62828", "#2A9D8F"]),
    "hvac_mep": ("HVAC & MEP Services", "gears", "tools,architecture,industry", ["#0B2D48", "#17252A", "#1B1F3B"], ["#00B4D8", "#FF6B35", "#90E0EF", "#F7B801"]),
    "art_crafts": ("Art, Dance & Handicrafts", "rings", "craft,hands,texture", ["#3D1A2B", "#1F2F3A", "#3B2412"], ["#D1495B", "#EDAE49", "#00798C", "#9B5094"]),
    "bpo": ("BPO & Outsourcing", "nodes", "team,workspace,tech", ["#101935", "#1A1A2E", "#0F2A2E"], ["#5E60CE", "#48BFE3", "#FF9F1C", "#64DFDF"]),
    "alcohol": ("Alcohol & Liquor", "rings", "night,craft,texture", ["#2A0C14", "#1C1408", "#10221B"], ["#C1121F", "#D4A24C", "#E09F3E", "#A3B18A"]),
    "immigration": ("Immigration & Visa Services", "arrow", "journey,city,conversation", ["#0A2463", "#1B2845", "#1E3D36"], ["#FB3640", "#F6AE2D", "#3E92CC", "#57CC99"]),
    "translation": ("Translation & Language Services", "book", "books,conversation,notebook-pen", ["#22223B", "#153243", "#3A1F33"], ["#F2A65A", "#7FB7BE", "#E56B6F", "#B5E48C"]),
    "funeral": ("Funeral Services", "rings", "calm,nature,plants", ["#2B2D33", "#2E2A32", "#26302C"], ["#8E9AAF", "#B8A99A", "#A3B5A6", "#A79AB2"]),
}

BASE_SETS = 12


def label(key: str) -> str:
    return INDUSTRIES.get(key, INDUSTRIES[FALLBACK])[0]


def prompt_list() -> str:
    return "\n".join(f"- {k} = {v[0]}" for k, v in INDUSTRIES.items())


def normalise(raw: str) -> str:
    """The model's answer as one of the 53 keys; Consulting when nothing fits."""
    s = re.sub(r"[^a-z0-9]+", "_", str(raw or "").lower()).strip("_")
    if s in INDUSTRIES:
        return s
    for k, v in INDUSTRIES.items():
        if s and (s == re.sub(r"[^a-z0-9]+", "_", v[0].lower()).strip("_") or s.startswith(k + "_") or k.startswith(s + "_")):
            return k
    return FALLBACK


def _hsl(hexc: str) -> tuple:
    r, g, b = (int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return h, s, l


def _hex(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h % 1, max(0, min(1, l)), max(0, min(1, s)))
    return "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(b * 255))


def palette(key: str, k: int) -> dict:
    """Colour set k of an industry. 0-11 are the designed pairings; later ones shift the accent hue a little each round."""
    _, _, _, inks, accents = INDUSTRIES.get(key, INDUSTRIES[FALLBACK])
    ink, accent, glow = inks[k % 3], accents[k % 4], accents[(k + 1) % 4]
    rnd = k // BASE_SETS
    if rnd:
        ah, as_, al = _hsl(accent)
        accent = _hex(ah + (0.045 * ((rnd + 1) // 2)) * (1 if rnd % 2 else -1), as_, al)
    ih, is_, il = _hsl(ink)
    ah, as_, al = _hsl(accent)
    return {"ink": ink, "ink2": _hex(ih, is_, il + 0.07), "accent": accent, "accent2": _hex(ah, as_, al - 0.09), "glow": glow,
            "mist": _hex(ih, min(is_, 0.28), 0.965), "text": _hex(ih, min(is_, 0.4), min(il, 0.15)), "muted": _hex(ih, min(is_, 0.14), 0.42)}


def pal_key(p: dict) -> str:
    return f"{p['ink']}{p['accent']}".upper()


def _lum(hexc: str) -> float:
    ch = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def legible(pal: dict) -> dict:
    """Accent lifted just enough to read on the dark base colour (the stored colour set is unchanged)."""
    accent = pal["accent"]
    h, s, l = _hsl(accent)
    while contrast(accent, pal["ink"]) < 4 and l < 0.9:
        l += 0.03
        accent = _hex(h, s, l)
    if accent == pal["accent"]:
        return pal
    return {**pal, "accent": accent, "accent2": _hex(h, s, l - 0.09)}


def design(key: str, pal: dict) -> dict:
    _, motif, tags, _, _ = INDUSTRIES.get(key, INDUSTRIES[FALLBACK])
    return {"palette": legible(pal), "motif": motif, "tags": tags}


def allocate(industry: str, existing: list, pool: list, seed: int) -> tuple:
    """(template, colour set) for a new site. `existing` = [{"industry", "template", "pal"}] of every site that has a design.
    Least-used template first (so templates go out in turn), never one already used in this industry while another is free;
    colours never repeat within the industry or on the chosen template."""
    usage = {n: 0 for n in pool}
    for e in existing:
        if e["template"] in usage:
            usage[e["template"]] += 1
    mine = [e for e in existing if e["industry"] == industry]
    taken = {e["template"] for e in mine}
    free = [n for n in pool if n not in taken] or list(pool)
    n = min(free, key=lambda x: (usage[x], x))
    blocked = {e["pal"] for e in mine} | {e["pal"] for e in existing if e["template"] == n}
    start = seed % BASE_SETS
    for i in range(100000):
        k = (start + i) % BASE_SETS if i < BASE_SETS else i
        p = palette(industry, k)
        if pal_key(p) not in blocked:
            return n, p
    raise RuntimeError("no colour set left")
