"""Excel inputs: the cost-estimate workbook and the alignment (curve) report."""
import re
import warnings
import openpyxl

warnings.filterwarnings("ignore")

ERR = {"#REF!", "#N/A", "#DIV/0!", "#VALUE!", "#NAME?", "#NUM!", "#NULL!"}
# Names of other projects / places that must not appear in the NH-753B (Gujarat) cost workbook.
FOREIGN_TOKENS = ["Amingaon", "Doul Gobinda", "Doulgobinda", "NH-27", "Vissannapeta", "Putrela", "Assam", "Odisha",
                  "Andhra", "Telangana", "Guwahati", "Meghalaya"]


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_cost(path):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    C = {"errors": {}, "error_cells": {}, "foreign": [], "sheets": wb.sheetnames, "minor_bridges": [], "major_bridges": [],
         "grade_sep": [], "culverts": [], "bus": {}, "lane_config": [], "tcs_sheet": [], "file": path}
    foreign_re = re.compile("|".join(re.escape(t) for t in FOREIGN_TOKENS), re.I)
    for ws in wb.worksheets:
        n_err = 0
        for r_i, row in enumerate(ws.iter_rows(values_only=True), 1):
            for c_i, v in enumerate(row, 1):
                if isinstance(v, str):
                    if v.strip() in ERR:
                        n_err += 1
                        cells = C["error_cells"].setdefault(ws.title, [])
                        if len(cells) < 8:
                            cells.append(f"{openpyxl.utils.get_column_letter(c_i)}{r_i}")
                    elif len(v) < 400:
                        m = foreign_re.search(v)
                        if m:
                            C["foreign"].append(dict(sheet=ws.title, cell=f"{openpyxl.utils.get_column_letter(c_i)}{r_i}",
                                                     token=m.group(0), text=v.strip()[:160]))
        if n_err:
            C["errors"][ws.title] = n_err
    # structured sheets
    ws = wb["Bridge"]
    mode = None
    for r_i, row in enumerate(ws.iter_rows(values_only=True), 1):
        if row[0] == "Minor Bridges": mode = "minor"
        elif row[0] == "Major Bridges": mode = "major"
        if mode and isinstance(row[0], (int, float)) and row[1] and _f(row[1]):
            d = dict(sheet="Bridge", row=r_i, ch=_f(row[1]), skew=_f(row[3]), n=_f(row[4]), span=_f(row[6]),
                     proposal=row[7], width=_f(row[8]), slab=_f(row[9]), amount=_f(row[10]))
            C["minor_bridges" if mode == "minor" else "major_bridges"].append(d)
    ws = wb["Grade Separator"]
    for r_i, row in enumerate(ws.iter_rows(values_only=True), 1):
        if isinstance(row[0], (int, float)) and row[2] in ("Flyover", "VUP", "LVUP", "PUP", "SVUP", "FOB"):
            C["grade_sep"].append(dict(sheet="Grade Separator", row=r_i, ch=_f(row[1]), kind=row[2], size=row[3],
                                       proposal=row[4], amount=_f(row[5]), slab=_f(row[6]), width=_f(row[11]) if len(row) > 11 else None))
    ws = wb["Culvert"]
    kind = None
    for r_i, row in enumerate(ws.iter_rows(values_only=True), 1):
        if isinstance(row[0], str) and "Culvert" in row[0] and len(row[0]) < 30:
            kind = row[0].strip()
        if isinstance(row[0], (int, float)) and row[2] and "Culvert" in str(row[2]):
            vals = [v for v in row if v is not None]
            ch_val = next((_f(v) for v in row[3:12] if _f(v) and 100000 < _f(v) < 200000), None)
            n = span = None
            for i, v in enumerate(row):
                if v == "x" and i > 0:
                    n, span = _f(row[i - 1]), _f(row[i + 1]); break
            C["culverts"].append(dict(sheet="Culvert", row=r_i, ch=ch_val, kind=str(row[2]), n=n, span=span,
                                      proposal=next((v for v in row if isinstance(v, str) and ("New" in v or "Recon" in v or "Widen" in v)), None)))
    ws = wb["Abs-Bus Bay"]
    for r_i, row in enumerate(ws.iter_rows(values_only=True), 1):
        if isinstance(row[0], (int, float)) and isinstance(row[3], str) and "Bus" in row[3]:
            C["bus"][row[3].strip()] = dict(qty=_f(row[1]), row=r_i)
    ws = wb["Lane Configuration"]
    for r_i, row in enumerate(ws.iter_rows(values_only=True), 1):
        if isinstance(row[1], str) and row[1].startswith("TCS-"):
            els = [_f(v) or 0.0 for v in row[5:26]]
            C["lane_config"].append(dict(sheet="Lane Configuration", row=r_i, tcs=row[1], total_length=_f(row[2]),
                                         elements=els, stated_total=_f(row[26]), layers=dict(
                                             subgrade=_f(row[29]), gsb=_f(row[30]), wmm=_f(row[31]), dbm=_f(row[32]), bc=_f(row[33]))))
    ws = wb["TCS Schedule"]
    for r_i, row in enumerate(ws.iter_rows(values_only=True), 1):
        if isinstance(row[0], (int, float)) and _f(row[1]) and _f(row[2]):
            C["tcs_sheet"].append(dict(sheet="TCS Schedule", row=r_i, frm=_f(row[1]), to=_f(row[2]), tcs=row[4], desc=str(row[5] or "")[:90]))
    return C


def load_curves(path):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = next(w for w in wb.worksheets if w.title.strip().upper() == "HCR")
    rows = []
    for r_i, row in enumerate(ws.iter_rows(min_row=5, values_only=True), 5):
        if row[0] is None:
            if r_i > 2000:
                break
            continue
        if not isinstance(row[0], (int, float)):
            continue
        def st(s):
            m = re.search(r"(\d+)\+(\d+(?:\.\d+)?)", str(s or ""))
            return int(m.group(1)) * 1000 + float(m.group(2)) if m else None
        rad = re.search(r"([\d.]+)", str(row[7] or ""))
        sp = re.search(r"(\d+)", str(row[12] or ""))
        rows.append(dict(sr=int(row[0]), row=r_i, start=st(row[9]), end=st(row[10]), radius=float(rad.group(1)) if rad else None,
                         transition=_f(re.sub(r"[^\d.]", "", str(row[8] or "")) or None), kmph=int(sp.group(1)) if sp else None,
                         e=_f(row[13]), kind=str(row[15] or "")))
    return rows
