"""Excel report: summary, observations, evidence, passed checks, run metadata."""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from ..models import REVIEW_FLAG

FILL = {"Critical": "F8C9C4", "Major": "FCE2B8", "Minor": "FFF5BF", "Advisory": "D6E6F5"}
HDR = PatternFill("solid", fgColor="1F3A5F")
thin = Side(style="thin", color="BBBBBB")


def _hdr(ws, cols, widths):
    ws.append(cols)
    for i, w in enumerate(widths, 1):
        c = ws.cell(row=1, column=i); c.font = Font(bold=True, color="FFFFFF"); c.fill = HDR
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


def write(path, obs, log, meta, health=None):
    wb = Workbook()
    ws = wb.active; ws.title = "Summary"
    ws.append(["NHAI DPR Review Assistant - validation report"]); ws["A1"].font = Font(bold=True, size=14)
    ws.append([REVIEW_FLAG]); ws["A2"].font = Font(bold=True, color="C00000")
    ws.append([])
    for k, v in meta.items():
        if not k.startswith('_'):
            ws.append([k, v])
    ws.append([])
    ws.append(["Severity", "Observations"]); ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    for sev in ("Critical", "Major", "Minor", "Advisory"):
        ws.append([sev, sum(1 for o in obs if o.severity == sev)]); ws.cell(row=ws.max_row, column=1).fill = PatternFill("solid", fgColor=FILL[sev])
    ws.append([]); ws.append(["Checks executed", len(log)]); ws.append(["Checks passed", sum(1 for l in log if not l.failed)])
    ws.column_dimensions["A"].width = 34; ws.column_dimensions["B"].width = 90

    wo = wb.create_sheet("Observations")
    _hdr(wo, ["ID", "Severity", "Title", "What is wrong (simple)", "Exactly what we found", "Where to look", "Why it matters", "How to check it yourself", "What to do", "Technical basis", "Rule", "Confidence", "Officer decision", "Officer remarks"],
         [9, 10, 38, 45, 70, 65, 40, 45, 45, 40, 9, 11, 16, 30])
    for o in obs:
        wo.append([o.obs_id, o.severity, o.title, o.headline, o.finding, "\n".join(o.where), o.why, o.check, o.action, o.requirement, o.rule_id, o.confidence, "", ""])
        r = wo.max_row
        for col in range(1, 15):
            cell = wo.cell(row=r, column=col); cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = Border(top=thin, bottom=thin, left=thin, right=thin)
        wo.cell(row=r, column=2).fill = PatternFill("solid", fgColor=FILL[o.severity])
    wo.auto_filter.ref = wo.dimensions

    we = wb.create_sheet("Evidence")
    _hdr(we, ["Obs ID", "Severity", "Document", "File", "Page", "Reference", "Value"], [9, 10, 22, 45, 7, 50, 60])
    for o in obs:
        for e in o.evidence:
            we.append([o.obs_id, o.severity, e.doc, e.file, e.page, e.ref, e.value])
    we.auto_filter.ref = we.dimensions

    wc = wb.create_sheet("Checks run")
    _hdr(wc, ["Rule", "Check", "Items checked", "Passed", "Failed"], [10, 100, 14, 10, 10])
    for l in log:
        wc.append([l.rule_id, l.description, l.checked, l.passed, l.failed])
        if l.failed:
            for col in range(1, 6):
                wc.cell(row=wc.max_row, column=col).fill = PatternFill("solid", fgColor="FCE2B8")
    wc.auto_filter.ref = wc.dimensions
    wh = wb.create_sheet("Extraction health")
    _hdr(wh, ["Document", "Table / item", "Items extracted", "Status"], [26, 50, 16, 20])
    for v in (health or {}).values():
        wh.append([v["document"], v["item"], v["count"], v["status"]])
        if v["status"] != "OK":
            for col in range(1, 5):
                wh.cell(row=wh.max_row, column=col).fill = PatternFill("solid", fgColor="F8C9C4")
    wb.save(path)
