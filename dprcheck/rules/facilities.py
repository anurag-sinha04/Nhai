"""Project facilities (Schedule C): signage, bus shelters, toll plaza, markers."""
from ..models import Observation, CheckLog
from ..chainage import fmt
from .registry import rule

NAMES = {"I": "Mandatory/Regulatory", "II": "Cautionary/Warning", "III": "Chevron", "IV": "Object hazard marker",
         "V-I": "Informatory (<=0.9 sqm)", "V-II": "Informatory (>0.9 sqm) / gantry", "VI": "Facility information", "VII": "Other useful information", "VIII": "Route marker"}


@rule("SIGN-01", "Sign-category totals equal the sum of their rows (Schedule C para 3.2)", needs=["Schedule C"])
def sign_totals(c, log, out):
    for cat in c.C["sign_cats"]:
        if cat["total"] is None:
            continue
        s = sum(r[2] for r in cat["rows"])
        log.append(CheckLog("SIGN-01", f"Schedule C signs, category {cat['cat']} ({NAMES.get(cat['cat'], cat['name'])}): total = sum of rows", 1, int(s == cat["total"])))
        if s != cat["total"]:
            out.append(Observation("SIGN-01", f"Schedule C signs, category {cat['cat']}: stated total differs from sum of rows", "Minor", "Arithmetic",
                f"Stated total {cat['total']}; rows add up to {s}.", [c.ev("Schedule C", cat["page"], f"Para 3.2 category {cat['cat']}", f"{cat['total']} stated / {s} computed")],
                "Internal arithmetic.", "Correct the total or the rows."))


@rule("SIGN-02", "Km / hectometre marker quantities vs project length", needs=["Schedule C"])
def markers(c, log, out):
    km = c.C["km"]
    length_km = (172900 - 116670) / 1000.0
    if "km_markers" in km:
        exp = 2 * int(length_km)
        log.append(CheckLog("SIGN-02", "Kilometre markers = 2 x whole kilometres of project length", 1, int(km["km_markers"][0] == exp)))
    if "hm_markers" in km:
        exp = 2 * 9 * int(length_km)
        have = km["hm_markers"][0]
        log.append(CheckLog("SIGN-02", "Hectometre markers consistent with 100 m spacing on both sides", 1, int(have >= 0.9 * exp)))
        if have < 0.9 * exp:
            out.append(Observation("SIGN-02", "Hectometre marker quantity looks low for the project length", "Advisory", "Quantity sanity check",
                f"Schedule C para 3.1 provides {have} hectometre markers; with {int(length_km)} km of project length and markers at every 100 m on both sides (9 per km per side) about {exp} would be expected ({have/exp:.0%}). "
                f"The kilometre-marker count ({km['km_markers'][0]}) is consistent with two sides, so the hectometre spacing assumed should be confirmed.",
                [c.ev("Schedule C", km["hm_markers"][1], "Para 3.1 item 2", str(have)), c.ev("Schedule C", km["km_markers"][1], "Para 3.1 item 1", str(km["km_markers"][0]))],
                "Schedule C para 3.1 / IRC:SP:84 (marker provision for the entire project highway).",
                "Confirm the intended hectometre spacing and quantity.", "Medium"))


@rule("SIGN-03", "Curve warning signs vs curves with radius < 300 m in the alignment report", needs=["Schedule C", "Curve Report"])
def curve_signs(c, log, out):
    cv = [h for h in c.hcr if h["radius"] and h["radius"] < 300]
    cats = {x["cat"]: x for x in c.C["sign_cats"]}
    rows = {r[1]: r[2] for r in cats["II"]["rows"]} if "II" in cats else {}
    given = rows.get("Left/Right Curve", 0) + rows.get("Left / Right Curve with side road", 0)
    need = 2 * len(cv)  # at least one warning sign per direction of travel per curve
    log.append(CheckLog("SIGN-03", f"Curve warning signs ({given}) >= 2 x curves with R < 300 m ({len(cv)} curves)", 1, int(given >= need)))
    if given < need:
        out.append(Observation("SIGN-03", "Fewer curve warning signs than curves with R < 300 m", "Minor", "Quantity sanity check",
            f"The alignment report has {len(cv)} curves with radius below 300 m (needing at least {need} approach signs, one per direction); Schedule C provides {given}.",
            [c.ev("Schedule C", cats["II"]["page"], "Para 3.2 category II", str(given)),
             c.ev("Curve Report", None, "Sheet 'HCR' (radius < 300 m)", f"{len(cv)} curves")], "Schedule C: curve signs 'on curves where radius < 300'.", "Increase the quantity."))


@rule("FAC-01", "Toll-plaza service road (Schedule C) vs TCS schedule", needs=["Schedule C", "TCS Schedule"])
def toll_service_road(c, log, out):
    t = c.C["misc"].get("toll_service_road")
    if not t:
        return
    ov = [r for r in c.tcs_sched if r["frm"] < t["to"] and r["to"] > t["frm"]]
    has_sr = [r for r in ov if "ervice Road" in r["desc"] or "Slip Road" in r["desc"]]
    log.append(CheckLog("FAC-01", "Toll-plaza service-road stretch is covered by a TCS with a service road", 1, int(bool(has_sr))))
    if not has_sr:
        out.append(Observation("FAC-01", "Toll-plaza service road has no matching typical cross section", "Major", "Cross-document",
            f"Schedule C requires a {t['width']:.1f} m service road on both sides of the toll lanes between Ch {fmt(t['frm'])} and {fmt(t['to'])} ({t['km']:.2f} km). "
            f"The TCS schedule applies only {', '.join(sorted({r['tcs'] for r in ov}))} over this stretch - none has a service road, and the service-road widths used elsewhere are 5.5 m and 7.5 m (Schedule B para 2.8.2 does not list this stretch).",
            [c.ev("Schedule C", t["page"], "Para 2 toll plaza sub-items, item 2 'Service Road'", f"{t['width']:.1f} m, {fmt(t['frm'])}-{fmt(t['to'])}")] +
            [c.ev("TCS Schedule", r["page"], f"Sr. {r['sr']}", f"{fmt(r['frm'])}-{fmt(r['to'])} {r['tcs']}") for r in ov[:4]] +
            [c.ev("Schedule B", c.B["service_roads"][0]["page"], "Para 2.8.2 service-road table", "stretch not listed")],
            "Schedule C para 2.1 (toll plaza sub-items); Schedule B para 2.8 (service roads by TCS).",
            "Add a TCS and a service-road entry (Schedule B 2.8.2) for 140+840-141+840, or correct Schedule C; check land (PROW) and the estimate for this length."))


@rule("FAC-02", "Bus shelter / bay quantities: Schedule C vs estimate", needs=["Schedule C", "Cost Estimate"])
def bus(c, log, out):
    sh = len(c.C["bus_shelters"]); bays = c.C["misc"].get("bus_bays")
    bus = c.cost["bus"]
    q_sh = next((v["qty"] for k, v in bus.items() if "Shelter with Marking" in k), None)
    q_bay = next((v["qty"] for k, v in bus.items() if "Lay Bay with Bus Shelter" in k), None)
    if q_sh is None or q_bay is None or not bays:
        return
    ok = (int(q_sh) == sh) and int(q_bay) == bays
    log.append(CheckLog("FAC-02", "Bus shelters and bays: Schedule C = estimate", 2, int(int(q_sh) == sh) + int(int(q_bay) == bays)))
    if not ok:
        out.append(Observation("FAC-02", "Bus shelter quantity in the estimate differs from Schedule C", "Minor", "Cross-document",
            f"Schedule C para 6 lists {sh} bus-shelter locations and {bays} bus bays; the estimate has {int(q_sh)} stand-alone shelters and {int(q_bay)} lay-bys 'with bus shelter' (i.e. {int(q_sh+q_bay)} shelters if bays carry shelters).",
            [c.ev("Schedule C", c.C["bus_shelters"][0]["page"], "Para 6.1 table", f"{sh} shelters"), c.ev("Schedule C", c.C["bus_shelters"][-1]["page"], "Para 6.1 note", f"{bays} bus bays"),
             c.ev("Cost Estimate", None, "Sheet 'Abs-Bus Bay'", f"{int(q_sh)} shelters + {int(q_bay)} bays with shelter")],
            "Schedule C para 6 (bus shelters / bays) is the scope; estimate must match.", "Clarify whether bus bays include shelters and align the quantities."))
