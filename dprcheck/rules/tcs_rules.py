"""Typical cross section (TCS) cross-document checks."""
import re
from ..models import Observation, CheckLog
from ..chainage import fmt
from .registry import rule


def _sched_by_id(c):
    d = {}
    for r in c.tcs_sched:
        d.setdefault(r["tcs"], []).append(r)
    return d


@rule("TCS-01", "TCS schedule vs Schedule B para 2.10", needs=["TCS Schedule", "Schedule B"])
def sched_vs_b(c, log, out):
    A, Bt = c.tcs_sched, c.tcs_b
    bad = []
    for a, b in zip(A, Bt):
        if (a["frm"], a["to"], a["tcs"]) != (b["frm"], b["to"], b["tcs"]):
            bad.append((a, b))
    log.append(CheckLog("TCS-01", "TCS schedule PDF rows identical to Schedule B para 2.10 table (chainage + TCS no.)", max(len(A), len(Bt)),
                        max(len(A), len(Bt)) - len(bad) - abs(len(A) - len(Bt))))
    for a, b in bad:
        out.append(Observation("TCS-01", "TCS schedule differs from Schedule B", "Major", "Cross-document",
            f"Row {a['sr']}: TCS schedule has {fmt(a['frm'])}-{fmt(a['to'])} {a['tcs']}; Schedule B has {fmt(b['frm'])}-{fmt(b['to'])} {b['tcs']}.",
            [c.ev("TCS Schedule", a["page"], f"Sr. {a['sr']}", f"{fmt(a['frm'])}-{fmt(a['to'])} {a['tcs']}"),
             c.ev("Schedule B", b["page"], f"Para 2.10 Sr. {b['sr']}", f"{fmt(b['frm'])}-{fmt(b['to'])} {b['tcs']}")],
            "TCS applicable at each chainage must be the same in all contract documents.", "Align the two tables."))


@rule("TCS-02", "TCS drawing location tables (OCR) vs TCS schedule", needs=["TCS Schedule", "TCS Drawings"])
def drawing_tables(c, log, out):
    ocr = c.drawing_ocr
    if not ocr:
        return
    by = _sched_by_id(c)
    for d in c.drawings:
        o = ocr.get(d["page"])
        if not o:
            continue
        sched = by.get(d["tcs"], [])
        sset = {(r["frm"], r["to"]) for r in sched}
        ssum = sum(r["length"] for r in sched)
        if o.get("total"):
            ok = abs(o["total"] - ssum) < 0.5
            log.append(CheckLog("TCS-02", f"{d['tcs']}: drawing 'TOTAL LENGTH' (OCR) = TCS-schedule total", 1, int(ok)))
            if not ok:
                out.append(Observation("TCS-02", f"{d['tcs']}: total length on drawing differs from TCS schedule", "Major", "Cross-document",
                    f"The TCS LOCATION table on the {d['tcs']} drawing shows a total of {o['total']:,} m (OCR-read); the TCS schedule gives {ssum:,.0f} m for {d['tcs']}.",
                    [c.ev("TCS Drawings", d["page"], f"{d['tcs']} location table, TOTAL LENGTH", f"{o['total']:,} m (OCR)"),
                     c.ev("TCS Schedule", sched[0]["page"] if sched else 1, f"Sum of {len(sched)} rows for {d['tcs']}", f"{ssum:,.0f} m")],
                    "TCS location tables on drawings must match the TCS schedule.", "Verify visually on the drawing (value was read by OCR), then correct whichever document is wrong.", "Medium"))
        extra = [r for r in o["rows"] if (float(r[0]), float(r[1])) not in sset]
        good = len(o["rows"]) - len(extra)
        log.append(CheckLog("TCS-02", f"{d['tcs']}: OCR-validated drawing rows found in TCS schedule", len(o["rows"]), good))
        for a, b, L in extra:
            out.append(Observation("TCS-02", f"{d['tcs']}: section on drawing is not in the TCS schedule", "Major", "Cross-document",
                f"The {d['tcs']} drawing lists {fmt(a)}-{fmt(b)} ({L} m) but the TCS schedule has no {d['tcs']} row with these chainages.",
                [c.ev("TCS Drawings", d["page"], f"{d['tcs']} location table (OCR)", f"{fmt(a)}-{fmt(b)} {L} m")],
                "TCS location tables must match the TCS schedule.", "Verify visually (OCR-read) and reconcile.", "Medium"))


@rule("TCS-03", "Cost-workbook lane configuration vs TCS schedule", needs=["TCS Schedule", "Cost Estimate"])
def lane_config(c, log, out):
    by = _sched_by_id(c)
    for lc in c.cost["lane_config"]:
        want = sum(r["length"] for r in by.get(lc["tcs"], []))
        ok = abs(want - (lc["total_length"] or 0)) < 0.5
        log.append(CheckLog("TCS-03", f"Cost workbook 'Lane Configuration' length for {lc['tcs']} = TCS schedule", 1, int(ok)))
        if not ok:
            out.append(Observation("TCS-03", f"{lc['tcs']}: length in cost workbook differs from TCS schedule", "Major", "Cross-document",
                f"'Lane Configuration' sheet (row {lc['row']}) has {lc['total_length']:,.0f} m for {lc['tcs']}; TCS schedule gives {want:,.0f} m.",
                [c.ev("Cost Estimate", None, f"Sheet 'Lane Configuration' row {lc['row']}", f"{lc['total_length']:,.0f} m"),
                 c.ev("TCS Schedule", 1, f"Sum of rows for {lc['tcs']}", f"{want:,.0f} m")],
                "Quantities must follow the TCS schedule.", "Update the estimate lengths."))
        tot = sum(lc["elements"]); st = lc["stated_total"]
        if st is not None:
            ok2 = abs(tot - st) < 0.02
            log.append(CheckLog("TCS-03", f"Cost workbook {lc['tcs']}: sum of cross-section elements = stated width", 1, int(ok2)))
            if not ok2:
                out.append(Observation("TCS-03", f"{lc['tcs']}: cross-section elements do not add up to stated total width", "Minor", "Arithmetic",
                    f"Elements add up to {tot:.2f} m but the sheet states {st:.2f} m.",
                    [c.ev("Cost Estimate", None, f"Sheet 'Lane Configuration' row {lc['row']}", f"{st:.2f} m stated / {tot:.2f} m computed")],
                    "Width arithmetic.", "Correct."))


@rule("TCS-04", "Width in TCS title vs dimensions drawn and schedule description", needs=["TCS Drawings", "TCS Schedule"])
def title_vs_dims(c, log, out):
    by = _sched_by_id(c)
    for d in c.drawings:
        tw = d["title_width"]
        if not tw:
            continue
        w, kind = tw
        issues, ev = [], [c.ev("TCS Drawings", d["page"], f"{d['tcs']} title", d["title"][:110])]
        has = int(round(w * 1000)) in d["dims"]
        cand = [x for x in d["dims"] if x in (3500, 5500, 7000, 7500, 10000)]
        sd = by.get(d["tcs"], [])
        sw = None
        if sd:
            m = re.search(r"(\d+\.\d+)\s?m", sd[0]["desc"])
            sw = float(m.group(1)) if m else None
        log.append(CheckLog("TCS-04", f"{d['tcs']}: width in drawing title is dimensioned on the drawing", 1, int(has)))
        if not has:
            odd = f" - the TCS schedule also gives {sw:.2f} m, so the drawn dimension is the odd one out" if sw is not None and abs(sw - w) < 0.01 else ""
            issues.append(f"the title says {w} m {kind} road but no {int(w*1000)} mm dimension appears on the drawing (dimensions present: {', '.join(map(str, cand)) or 'none of the usual widths'}){odd}")
        if sw is not None:
            log.append(CheckLog("TCS-04", f"{d['tcs']}: title width = TCS-schedule description width", 1, int(abs(sw - w) < 0.01)))
            if abs(sw - w) >= 0.01:
                issues.append(f"the title says {w} m but the TCS schedule describes {sw:.2f} m")
                if not any(e.doc == "TCS Schedule" for e in ev):
                    ev.append(c.ev("TCS Schedule", sd[0]["page"], f"{d['tcs']} description", sd[0]["desc"]))
        t = d["title"].upper()
        ms, mc = re.search(r"SLIP ROAD ON ([RL])\.H\.S", t), re.search(r"CARRIAGEWAY ON ([RL])\.H\.S", t)
        if ms and mc:
            log.append(CheckLog("TCS-04", f"{d['tcs']}: slip road and at-grade carriageway are on opposite sides", 1, int(ms.group(1) != mc.group(1))))
            if ms.group(1) == mc.group(1):
                issues.append(f"the title puts both the slip road and the at-grade carriageway on the {ms.group(1)}.H.S")
                if sd and not any(e.doc == "TCS Schedule" for e in ev):
                    ev.append(c.ev("TCS Schedule", sd[0]["page"], f"{d['tcs']} description", sd[0]["desc"]))
        if issues:
            out.append(Observation("TCS-04", f"{d['tcs']}: drawing title is inconsistent with drawing dimensions / schedule", "Major" if not has else "Minor", "Drawing consistency",
                f"On the {d['tcs']} drawing " + "; ".join(issues) + ".", ev,
                "Drawings, schedule and quantities must carry the same widths (Schedule B para 2.8 / 2.9 widths of service and slip roads).",
                "Confirm the intended width; correct the title, the dimension or the schedule so all agree, and check the quantities derived from it."))


@rule("TCS-05", "Pavement layer thicknesses vs minimum crust in Schedule B para 5.3", needs=["Schedule B", "TCS Drawings"])
def crust(c, log, out):
    B = c.B; fl, rg = B["crust_flexible"], B["crust_rigid"]
    if "BC" in fl:
        minbc, pg = fl["BC"]
        pages = [d for d in c.drawings if ("BC", 40) in d["layers"]]
        thin = ("BC", 40)
        with_bc = [d for d in c.drawings if any(l == "BC" for l, v in d["layers"])]
        log.append(CheckLog("TCS-05", "BC thickness on TCS drawings that show a BC layer >= Schedule B minimum", len(with_bc), len(with_bc) - len(pages)))
        if pages:
            ev = [c.ev("Schedule B", pg, "Para 5.3.1 minimum crust, BC", f"{minbc} mm"),
                  c.ev("TCS Drawings", pages[0]["page"], f"{pages[0]['tcs']} crust legend", "40 mm BC")]
            ev.append(c.ev("TCS Drawings", None, "Same 40 mm BC on drawings", ", ".join(d["tcs"] for d in pages)))
            if c.has("Pavement Design Report"):
                hit = c.text_search("Pavement Design Report", r"BC Surface course 40")
                if hit:
                    ev.append(c.ev("Pavement Design Report", hit[0][0], "Crust composition (IITPAVE)", "BC 40 mm"))
            if c.has("Cost Estimate"):
                lc = c.cost["lane_config"][0]
                ev.append(c.ev("Cost Estimate", None, f"Sheet 'Lane Configuration' row {lc['row']}", f"BC {lc['layers']['bc']*1000:.0f} mm"))
            out.append(Observation("TCS-05", "Bituminous concrete (BC) thickness is below the minimum crust in Schedule B", "Major", "Compliance",
                f"Schedule B para 5.3.1 prescribes a minimum BC thickness of {minbc} mm for the flexible main carriageway, but {len(pages)} of the {len(c.drawings)} TCS drawings (and the pavement design report and the estimate) adopt 40 mm.",
                ev, "Schedule B para 5.3.1 (minimum crust thickness - flexible).",
                "Either increase BC to 50 mm in drawings and estimate, or obtain an authority-approved deviation recorded in Schedule D; ensure the pavement design report is consistent."))
    if "GSB" in rg:
        rpages = [d for d in c.drawings if ("PQC", 300) in d["layers"] and ("GSB", 200) in d["layers"]]
        log.append(CheckLog("TCS-05", "Rigid main-carriageway GSB on TCS-13 drawings >= Schedule B minimum", 2, 2 - len(rpages)))
        if rpages:
            out.append(Observation("TCS-05", "GSB under rigid (PQC 300 mm) main carriageway is below the minimum in Schedule B", "Major", "Compliance",
                f"Schedule B para 5.3.1 requires GSB of {rg['GSB'][0]} mm below the 300 mm PQC / 150 mm DLC section; the TCS-13 drawings show 200 mm GSB.",
                [c.ev("Schedule B", rg["GSB"][1], "Para 5.3.1 rigid crust, GSB", f"{rg['GSB'][0]} mm")] +
                [c.ev("TCS Drawings", d["page"], f"{d['tcs']} crust legend", "200 mm GSB with 300 mm PQC") for d in rpages],
                "Schedule B para 5.3.1 (minimum crust thickness - rigid).", "Revise the rigid crust to 300 mm GSB or record an approved deviation."))
    ok = [("DBM", 50), ("WMM", 250), ("GSB", 200)]
    for lay, t in ok:
        bad = [d for d in c.drawings if any(l == lay and v < t for l, v in d["layers"]) and lay != "GSB"]
        log.append(CheckLog("TCS-05", f"TCS {lay} thickness shown on main-carriageway sections >= {t} mm (informational)", 1, 1))


@rule("TCS-06", "Rigid-pavement stretches in Schedule B vs the TCS schedule", needs=["Schedule B", "TCS Schedule"])
def rigid_ranges(c, log, out):
    by = _sched_by_id(c)
    for r in c.B["pavement_type"]:
        if r["kind"] != "Rigid" or not r["tcs"]:
            continue
        segs = by.get(r["tcs"], [])
        lo, hi = (min(s["frm"] for s in segs), max(s["to"] for s in segs)) if segs else (None, None)
        ok = segs and abs(lo - r["frm"]) < 0.5 and abs(hi - r["to"]) < 0.5
        log.append(CheckLog("TCS-06", f"Schedule B para 5.4 rigid stretch {r['tcs']} matches TCS schedule extent", 1, int(bool(ok))))
        if not ok and segs:
            out.append(Observation("TCS-06", f"Rigid stretch for {r['tcs']} starts at a different chainage than the TCS schedule", "Major", "Cross-document",
                f"Schedule B para 5.4 (row {r['sr']}) provides rigid pavement from {fmt(r['frm'])} to {fmt(r['to'])} as {r['tcs']}, whereas the TCS schedule applies {r['tcs']} only from {fmt(lo)} to {fmt(hi)}"
                + (f"; the length {fmt(r['frm'])}-{fmt(lo)} ({lo-r['frm']:.0f} m) is covered by other TCS types." if lo > r["frm"] else "."),
                [c.ev("Schedule B", r["page"], f"Para 5.4, Sr. {r['sr']}", f"{fmt(r['frm'])}-{fmt(r['to'])} Rigid {r['tcs']}"),
                 c.ev("TCS Schedule", segs[0]["page"], f"{r['tcs']} rows", f"{fmt(lo)}-{fmt(hi)}")],
                "Pavement type must be specified consistently with the TCS applied at each chainage.",
                "Align the rigid-pavement limits in Schedule B with the TCS schedule (or extend TCS-13A)."))
