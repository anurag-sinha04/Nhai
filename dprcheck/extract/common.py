import re
from ..chainage import parse as ch

CHN = r"(\d{2,3}\+\d{3})"


def region(doc, start_re, end_re=None, min_page=1):
    """Yield (page, line) between the first line matching start_re (on/after min_page) and end_re."""
    on = False
    for pg, ln in doc.lines():
        if pg < min_page:
            continue
        if not on:
            if re.search(start_re, ln):
                on = True
            continue
        if end_re and re.search(end_re, ln):
            return
        yield pg, ln


def num(s):
    s = str(s).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None
