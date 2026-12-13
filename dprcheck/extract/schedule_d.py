"""Schedule D (Specifications) - design speed deviation table and referenced circulars/manuals."""
import re
from .common import region, ch, num

C = r"(\d{3}\+\d{3})"


def parse(doc):
    D = {"speed": [], "speed_total": None}
    for pg, ln in doc.lines():
        m = re.match(r"^\s*(\d+)\s+" + C + r"\s+" + C + r"\s+(\d+)\s+(\d+)\s*km/h", ln)
        if m:
            D["speed"].append(dict(sr=int(m[1]), frm=ch(m[2]), to=ch(m[3]), length=num(m[4]), kmph=int(m[5]), page=pg))
        m = re.search(r"Total Length \(m\)\s+(\d+)", ln)
        if m:
            D["speed_total"] = (num(m[1]), pg)
    return D
