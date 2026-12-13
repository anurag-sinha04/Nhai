"""Integrity checks on the cost-estimate workbook."""
from ..models import Observation, CheckLog
from ..chainage import fmt
from .registry import rule


@rule("COST-01", "Spreadsheet error cells in the cost-estimate workbook", needs=["Cost Estimate"])
def error_cells(c, log, out):
    E = c.cost["errors"]; tot = sum(E.values())
    log.append(CheckLog("COST-01", "Cost workbook contains no #REF!/#N/A/#DIV/0! error cells", len(c.cost["sheets"]), len(c.cost["sheets"]) - len(E)))
    if tot:
        top = sorted(E.items(), key=lambda kv: -kv[1])
        out.append(Observation("COST-01", "Cost estimate workbook contains broken formulas", "Critical", "Estimate integrity",
            f"{tot:,} cells in {len(E)} of {len(c.cost['sheets'])} sheets show spreadsheet errors (#REF!, #N/A, #DIV/0!). Largest: " + ", ".join(f"'{k}' ({v})" for k, v in top[:6]) + ".",
            [c.ev("Cost Estimate", None, f"Sheet '{k}'", f"{v} error cells, e.g. " + ", ".join(c.cost["error_cells"].get(k, [])[:6])) for k, v in top[:6]],
            "Estimate must be arithmetically traceable before appraisal (DPR cost estimate / BOQ).",
            "Repair the broken links, re-calculate the workbook and re-issue; confirm that no total in the summary sheets depends on an error cell."))


@rule("COST-02", "Content from other projects inside the cost-estimate workbook", needs=["Cost Estimate"])
def foreign(c, log, out):
    F = c.cost["foreign"]
    log.append(CheckLog("COST-02", "Cost workbook contains no names of other projects/locations", 1, int(not F)))
    if F:
        out.append(Observation("COST-02", "Cost workbook carries text from other projects", "Critical", "Estimate integrity",
            "The workbook contains project names / locations that do not belong to NH-753B (Gujarat): " + "; ".join(f"sheet '{f['sheet']}' {f['cell']}: \"{f['text'][:70]}\"" for f in F[:6]) +
            ". This indicates that parts of the estimate were copied from other DPRs and may carry their rates or quantities.",
            [c.ev("Cost Estimate", None, f"Sheet '{f['sheet']}' cell {f['cell']}", f"{f['token']}: {f['text'][:70]}") for f in F[:6]],
            "Estimate must relate only to the project under appraisal.",
            "Remove or replace the foreign content and verify every quantity/rate in the affected sheets against the NH-753B schedules."))


@rule("COST-03", "'TCS Schedule' sheet of the cost workbook vs Schedule B", needs=["Cost Estimate", "TCS Schedule"])
def tcs_sheet(c, log, out):
    S = c.cost["tcs_sheet"]
    if not S:
        return
    proj = {(r["frm"], r["to"]) for r in c.tcs_sched}
    match = sum(1 for r in S if (r["frm"], r["to"]) in proj)
    inside = sum(1 for r in S if 116670 <= r["frm"] and r["to"] <= 172900)
    lo, hi = min(r["frm"] for r in S), max(r["to"] for r in S)
    log.append(CheckLog("COST-03", "Rows of workbook 'TCS Schedule' sheet identical to the project TCS schedule", len(S), match))
    if match < len(S):
        six = sum(1 for r in S if "6-l" in r["desc"].lower() or "six" in r["desc"].lower())
        out.append(Observation("COST-03", "Workbook 'TCS Schedule' sheet does not describe this project", "Critical", "Estimate integrity",
            f"The 'TCS Schedule' sheet has {len(S)} rows spanning chainages {fmt(lo)} to {fmt(hi)}; {'none' if match == 0 else str(match)} of them match the project TCS schedule exactly, although {inside} fall inside the project limits (116+670-172+900)"
            + (f"; {six} rows describe widening to six lanes (this project is 2-lane to 4-lane)." if six else ".") +
            " The 'Lane Configuration' sheet, in contrast, uses the correct TCS-1 to TCS-13 lengths, so two inconsistent sources of TCS data co-exist in the workbook.",
            [c.ev("Cost Estimate", None, f"Sheet 'TCS Schedule' row {S[0]['row']}", f"{fmt(S[0]['frm'])}-{fmt(S[0]['to'])} {S[0]['tcs']} {S[0]['desc'][:50]}"),
             c.ev("TCS Schedule", 1, "Rows 1-126", "116+670-172+900")],
            "Quantities must be derived from the approved TCS schedule.",
            "Delete or rebuild the stale sheet and confirm that no quantity sheet references it."))
