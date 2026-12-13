"""Identify a DPR document by its CONTENT, so recognition does not depend on the file name.

Scoring approach: every document type has weighted evidence (title phrases in the first two pages,
characteristic phrases anywhere in the first eight pages). The best-scoring type wins if its score is
high enough and clearly ahead of the runner-up; otherwise the file is left unidentified (and the user can
assign it manually) - the tool never guesses.
"""
import re, subprocess, warnings
warnings.filterwarnings("ignore")

SEP = r"\s*[-\u2013\u2014:]?\s*"
# (regex, weight, where)  where = "title" (first ~1200 characters = the title block) or "any" (first 8 pages)
PDF_SIGNATURES = {
    "Schedule A": [(r"(?i)site of the project", 3, "any"), (r"(?i)right of way|\bROW\b", 1, "any"),
                   (r"(?i)land use|land-use", 1, "any"), (r"(?i)existing (lane|carriageway|utilit)", 1, "any"), (r"(?i)details of existing", 1, "any")],
    "Schedule B": [(r"(?i)scope of the project", 3, "any"), (r"(?i)typical cross section", 1, "any"),
                   (r"(?i)grade separat", 1, "any"), (r"(?i)service road", 1, "any"), (r"(?i)realign|bypass", 1, "any")],
    "Schedule C": [(r"(?i)project facilities", 3, "any"), (r"(?i)roadside furniture", 1, "any"),
                   (r"(?i)toll plaza", 1, "any"), (r"(?i)traffic signs", 1, "any")],
    "Schedule D": [(r"(?i)specifications and standards", 3, "any"),
                   (r"(?i)manual of specifications", 1, "any"), (r"(?i)deviation", 1, "any")],
    "TCS Schedule": [(r"(?i)\bTCS schedule", 3, "title"), (r"(?i)typical cross section schedule", 3, "title")],
    "TCS Drawings": [(r"(?i)TYPICAL CROSS SECTION", 2, "any"), (r"(?i)DPR CONSULTANT", 2, "any"), (r"(?i)TCS LOCATION|TCS TITLE", 3, "any")],
    "Pavement Design Report": [(r"(?i)pavement design report", 5, "title"), (r"(?i)IITPAVE|design traffic|\bVDF\b", 1, "any"), (r"(?i)\bcrust\b|subgrade", 1, "any")],
    "DPR Main Report": [(r"(?i)\bDPR\b", 1, "title"), (r"(?i)main report", 5, "title"), (r"(?i)detailed project report", 1, "title"),
                        (r"(?i)executive summary|project description|project highlights", 1, "any")],
}
MIN_SCORE, MARGIN = 4, 1


def _pages(path, n=8):
    try:
        out = subprocess.run(["pdftotext", "-l", str(n), "-layout", path, "-"], capture_output=True, text=True, timeout=90).stdout
    except Exception:
        return []
    return [re.sub(r"\s+", " ", p) for p in out.split("\f") if p.strip()]


def pdf_head(path, pages=4):
    return " ".join(_pages(path, pages))


def score_pdf(path):
    pages = _pages(path)
    if not pages:
        return {}
    anyt = " ".join(pages)
    head = anyt[:1200]
    tcs_rows = len(re.findall(r"TCS-\d+[A-C]?\b", anyt))
    scores = {}
    for logical, sig in PDF_SIGNATURES.items():
        sc = sum(w for rx, w, where in sig if re.search(rx, head if where == "head" else anyt))
        if logical == "Pavement Design Report" and len(re.findall(r"(?i)pavement design", anyt)) >= 6:
            sc += 2                                 # a document that keeps talking about pavement design
        if logical == "TCS Schedule" and tcs_rows >= 10 and re.search(r"(?i)from\s+to|chainage", anyt[:3000]):
            sc += 3                                 # a table dominated by TCS numbers
        if logical == "TCS Drawings" and tcs_rows >= 10 and not re.search(r"(?i)DPR CONSULTANT", anyt):
            sc -= 2                                 # many TCS numbers but no drawing title block -> a schedule, not drawings
        scores[logical] = sc
    m = re.search(r"(?i)\bSCHEDULE" + SEP + r"['\"]?([A-D])\b", head)
    if m:                                           # the FIRST 'Schedule X' in the title block is the document's own heading
        scores["Schedule " + m.group(1).upper()] += 4
    return scores


def identify_pdf(path):
    sc = score_pdf(path)
    if not sc:
        return None
    ranked = sorted(sc.items(), key=lambda kv: -kv[1])
    (best, s1), (_, s2) = ranked[0], ranked[1]
    return best if s1 >= MIN_SCORE and s1 - s2 >= MARGIN else None


XLSX_KEYS = {"Cost Estimate": {"bridge", "culvert", "lane configuration", "abs-bus bay", "grade separator", "normative", "tcs schedule", "summary", "abstract"}}


def identify_xlsx(path):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True)
        names = [n.strip().lower() for n in wb.sheetnames]
        wb.close()
    except Exception:
        return None
    if any(n == "hcr" or n.startswith("hcr ") for n in names) and len(names) <= 12:
        return "Curve Report"
    hits = sum(1 for k in XLSX_KEYS["Cost Estimate"] if any(k in n for n in names))
    if hits >= 3 or (len(names) >= 20 and hits >= 2):
        return "Cost Estimate"
    return None
