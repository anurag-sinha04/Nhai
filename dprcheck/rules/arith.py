"""Arithmetic and internal-consistency checks (totals, row lengths, continuity, declared counts)."""
from ..models import Observation, CheckLog
from ..chainage import fmt
from .registry import rule


def _tables(c):
    T = []
    if c.has("Schedule A"):
        T += [("Schedule A", "Land-use table (Annex-I, para 2)", c.A["landuse"]),
              ("Schedule A", "Existing ROW table (Annexure-II)", c.A["row"]),
              ("Schedule A", "Existing carriageway table (Annex-I, para 3)", c.A["carriageway"])]
    if c.has("Schedule C"):
        T.append(("Schedule C", "Landscaping / tree plantation table (para 11)", c.C["trees"]))
    if c.has("Schedule D"):
        T.append(("Schedule D", "Annex-II design-speed deviation table", c.D["speed"]))
    if c.has("TCS Schedule"):
        T.append(("TCS Schedule", "TCS schedule", c.tcs_sched))
    if c.has("Schedule B"):
        T.append(("Schedule B", "Para 2.10 TCS table", c.tcs_b))
    return T


@rule("ARITH-02", "Row length equals 'to' minus 'from' chainage")
def row_lengths(c, log, out):
    for doc, name, rows in _tables(c):
        bad = [r for r in rows if r.get("length") is not None and abs((r["to"] - r["frm"]) - r["length"]) > 0.5]
        log.append(CheckLog("ARITH-02", f"{doc}: {name}", len(rows), len(rows) - len(bad)))
        for r in bad:
            out.append(Observation(
                "ARITH-02", "Stated length differs from chainage difference", "Minor", "Arithmetic",
                f"{doc}, {name}, row {r['sr']}: {fmt(r['frm'])} to {fmt(r['to'])} is {r['to']-r['frm']:.0f} m but length is stated as {r['length']:.0f} m.",
                [c.ev(doc, r["page"], f"{name}, Sr. {r['sr']}", f"{fmt(r['frm'])}-{fmt(r['to'])} = {r['length']:.0f} m")],
                "Internal arithmetic consistency of schedule tables.", "Correct the stated length or the chainages."))


@rule("ARITH-03", "Chainage continuity (gaps / overlaps) in contiguous tables")
def continuity(c, log, out):
    for doc, name, rows in _tables(c):
        if "Existing ROW" in name or "carriageway" in name.lower() or "Annex-II design" in name or "tree" in name.lower():
            continue  # tables that legitimately list only some stretches, or a different chainage base
        rs = sorted(rows, key=lambda r: r["frm"])
        issues = [(a, b) for a, b in zip(rs, rs[1:]) if abs(b["frm"] - a["to"]) > 0.5]
        log.append(CheckLog("ARITH-03", f"{doc}: {name} is contiguous", max(len(rs) - 1, 0), max(len(rs) - 1, 0) - len(issues)))
        for a, b in issues:
            kind = "gap" if b["frm"] > a["to"] else "overlap"
            out.append(Observation("ARITH-03", f"Chainage {kind} in {name}", "Major", "Completeness",
                f"{doc}: row {a['sr']} ends at {fmt(a['to'])} but row {b['sr']} starts at {fmt(b['frm'])} ({kind} of {abs(b['frm']-a['to']):.0f} m).",
                [c.ev(doc, a["page"], f"Sr. {a['sr']}", fmt(a["to"])), c.ev(doc, b["page"], f"Sr. {b['sr']}", fmt(b["frm"]))],
                "A schedule describing the whole project length must be contiguous.", "Add the missing section or correct the chainages."))
    if c.has("Schedule A"):
        rs = sorted(c.A["landuse"], key=lambda r: r["frm"])
        issues = [(a, b) for a, b in zip(rs, rs[1:]) if abs(b["frm"] - a["to"]) > 0.5]
        log.append(CheckLog("ARITH-03", "Schedule A: land-use table is contiguous", len(rs) - 1, len(rs) - 1 - len(issues)))


@rule("ARITH-01", "Stated total equals sum of listed rows")
def totals(c, log, out):
    if c.has("Schedule D") and c.D["speed_total"]:
        s = sum(r["length"] for r in c.D["speed"]); st, pg = c.D["speed_total"]
        log.append(CheckLog("ARITH-01", "Schedule D Annex-II: total length of 80 km/h sections", 1, int(abs(s - st) < 0.5)))
        if abs(s - st) >= 0.5:
            out.append(Observation("ARITH-01", "Design-speed deviation table: stated total does not equal sum of rows", "Minor", "Arithmetic",
                f"Schedule D Annex-II states a total length of {st:,.0f} m for the 80 km/h sections, but the {len(c.D['speed'])} listed rows add up to {s:,.0f} m (difference {st-s:+.0f} m).",
                [c.ev("Schedule D", pg, "Annex-II, 'Total Length (m)'", f"{st:,.0f} m (stated)"),
                 c.ev("Schedule D", c.D["speed"][0]["page"], "Annex-II rows 1-14", f"{s:,.0f} m (computed)")],
                "Schedule D, Annex-II (internal arithmetic).", "Correct the total to the sum of the rows, or correct the row(s) that cause the difference."))
    if c.has("Schedule C") and c.C["trees_total"]:
        rows = c.C["trees"]; L, N, pg = c.C["trees_total"]
        sl, sn = sum(r["length"] for r in rows), sum(r["n"] for r in rows)
        log.append(CheckLog("ARITH-01", "Schedule C para 11: total plantation length", 1, int(abs(sl - L) < 0.5)))
        log.append(CheckLog("ARITH-01", "Schedule C para 11: total number of trees", 1, int(sn == N)))
        for lab, a, b in (("length (m)", sl, L), ("number of trees", sn, N)):
            if abs(a - b) >= 0.5:
                out.append(Observation("ARITH-01", f"Plantation table: stated total {lab} differs from sum of rows", "Minor", "Arithmetic",
                    f"Schedule C para 11 states total {lab} = {b:,.0f}; rows add up to {a:,.0f}.",
                    [c.ev("Schedule C", pg, "Para 11 total row", f"{b:,.0f}")], "Internal arithmetic.", "Correct total."))
    if c.has("Schedule A"):
        tot = sum(r["length"] for r in c.A["carriageway"])
        log.append(CheckLog("ARITH-01", "Schedule A: carriageway table sums to 56,355 m", 1, int(abs(tot - 56355) < 0.5)))
        lu = sum(r["length"] for r in c.A["landuse"])
        log.append(CheckLog("ARITH-01", "Schedule A: land-use table sums to 56,355 m", 1, int(abs(lu - 56355) < 0.5)))
        rw = sum(r["length"] for r in c.A["row"])
        log.append(CheckLog("ARITH-01", "Schedule A: ROW table sums to 56,355 m", 1, int(abs(rw - 56355) < 0.5)))
    if c.has("TCS Schedule"):
        t = sum(r["length"] for r in c.tcs_sched)
        want = 172900 - 116670
        log.append(CheckLog("ARITH-01", "TCS schedule covers design chainage 116+670 to 172+900 (56,230 m)", 1, int(t == want)))
        if t != want:
            out.append(Observation("ARITH-01", "TCS schedule does not cover the full design length", "Major", "Completeness",
                f"TCS schedule rows add up to {t:,.0f} m; design length is {want:,.0f} m.", [c.ev("TCS Schedule", 1, "all rows", f"{t:,.0f} m")],
                "Schedule D / Schedule B: TCS to be provided for the entire project highway.", "Add or correct the missing sections."))


@rule("COUNT-01", "Declared structure counts equal rows listed (Schedule A)", needs=["Schedule A"])
def declared_counts_a(c, log, out):
    A = c.A; cnt = A["counts"]
    listed = {"Minor Bridges": len(A["minor_bridges"]),
              "Box Culverts": sum(1 for r in A["culverts"] if r["kind"] == "Box Culvert"),
              "Pipe Culverts": sum(1 for r in A["culverts"] if r["kind"] == "Pipe Culvert" and "yphon" not in r["remark"]),
              "Canal Syphon": sum(1 for r in A["culverts"] if "yphon" in r["remark"])}
    for k, n in listed.items():
        if k not in cnt:
            continue
        decl, pg = cnt[k]
        log.append(CheckLog("COUNT-01", f"Schedule A: declared '{k}' = rows listed", 1, int(decl == n)))
        if decl != n:
            where = "Annex-I para 8 (Minor Bridges)" if k == "Minor Bridges" else "Annex-I para 9"
            rows = A["minor_bridges"] if k == "Minor Bridges" else A["culverts"]
            out.append(Observation("COUNT-01", f"Schedule A: declared number of {k.lower()} differs from the list", "Minor", "Consistency",
                f"Para 10 declares {decl} {k.lower()} but {n} are listed in the table ({where}).",
                [c.ev("Schedule A", pg, "Annex-I para 10 total", str(decl)), c.ev("Schedule A", rows[0]["page"], where, f"{n} rows")],
                "Schedule A: total number of structures must equal the structures listed.",
                "Reconcile the total with the table; if one structure is intentionally excluded (e.g. counted under another head), say so in a remark."))
    if c.has("Schedule B"):
        S = c.B["summary"]; B = c.B
        pairs = [("VUP", len(B["vup"])), ("LVUP", len(B["lvup"])), ("PUP", len(B["pup"])), ("Flyover", len(B["flyover"])),
                 ("Major Bridge", len(B["bridge_major_new"])), ("Minor Bridge", len(B["bridge_recon"]) + len(B["bridge_minor_new"])),
                 ("Box Culverts", len(B["box_new"]) + len(B["box_recon"])), ("Pipe Culverts", len(B["pipe_new"]))]
        for k, n in pairs:
            if k in S:
                log.append(CheckLog("COUNT-01", f"Schedule B para 7.7: '{k}' = rows listed", 1, int(S[k][0] == n)))
                if S[k][0] != n:
                    out.append(Observation("COUNT-01", f"Schedule B summary of '{k}' differs from the tables", "Minor", "Consistency",
                        f"Para 7.7 states {S[k][0]} but the detailed tables list {n}.", [c.ev("Schedule B", S[k][1], "Para 7.7", str(S[k][0]))],
                        "Schedule B para 7.7.", "Reconcile."))
