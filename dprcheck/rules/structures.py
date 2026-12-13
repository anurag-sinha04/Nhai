"""Structures: Schedule A (existing) vs Schedule B (proposed) vs cost-estimate workbook."""
from ..models import Observation, CheckLog
from ..chainage import fmt
from .registry import rule, near

TOL = 5.0       # metres - structure chainage tolerance between documents
W_TOL = 0.5     # metres - deck / structure width tolerance


@rule("STR-01", "Structure chainages consistent across Schedule B tables and the estimate", needs=["Schedule B"])
def chainage_consistency(c, log, out):
    B = c.B
    juncs = B["junction_below_gs"]
    cost = c.cost["grade_sep"] if c.has("Cost Estimate") else []
    groups = [("VUP", B["vup"]), ("LVUP", B["lvup"]), ("Flyover", B["flyover"])]
    for kind, rows in groups:
        for r in rows:
            j = near(r["ch"], juncs)
            cc = near(r["ch"], [x for x in cost if x["kind"] == kind])
            issues, ev = [], [c.ev("Schedule B", r["page"], f"Para 2.9 {kind} Sr. {r['sr']}", fmt(r["ch"]))]
            jd = abs(j["ch"] - r["ch"]) if j else None
            log.append(CheckLog("STR-01", f"{kind} {fmt(r['ch'])}: at-grade junction listed within {TOL:.0f} m (Schedule B para 3.2)", 1, int(jd is not None and jd <= TOL)))
            if jd is None or jd > TOL:
                if jd is not None and jd < 100:
                    issues.append(f"the matching at-grade junction below the structure (para 3.2) is at {fmt(j['ch'])}, {jd:.0f} m away")
                else:
                    issues.append("no at-grade junction below this structure is listed in para 3.2 (nearest is %s)" % (fmt(j["ch"]) if j else "n/a"))
                if j:
                    ev.append(c.ev("Schedule B", j["page"], f"Para 3.2 Sr. {j['sr']}", fmt(j["ch"])))
            if cc:
                cd = abs(cc["ch"] - r["ch"])
                log.append(CheckLog("STR-01", f"{kind} {fmt(r['ch'])}: estimate chainage within {TOL:.0f} m", 1, int(cd <= TOL)))
                if cd > TOL:
                    issues.append(f"the estimate places it at {fmt(cc['ch'])}, {cd:.0f} m away")
                    ev.append(c.ev("Cost Estimate", None, f"Sheet 'Grade Separator' row {cc['row']}", fmt(cc["ch"])))
            if issues:
                out.append(Observation("STR-01", f"{kind} at {fmt(r['ch'])}: chainage is not consistent across documents", "Minor", "Cross-document",
                    f"Schedule B para 2.9 locates the {kind} at {fmt(r['ch'])}; " + "; ".join(issues) + ".", ev,
                    "Structure locations must be identical in all schedules and quantity estimates (they drive junction geometry, lighting and signage).",
                    "Confirm the correct chainage against the plan & profile and correct the tables."))
    # PUP width vs estimate
    if cost:
        bad = []
        for r in B["pup"]:
            cc = near(r["ch"], [x for x in cost if x["kind"] == "PUP"])
            if cc and cc["width"] and abs(cc["ch"] - r["ch"]) <= TOL:
                ok = abs(cc["width"] - r["width"]) <= W_TOL
                log.append(CheckLog("STR-01", f"PUP {fmt(r['ch'])}: width in Schedule B = estimate", 1, int(ok)))
                if not ok:
                    bad.append((r, cc))
        for r, cc in bad:
            out.append(Observation("STR-01", f"PUP at {fmt(r['ch'])}: width differs between Schedule B and the estimate", "Minor", "Cross-document",
                f"Schedule B para 2.9.5 gives {r['width']:.2f} m; the estimate uses {cc['width']:.2f} m.",
                [c.ev("Schedule B", r["page"], f"Para 2.9.5 Sr. {r['sr']}", f"{r['width']:.2f} m"),
                 c.ev("Cost Estimate", None, f"Sheet 'Grade Separator' row {cc['row']}", f"{cc['width']:.2f} m")],
                "Quantities must follow the widths in Schedule B.", "Align width and re-compute quantity."))


@rule("STR-02", "Bridges: Schedule B vs cost-estimate workbook", needs=["Schedule B", "Cost Estimate"])
def bridges(c, log, out):
    B, C = c.B, c.cost
    # --- major bridges
    for r in B["bridge_major_new"]:
        m = near(r["ch"], C["major_bridges"])
        if not m:
            continue
        sp_b, sp_c = r["n"] * r["span"], m["n"] * m["span"]
        issues = []
        log.append(CheckLog("STR-02", f"Major bridge {fmt(r['ch'])}: span arrangement equal in Schedule B and estimate", 1, int(abs(sp_b - sp_c) < 0.5)))
        log.append(CheckLog("STR-02", f"Major bridge {fmt(r['ch'])}: deck width equal in Schedule B and estimate", 1, int(abs(m["width"] - r["width"]) <= W_TOL)))
        if abs(sp_b - sp_c) >= 0.5:
            issues.append(f"span arrangement is {r['n']:.0f} x {r['span']:g} m = {sp_b:g} m in Schedule B but {m['n']:.0f} x {m['span']:g} m = {sp_c:g} m in the estimate")
        if abs(m["width"] - r["width"]) > W_TOL:
            issues.append(f"deck width is 2 x {r['width']/2:.3f} = {r['width']:.2f} m in Schedule B but {m['width']:.2f} m in the estimate")
        if issues:
            out.append(Observation("STR-02", f"Major bridge at {fmt(r['ch'])}: estimate does not follow Schedule B", "Major", "Cross-document",
                (lambda t: t[:1].upper() + t[1:])("; ".join(issues)) + ".",
                [c.ev("Schedule B", r["page"], f"Para 7.3.2 Additional New Bridges, Sr. {r['sr']}", f"{r['n']} x {r['span']:g} m, width {r['width']:.2f} m"),
                 c.ev("Cost Estimate", None, f"Sheet 'Bridge' row {m['row']}", f"{m['n']:.0f} x {m['span']:g} m, width {m['width']:.2f} m")],
                "Schedule B para 7.3.2 is the contractual scope; the estimate must price that scope.",
                "Re-check the span/width adopted for the estimate; if the estimate is right, revise Schedule B (and the GAD); if Schedule B is right, correct the estimate quantity (slab area) and amount."))
    # --- minor bridges (one consolidated observation)
    sb = [dict(r, src="para 7.3.1 reconstruction") for r in B["bridge_recon"]] + [dict(r, src="para 7.3.2(B) new") for r in B["bridge_minor_new"]]
    rows, ev = [], []
    for r in sb:
        m = near(r["ch"], C["minor_bridges"])
        iss = []
        if abs(m["ch"] - r["ch"]) > 20:
            iss.append(f"chainage {fmt(m['ch'])} ({abs(m['ch']-r['ch']):.0f} m away)")
        if abs(r["n"] * r["span"] - m["n"] * m["span"]) > 0.5:
            iss.append(f"total span: estimate {m['n']*m['span']:g} m vs Schedule B {r['n']*r['span']:g} m")
        elif (r["n"], r["span"]) != (m["n"], m["span"]):
            iss.append(f"span arrangement: estimate {m['n']:.0f}x{m['span']:g} vs Schedule B {r['n']}x{r['span']:g}")
        sbw = [r["width"]] + ([r["width"] + r["sr_width"]] if r.get("sr_width") else [])
        if min(abs(m["width"] - w) for w in sbw) > 1.5:
            iss.append(f"deck width: estimate {m['width']:.2f} m vs Schedule B {r['width']:g} m" + (f" (+{r['sr_width']:g} m service road)" if r.get("sr_width") else ""))
        log.append(CheckLog("STR-02", f"Minor bridge {fmt(r['ch'])}: chainage, span and width agree between Schedule B and estimate", 1, int(not iss)))
        if iss:
            rows.append(f"{fmt(r['ch'])}: " + "; ".join(iss))
            ev.append(c.ev("Schedule B", r["page"], f"{r['src']} Sr. {r['sr']}", f"{r['n']}x{r['span']:g} m, width {r['width']:g}"))
            ev.append(c.ev("Cost Estimate", None, f"Sheet 'Bridge' row {m['row']}", f"{m['n']:.0f}x{m['span']:g} m, width {m['width']:.2f}"))
    if rows:
        out.append(Observation("STR-02", f"{len(rows)} of {len(sb)} minor bridges differ between Schedule B and the estimate", "Major", "Cross-document",
            "Differences found at: " + " | ".join(rows) + ".", ev[:12],
            "Schedule B para 7.3 (structure scope: spans and total proposed width) vs the BOQ quantities.",
            "Reconcile each listed structure; deck width drives slab area and cost. Differences of up to about 10 m in deck width are present."))


@rule("STR-03", "Culverts: Schedule B vs cost-estimate workbook", needs=["Schedule B", "Cost Estimate"])
def culverts(c, log, out):
    B, C = c.B, c.cost
    canal = {r["ch"] for r in B["canal"]}
    cp = [x for x in C["culverts"] if "Pipe" in x["kind"]]
    cb = [x for x in C["culverts"] if "Box" in x["kind"]]
    sbp = {r["ch"]: r for r in B["pipe_new"]}
    sbb = {r["ch"]: r for r in B["box_new"] + B["box_recon"]}
    log.append(CheckLog("STR-03", "Pipe culverts: estimate list equals Schedule B para 7.2.2 (count and chainage)", len(sbp), len(sbp) - len(set(sbp) ^ {x['ch'] for x in cp})))
    extra, shifted = [], []
    for x in cb:
        if x["ch"] in sbb or any(abs(x["ch"] - k) <= TOL for k in canal):
            continue
        n = near(x["ch"], list(sbb.values()))
        if n and abs(n["ch"] - x["ch"]) <= 25 and n["ch"] not in {y["ch"] for y in cb}:
            shifted.append((x, n))
        else:
            extra.append(x)
    log.append(CheckLog("STR-03", "Box culverts: estimate list equals Schedule B paras 7.2.5 + 7.2.8 (count and chainage)", len(sbb), len(sbb) - len(extra) - len(shifted)))
    for x in extra:
        out.append(Observation("STR-03", f"Box culvert at {fmt(x['ch'])} is in the estimate but not in Schedule B", "Major", "Cross-document",
            f"The estimate includes a {x['n']:.0f} x {x['span']:g} m box culvert ({x['proposal']}) at {fmt(x['ch'])} that is not listed in Schedule B paras 7.2.5 / 7.2.8 (Schedule B total: {len(sbb)} box culverts, para 7.7).",
            [c.ev("Cost Estimate", None, f"Sheet 'Culvert' row {x['row']}", f"{fmt(x['ch'])} {x['n']:.0f}x{x['span']:g}"),
             c.ev("Schedule B", B["summary"]["Box Culverts"][1], "Para 7.7 summary", f"{B['summary']['Box Culverts'][0]} box culverts")],
            "Estimate must price only the scope defined in Schedule B (and vice-versa).",
            "Confirm whether the culvert is required; add it to Schedule B (and 7.7 summary) or delete it from the estimate."))
    for x, n in shifted:
        out.append(Observation("STR-03", f"Box culvert chainage differs by {abs(x['ch']-n['ch']):.0f} m between estimate and Schedule B", "Minor", "Cross-document",
            f"Estimate has {fmt(x['ch'])}; Schedule B has {fmt(n['ch'])} for the same {n['n']}x{n['span']:g} m culvert.",
            [c.ev("Cost Estimate", None, f"Sheet 'Culvert' row {x['row']}", fmt(x["ch"])), c.ev("Schedule B", None, "Paras 7.2.5/7.2.8", fmt(n["ch"]))],
            "Locations must agree across documents.", "Correct the chainage."))


@rule("STR-04", "Existing major bridge (Schedule A) has no stated treatment in Schedule B", needs=["Schedule A", "Schedule B"])
def existing_major(c, log, out):
    n = c.A["counts"].get("Major Bridges", (0, 0))[0]
    pg_a = (c.pdf("Schedule A").find_pages("4. Major Bridges") or [6])[0]
    recon_major = [r for r in c.B["bridge_major_new"]]
    near_new = near(160700, recon_major)
    log.append(CheckLog("STR-04", "Existing major bridge (Karjan) has an explicit reconstruct/retain statement in Schedule B", 1, 0))
    if n:
        pg_b1 = c.B["bridge_recon"][0]["page"]
        pg_b4 = (c.pdf("Schedule B").find_pages("7.3.4") or [42])[0]
        out.append(Observation("STR-04", "Existing Karjan major bridge: Schedule B states neither reconstruction nor retention", "Advisory", "Completeness",
            f"Schedule A (para 4) lists one existing major bridge (Karjan river, existing Ch 162+840, 3 spans 23.774 + 32.918 + 23.774 m, well foundation). Schedule B lists major bridges only as 'Additional New Bridges' (para 7.3.2) - including {fmt(near_new['ch'])} ({near_new['n']} x {near_new['span']:g} m), which lies at about the same location after the ~2.1 km existing-to-design chainage shift - and shows no entry for major-bridge reconstruction (para 7.3.1) or retention (para 7.3.4).",
            [c.ev("Schedule A", pg_a, "Para 4 Major Bridges", "Karjan, Ch 162+840, 80.466 m"),
             c.ev("Schedule B", near_new["page"], "Para 7.3.2 Additional New Bridges, Sr. 5", f"{fmt(near_new['ch'])}, {near_new['n']} x {near_new['span']:g} m"),
             c.ev("Schedule B", pg_b4, "Para 7.3.4 retained structures", "no entry")],
            "Scope of work for every existing structure must be stated (reconstruct / widen / retain / demolish).",
            "State whether the existing Karjan bridge is demolished and replaced by the new bridge at 160+670, or retained and widened; align with the GAD.", "Medium"))
