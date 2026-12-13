"""Schedule A (Site of the project)."""
import re
from .common import region, ch, num

C = r"(\d{3}\+\d{3})"


def parse(doc):
    A = {"landuse": [], "row": [], "carriageway": [], "culverts": [], "minor_bridges": [], "junctions": [], "counts": {}}
    for pg, ln in doc.lines():
        m = re.match(r"^\s*(\d+)\.\s+" + C + r"\s+" + C + r"\s+(\d+)\s+([A-Za-z][A-Za-z\- ]+?)\s*$", ln)
        if m:
            A["landuse"].append(dict(sr=int(m[1]), frm=ch(m[2]), to=ch(m[3]), length=num(m[4]), use=m[5].strip(), page=pg))
            continue
        m = re.match(r"^\s*(\d+)\.\s+" + C + r"\s+" + C + r"\s+(\d+)\s+(\d+)\s*$", ln)
        if m:
            A["row"].append(dict(sr=int(m[1]), frm=ch(m[2]), to=ch(m[3]), length=num(m[4]), erow=num(m[5]), page=pg))
            continue
        m = re.match(r"^\s*(\d)\s+" + C + r"\s+" + C + r"\s+([\d.]+)\s+(.*)$", ln)
        if m and pg <= 7:
            A["carriageway"].append(dict(sr=int(m[1]), frm=ch(m[2]), to=ch(m[3]), length=num(m[4]), rest=m[5].strip(), page=pg))
    for pg, ln in region(doc, r"^\s*9\.\s+Culverts", r"^\s*10\.\s+Total number"):
        m = re.match(r"^\s*(\d+)\s+" + C + r"\s+(Pipe Culvert|Box Culvert)\s+(\d+)\s+([\d.]+)\s*(.*)$", ln)
        if m:
            A["culverts"].append(dict(sr=int(m[1]), ch=ch(m[2]), kind=m[3], n=int(m[4]), span=num(m[5]), remark=m[6].strip(), page=pg))
    for pg, ln in region(doc, r"^\s*8\.\s+Minor Bridges", r"^\s*9\.\s+Culverts"):
        m = re.match(r"^\s*(\d+)\s+(1\d\d\+\d{3})\b(.*)$", ln)
        if m:
            A["minor_bridges"].append(dict(sr=int(m[1]), ch=ch(m[2]), rest=m[3].strip(), page=pg))
    for pg, ln in region(doc, r"C\.\s+Details of connecting road", r"^\s*2\.\s+Land"):
        m = re.match(r"^\s*(\d+)\s+(\d{3}\+\d{3})\s+(.*)$", ln)
        if m:
            A["junctions"].append(dict(sr=int(m[1]), ch=ch(m[2]), rest=m[3].strip(), page=pg))
    for pg, ln in region(doc, r"^\s*10\.\s+Total number", r"^\s*11\.\s+Bus bays"):
        m = re.match(r"^\s*\((\w)\)\s+No\. of ([A-Za-z ./]+?)\s+(\d+|-)\s*$", ln)
        if m:
            A["counts"][m[2].strip()] = (0 if m[3] == "-" else int(m[3]), pg)
    return A
