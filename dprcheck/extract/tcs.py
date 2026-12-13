"""TCS schedule (PDF table), TCS drawings (PDF, one per page) and Schedule B section 2.10."""
import re
from .common import ch, num

ROW = re.compile(r"^\s*(\d+)\s+(\d{3}\+\d{3})\s+(\d{3}\+\d{3})\s+(\d+(?:\.\d+)?)\s+(TCS-\d+[A-C]?)\b\s*(.*)$")


def parse_schedule_rows(doc, min_page=1):
    rows = []
    for pg, ln in doc.lines():
        if pg < min_page:
            continue
        m = ROW.match(ln)
        if m:
            rows.append(dict(sr=int(m.group(1)), frm=ch(m.group(2)), to=ch(m.group(3)),
                             length=num(m.group(4)), tcs=m.group(5), desc=m.group(6).strip(), page=pg))
    return rows


def parse_sched_b_tcs(schedb):
    """Schedule B 2.10 table (design chainage wise TCS)."""
    rows = parse_schedule_rows(schedb, min_page=10)
    # keep only the first contiguous 1..N run (table may be quoted again elsewhere)
    out, expect = [], 1
    for r in rows:
        if r["sr"] == expect:
            out.append(r); expect += 1
    return out


CAPTION = re.compile(r"^\s*TCS-\s?(\d+)\s*(?:\(([A-C])\))?\s*$")
LAYER = re.compile(r"(\d{2,3})\s?mm\s+(?:REINFORCED\s+)?(BC|DBM|WMM|GSB|PQC|DLC)\b", re.I)
WIDTH_IN_TITLE = re.compile(r"(\d+(?:\.\d+)?)\s?M\.?\s+(?:WIDE\s+)?(SLIP|SERVICE|CONNECTING)\s+ROAD", re.I)


def parse_drawings(doc_raw):
    """One drawing per page (page 1 is the cover). Uses the vector-text layer; table OCR is separate."""
    out = []
    for pg, text in enumerate(doc_raw.pages, 1):
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        cap = None
        for l in lines:
            m = CAPTION.match(l)
            if m:
                cap = "TCS-" + m.group(1) + (m.group(2) or "")
        if not cap:
            continue
        flat = re.sub(r"\s+", " ", text)
        title = ""
        for i, l in enumerate(lines):
            if re.search(r"\bLANE\b", l) and re.search(r"CARRIAGEWAY|APPROACH|FLYOVER|DEPRESSED", l):
                seg = " ".join(lines[i:i + 3])
                if re.search(r"ROAD|SIDE|MEDIAN|SECTION|WALL", seg):
                    title = re.sub(r"\s+", " ", seg)
                    break
        mw = WIDTH_IN_TITLE.search(title)
        layers = sorted({(m.group(2).upper(), int(m.group(1))) for m in LAYER.finditer(flat)})
        dims = sorted({int(x) for x in re.findall(r"\b(\d{3,5})\b", text) if 250 <= int(x) <= 60000})
        out.append(dict(page=pg, tcs=cap, title=title, title_width=(float(mw.group(1)), mw.group(2).lower()) if mw else None,
                        layers=layers, dims=dims, text=flat))
    return out
