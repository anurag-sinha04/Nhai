"""Cross-references to circulars, manuals and statutory clearances."""
import re
from ..models import Observation, CheckLog
from ..chainage import fmt
from .registry import rule

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DATE = r"(\d{1,2})(?:st|nd|rd|th)?[\s./-]+([A-Za-z]{3,9}|\d{1,2})[\s,./-]+(\d{4})"


def _norm(d, m, y):
    mm = MONTHS.get(m[:3].lower()) if not m.isdigit() else int(m)
    return (int(y), mm, int(d))


@rule("REF-01", "Same circular cited with different dates", needs=["Schedule C", "Schedule D", "Schedule B"])
def circular_dates(c, log, out):
    pat = r"RT-?\s?25035/07/2023.{0,200}?" + DATE
    found = []
    for doc in ("Schedule B", "Schedule C", "Schedule D"):
        for pg, snip, m in c.text_search(doc, pat):
            found.append((doc, pg, _norm(m.group(1), m.group(2), m.group(3)), re.sub(r"\s+", " ", m.group(0))[:150]))
    dates = {f[2] for f in found}
    log.append(CheckLog("REF-01", "MoRTH circular RT-25035/07/2023 cited with one consistent date across Schedules B, C, D", 1, int(len(dates) <= 1)))
    if len(dates) > 1:
        from collections import Counter
        cnt = Counter(f[2] for f in found)
        odd = [f for f in found if cnt[f[2]] == min(cnt.values())]
        fmt_d = lambda d: f"{d[2]:02d}-{d[1]:02d}-{d[0]}"
        out.append(Observation("REF-01", "MoRTH signage circular is cited with two different dates", "Minor", "Reference consistency",
            "MoRTH circular no. RT-25035/07/2023-RS(Part) (Computer No. 221534) on signage is dated " + " and ".join(sorted(fmt_d(d) for d in dates)) +
            ": " + "; ".join(f"{f[0]} p.{f[1]} says {fmt_d(f[2])}" for f in found) + ". Schedule C (the odd one out) cites the 2023 date.",
            [c.ev(f[0], f[1], "Circular citation", fmt_d(f[2])) for f in found],
            "Schedule D clause 2(c): circulars issued before six months of the bid due date apply - the date decides applicability.",
            "Correct the date in the Schedule that is wrong (check the Ministry's e-file record)."))


@rule("REF-02", "Applicable Manual cited inconsistently within Schedule D", needs=["Schedule D"])
def manuals(c, log, out):
    a = c.text_search("Schedule D", r"Two Laning with Paved Shoulder.{0,80}?IRC:\s*SP:\s*(\d+)")
    b = c.text_search("Schedule D", r"Four Laning of (?:the )?Highway.{0,60}?IRC:\s*SP:\s*(\d+)")
    log.append(CheckLog("REF-02", "Schedule D names a single governing Manual", 1, int(not (a and b))))
    if a and b:
        out.append(Observation("REF-02", "Schedule D names two different Manuals as the governing design Manual", "Major", "Reference consistency",
            f"Schedule D para 2(a) says the project shall conform to the two-laning Manual IRC:SP:{a[0][2].group(1)}-2018 'referred to herein as the manual', whereas Annexure-I para 1 applies the four-laning Manual IRC:SP:{b[0][2].group(1)}-2019 as the 'Manual'. The project is a four-laning upgrade.",
            [c.ev("Schedule D", a[0][0], "Para 2(a)", "IRC:SP:73-2018 (two laning)"), c.ev("Schedule D", b[0][0], "Annexure-I para 1", "IRC:SP:84-2019 (four laning)")],
            "The Manual defines the minimum specifications and standards; every 'Manual' reference in the Schedules must point to one document.",
            "Delete or correct para 2(a) so that the four-laning Manual IRC:SP:84-2019 is the only 'Manual'."))


@rule("REF-03", "Environmental / forest / eco-sensitive-zone clearance statements", needs=["Schedule A", "Schedule C"])
def clearances(c, log, out):
    ec_no = c.text_search("Schedule A", r"Environmental clearance will not be required")
    ec_yes = c.text_search("Schedule C", r"in accordance with environmental clearance accorded by Ministry")
    log.append(CheckLog("REF-03", "Environmental-clearance statements consistent between Schedule A and Schedule C", 1, int(not (ec_no and ec_yes))))
    if ec_no and ec_yes:
        out.append(Observation("REF-03", "Schedules disagree on whether an environmental clearance exists", "Minor", "Reference consistency",
            "Schedule A Annex-IV states that environmental clearance from MoEF&CC is not required (project length below 100 km), but Schedule C para 10 obliges the Concessionaire to follow the Environmental Management Plan 'in accordance with environmental clearance accorded by' MoEF&CC. No such clearance is mentioned elsewhere.",
            [c.ev("Schedule A", ec_no[0][0], "Annex-IV", "EC not required"), c.ev("Schedule C", ec_yes[0][0], "Para 10", "EMP per EC accorded by MoEF&CC")],
            "Schedule A para 1.6 and Annex-IV (statutory clearances).", "Re-word Schedule C para 10 so that it refers to the clearances that actually apply (forest / ESZ / EMP commitments)."))
    # wildlife-sanctuary land use must lie inside the realigned stretch (DPR: wildlife clearance not needed because of realignment)
    ws = [r for r in c.A["landuse"] if r["use"].lower().startswith("wildlife")]
    ra = c.text_search("Schedule B", r"\b01 (\d{3}\+\d{3}) (\d{3}\+\d{3}) (\d{3}\+\d{3}) (\d{3}\+\d{3}) ([\d.]+)") if c.has("Schedule B") else []
    if ws and ra:
        from ..chainage import parse
        lo, hi = parse(ra[0][2].group(1)), parse(ra[0][2].group(2))
        inside = [r for r in ws if r["frm"] >= lo and r["to"] <= hi]
        log.append(CheckLog("REF-03", f"Wildlife-sanctuary stretches in Schedule A lie inside the realigned length {fmt(lo)}-{fmt(hi)} (DPR: no wildlife clearance needed)", len(ws), len(inside)))
        for r in ws:
            if r not in inside:
                out.append(Observation("REF-03", f"Wildlife-sanctuary stretch {fmt(r['frm'])}-{fmt(r['to'])} is outside the realigned length", "Major", "Compliance",
                    f"Schedule A lists {r['length']:.0f} m of Wildlife Sanctuary at existing Ch {fmt(r['frm'])}-{fmt(r['to'])}, which is not within the realignment (existing {fmt(lo)}-{fmt(hi)}, Schedule B para 2.3.3) that the DPR relies on to state that wildlife clearance is not needed.",
                    [c.ev("Schedule A", r["page"], "Annex-I para 2 land use", f"{fmt(r['frm'])}-{fmt(r['to'])} Wildlife Sanctuary"), c.ev("Schedule B", ra[0][0], "Para 2.3.3 Realignments", f"{fmt(lo)}-{fmt(hi)}")],
                    "Wildlife (Protection) Act clearance requirement for works inside a sanctuary - to be confirmed by the reviewing officer.", "Confirm the wildlife-clearance position for this stretch."))
    # ESZ clearance in DPR but not in Schedule A Annex-IV
    if c.has("DPR Main Report"):
        esz = c.text_search("DPR Main Report", r"Eco-Sensitive Zone.{0,60}Proposal under approval")
        km = c.text_search("DPR Main Report", r"20\.54 km")
        an4 = c.text_search("Schedule A", r"forest clearance is required")
        mentions = c.text_search("Schedule A", r"eco[- ]sensitive") if an4 else []
        log.append(CheckLog("REF-03", "Eco-Sensitive-Zone clearance listed in the DPR is also stated in Schedule A Annex-IV", 1, int(bool(mentions) or not esz)))
        if esz and an4 and not mentions:
            out.append(Observation("REF-03", "Eco-Sensitive-Zone clearance is not mentioned in Schedule A Annex-IV", "Major", "Compliance",
                "The DPR records that about 20.54 km of the existing highway passes through the Eco-Sensitive Zone of the Shoolpaneshwar Wildlife Sanctuary and lists an Eco-Sensitive Zone clearance as 'proposal under approval' (and forest diversion 'under process'). Schedule A Annex-IV, which lists the statutory clearances to be obtained before the Appointed Date, mentions only forest clearance.",
                [c.ev("DPR Main Report", esz[0][0], "Para 7.8.15 Forest & Wildlife Clearances, item 4", "ESZ clearance: proposal under approval")] +
                ([c.ev("DPR Main Report", km[0][0], "Project summary / para 7.8.4", "20.54 km through Eco-Sensitive Zone")] if km else []) +
                [c.ev("Schedule A", an4[0][0], "Annex-IV", "only forest clearance is mentioned")],
                "Schedule A para 1.6: statutory clearances required for the project shall be obtained before declaration of the Appointed Date.",
                "State all applicable clearances (forest, ESZ) in Schedule A Annex-IV with their status.", "Medium"))


@rule("REF-04", "Chainage order and length quoted for the project (Schedule A)", needs=["Schedule A"])
def sched_a_misc(c, log, out):
    js = c.A["junctions"]
    bad = [(a, b) for a, b in zip(js, js[1:]) if b["ch"] < a["ch"]]
    log.append(CheckLog("REF-04", "Schedule A junction list is in increasing chainage order", len(js) - 1, len(js) - 1 - len(bad)))
    for a, b in bad:
        out.append(Observation("REF-04", f"Junction list out of order at {fmt(b['ch'])}", "Minor", "Consistency",
            f"Junction no. {b['sr']} is at existing Ch {fmt(b['ch'])} but follows no. {a['sr']} at {fmt(a['ch'])}; the project ends at 175+100, so the entry may be a typing error.",
            [c.ev("Schedule A", b["page"], f"Annex-I para C, Sr. {b['sr']}", fmt(b["ch"])), c.ev("Schedule A", a["page"], f"Sr. {a['sr']}", fmt(a["ch"]))],
            "Schedule A Annex-I list of connecting roads.", "Correct the chainage."))
    hits = c.text_search("Schedule A", r"expansion of 56\.23 km existing National Highway")
    if hits:
        log.append(CheckLog("REF-04", "Length of existing highway quoted consistently (56.355 km)", 1, 0))
        out.append(Observation("REF-04", "Project length quoted inconsistently in Schedule A", "Advisory", "Consistency",
            "Annex-I describes the project as 56.355 km (existing chainage 118+745 to 175+100) whereas Annex-IV refers to the expansion of '56.23 km existing National Highway' (the design length, Ch 116+670-172+900). Using one figure with its chainage basis avoids ambiguity in the environmental threshold argument (less than 100 km).",
            [c.ev("Schedule A", 2, "Annex-I para A", "56.355 km"), c.ev("Schedule A", hits[0][0], "Annex-IV", "56.23 km")],
            "Schedule A Annex-I / Annex-IV.", "State the existing-chainage and design-chainage lengths separately.", "Medium"))


@rule("REF-05", "Tolling concept (MLFF) vs conventional toll-plaza provisions in Schedule C", needs=["Schedule C"])
def mlff(c, log, out):
    ml = c.text_search("Schedule C", r"MLFF toll system shall be implemented")
    lanes = c.text_search("Schedule C", r"No\. of Toll Lanes 4")
    booth = c.text_search("Schedule C", r"Admin Building and Toll Booth Complex")
    log.append(CheckLog("REF-05", "Schedule C tolling provisions consistent with a Multi-Lane Free Flow (MLFF) system", 1, int(not (ml and (lanes or booth)))))
    if ml and (lanes or booth):
        ev = [c.ev("Schedule C", ml[0][0], "Para 2.1 toll plaza table", "MLFF toll system shall be implemented")]
        if lanes: ev.append(c.ev("Schedule C", lanes[0][0], "Para 2.1 sub-items, item 1", "No. of toll lanes = 4"))
        if booth: ev.append(c.ev("Schedule C", booth[0][0], "Para 2.1 sub-items, item 2", "Admin building and toll booth complex"))
        out.append(Observation("REF-05", "Schedule C combines an MLFF tolling concept with conventional toll-lane provisions", "Advisory", "Consistency",
            "Schedule C para 2.1 says an MLFF (barrier-free) toll system shall be implemented and leaves the lane-configuration table blank, but the sub-item table still provides 4 toll lanes, a toll-booth complex, point-of-sale machines and weigh bridges, and Schedule D Annex-III describes MLFF only generically.",
            ev, "Schedule C para 2.1 and Schedule D Annex-III (toll collection system).",
            "Clarify whether physical toll lanes and booths are required in addition to MLFF gantries, and fill in the lane table accordingly.", "Medium"))
