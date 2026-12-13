"""Schedule C (Project facilities)."""
import re
from .common import region, ch, num

C = r"(\d{3}\+\d{3})"
CAT = re.compile(r"^\s*(I|II|III|IV|V-I|V-II|VI|VII|VIII)\s+([A-Za-z].*)$")


def parse(doc):
    S = {"sign_cats": [], "bus_shelters": [], "truck_laybyes": [], "trees": [], "trees_total": None, "km": {}, "misc": {}}
    # --- sign tables: rows per category + stated total
    cur = dict(cat="I", name="Mandatory/Regulatory", rows=[], total=None, page=6)
    S["sign_cats"].append(cur)
    for pg, ln in region(doc, r"^\s*I\s+Mandatory/Regulatory", r"^\s*Note: The locations of the placement", 5):
        m = CAT.match(ln)
        if m and not re.search(r"\d+\s*$", m[2]):
            cur = dict(cat=m[1], name=m[2].strip(), rows=[], total=None, page=pg)
            S["sign_cats"].append(cur)
            continue
        if cur is None:
            continue
        mt = re.search(r"Total:\s*(\d+)", ln)
        if mt:
            cur["total"] = int(mt[1]); continue
        mr = re.match(r"^\s*(\d+)\s+(.+?)\s{2,}(\d+)(?:\s{2,}.*)?$", ln)
        if mr:
            cur["rows"].append((int(mr[1]), mr[2].strip(), int(mr[3]), pg))
    # km / hm markers
    names = {"1": "km_markers", "2": "hm_markers", "3": "km5_stones"}
    for pg, ln in region(doc, r"^\s*3\.1\s+Kilometer and Hectometer", r"^\s*3\.2\s+Traffic Signs", 5):
        m = re.match(r"^\s*([123])\s{2,}(\d+)\s*$", ln)
        if m:
            S["km"][names[m[1]]] = (int(m[2]), pg)
    for pg, ln in region(doc, r"^\s*6\.1\s+Bus Shelters", r"Bus Bays shall be provided", 5):
        m = re.match(r"^\s*(\d+)\s+" + C + r"\s+(LHS|RHS)\s+(\d+)", ln)
        if m:
            S["bus_shelters"].append(dict(sr=int(m[1]), ch=ch(m[2]), side=m[3], page=pg))
    flatall = re.sub(r"\s+", " ", "\n".join(doc.pages))
    m = re.search(r"Bus Bays shall be provided at (\d+) locations", flatall)
    S["misc"]["bus_bays"] = int(m[1]) if m else None
    for pg, ln in region(doc, r"^\s*5\.\s+Truck Lay Byes", r"^\s*6\.\s+Bus Shelter", 5):
        m = re.match(r"^\s*(\d+)\s+(\d{3}\+\d{3})\s+(LHS|RHS)", ln)
        if m:
            S["truck_laybyes"].append(dict(sr=int(m[1]), ch=ch(m[2]), side=m[3], page=pg))
    for pg, ln in region(doc, r"11\.\s+Land Scaping", r"12\.\s+Highway Patrol", 5):
        m = re.match(r"^\s*(\d+)\s+" + C + r"\s+" + C + r"\s+(\d+)\s+(\d+)\s*$", ln)
        if m:
            S["trees"].append(dict(sr=int(m[1]), frm=ch(m[2]), to=ch(m[3]), length=num(m[4]), n=int(m[5]), page=pg))
        m = re.match(r"^\s*Total\s+(\d+)\s+(\d+)\s*$", ln)
        if m:
            S["trees_total"] = (int(m[1]), int(m[2]), pg)
    m = re.search(r"(?i)service road of ([\d.]+) m width.{0,90}?between Ch (\d+\+\d+) to Ch (\d+\+\d+) \(length ([\d.]+) km\)", flatall)
    if m:
        pg = doc.find_pages("Service road of 7.0 m width")
        S["misc"]["toll_service_road"] = dict(width=float(m[1]), frm=ch(m[2]), to=ch(m[3]), km=float(m[4]), page=(pg[0] if pg else 3))
    m = re.search(r"Roadway Indicators (\d+)", flatall)
    if m:
        S["misc"]["roadway_indicators"] = (int(m[1]), doc.find_pages("Roadway Indicators")[0])
    return S
