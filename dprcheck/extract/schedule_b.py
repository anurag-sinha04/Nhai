"""Schedule B (Scope of the project) - structured tables used for cross-checks."""
import re
from .common import region, ch, num

C = r"(\d{3}\+\d{3})"


def _rows(doc, start, end, rx, conv, min_page=5):
    out = []
    pat = re.compile(rx)
    for pg, ln in region(doc, start, end, min_page):
        m = pat.match(ln)
        if m:
            d = conv(m); d["page"] = pg; out.append(d)
    return out


def parse(doc):
    B = {}
    vu = r"^\s*(\d+)\s+" + C + r"\s+([\d.]+)\s+(?:Yes|-)\s+(\d+)\s*x\s*(\d+)\s+([\d.]+)"
    cv = lambda m: dict(sr=int(m[1]), ch=ch(m[2]), width=num(m[3]), n=int(m[4]), span=num(m[5]), vclr=num(m[6]))
    B["vup"] = _rows(doc, r"2\.9\.2\s+Vehicle Underpass", r"2\.9\.3", vu, cv)
    B["lvup"] = _rows(doc, r"2\.9\.3\s+Light Vehicle", r"2\.9\.4", vu, cv)
    pu = r"^\s*(\d+)\s+" + C + r"\s+([\d.]+)\s+(?:Yes|-)\s+(\d+)\s*x\s*(\d+)\s+(\d+)"
    B["pup"] = _rows(doc, r"2\.9\.5\s+Cattle", r"2\.9\.6", pu,
                     lambda m: dict(sr=int(m[1]), ch=ch(m[2]), width=num(m[3]), n=int(m[4]), span=num(m[5])))
    fl = r"^\s*(\d)\s+" + C + r"\s+([\d.]+|-)\s+([\d.]+|-)\s+(.+?)\s+(\d{2,3})\s+(TCS-\w+)"
    B["flyover"] = _rows(doc, r"2\.9\.8\s+Flyovers", r"\*Clear span", fl,
                         lambda m: dict(sr=int(m[1]), ch=ch(m[2]), arrangement=m[5].strip(), length=num(m[6]), tcs=m[7]))
    B["pipe_new"] = _rows(doc, r"7\.2\.2\s+New", r"7\.2\.3", r"^\s*(\d+)\s+" + C + r"\s+Pipe Culvert\s+-\s+(\d+)x([\d.]+)",
                          lambda m: dict(sr=int(m[1]), ch=ch(m[2]), n=int(m[3]), span=num(m[4])))
    bx = r"^\s*(\d+)\s+" + C + r"\s+-\s+(\d+)\s+x\s+([\d.]+)\s+([\d.]+)"
    bcv = lambda m: dict(sr=int(m[1]), ch=ch(m[2]), n=int(m[3]), span=num(m[4]), height=num(m[5]))
    B["box_new"] = _rows(doc, r"7\.2\.4\s+Construction of Box", r"7\.2\.6", bx, bcv)
    B["box_recon"] = _rows(doc, r"7\.2\.8\s+Reconstruction", r"7\.2\.9", bx, bcv)
    br = r"^\s*(\d+)\s+" + C + r"\s+(\d+)\s+x\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(\S+)\s+(\S+)"
    B["bridge_recon"] = _rows(doc, r"7\.3\.1\s+Existing bridges", r"7\.3\.2\s+Additional", br,
        lambda m: dict(sr=int(m[1]), ch=ch(m[2]), n=int(m[3]), span=num(m[4]), total=num(m[5]), width=num(m[6]),
                       sr_width=(None if m[7] == "-" else num(m[7]))))
    # row 19 (150+250) is split over several lines
    for pg, ln in region(doc, r"7\.3\.1\s+Existing bridges", r"7\.3\.2\s+Additional", 5):
        m = re.match(r"^\s*19\s+(\d+)\s+x\s+(\d+)\s+(\d+)\s+2 x ([\d.]+)", ln)
        if m:
            B["bridge_recon"].append(dict(sr=19, ch=ch("150+250"), n=int(m[1]), span=num(m[2]), total=num(m[3]),
                                          width=2 * num(m[4]), sr_width=None, page=pg))
    B["canal"] = _rows(doc, r"7\.3\.1\s+Existing bridges", r"7\.3\.2\s+Additional", r"^\s*(\d)\s+" + C + r"\s+(\d)x(\d+)\s+Canal",
                       lambda m: dict(sr=int(m[1]), ch=ch(m[2]), n=int(m[3]), span=num(m[4])))
    mj = r"^\s*(\d)\s+" + C + r"\s+(\d+)\s+x\s+([\d.]+)\s+([\d.]+)\s+(\w+)\s+2 x ([\d.]+)"
    B["bridge_major_new"] = _rows(doc, r"7\.3\.2\s+Additional", r"Minor Bridges|\(B\)", mj,
        lambda m: dict(sr=int(m[1]), ch=ch(m[2]), n=int(m[3]), span=num(m[4]), total=num(m[5]), kind=m[6], width=2 * num(m[7])))
    mn = r"^\s*(\d)\s+" + C + r"\s+(\d+)\s+x\s+([\d.]+)\s+Stream\s+2 x ([\d.]+)"
    B["bridge_minor_new"] = _rows(doc, r"7\.3\.2\s+Additional", r"7\.3\.3", mn,
        lambda m: dict(sr=int(m[1]), ch=ch(m[2]), n=int(m[3]), span=num(m[4]), width=2 * num(m[5])))
    jr = r"^\s*(\d+)\s+" + C + r"\s+([XTY])\b"
    jv = lambda m: dict(sr=int(m[1]), ch=ch(m[2]), kind=m[3])
    B["junction_major"] = _rows(doc, r"3\.1\.1\s+Major", r"3\.1\.2", jr, jv)
    B["junction_minor"] = _rows(doc, r"3\.1\.2\s+Minor", r"^\s*3\.2\s+At-Grade", jr, jv)
    B["junction_below_gs"] = _rows(doc, r"^\s*3\.2\s+At-Grade", r"^\s*(3\.3|4)\s{2,}[A-Za-z]{3}", jr, jv)
    sr = r"^\s*(\d)\s+" + C + r"\s+" + C + r"\s+(.*?)\s+(TCS-\w+)\s*$"
    def sconv(m):
        nums = re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])", m[4])
        return dict(sr=int(m[1]), frm=ch(m[2]), to=ch(m[3]), total=num(nums[-1]) if nums else None,
                    width=next((float(x) for x in re.findall(r"\b(\d\.\d0)\b", m[4])), None), tcs=m[5])
    B["service_roads"] = _rows(doc, r"2\.8\.2\s+The Service", r"2\.8\.3|^\s*2\.9\s", sr, sconv)
    rg = r"^\s*(\d+)\s+" + C + r"\s+" + C + r"\s+(Flexible|Rigid)\s*(TCS-\w+)?"
    B["pavement_type"] = _rows(doc, r"^\s*5\.4\s+Reconstruction", r"^\s*5\.5\s", rg,
        lambda m: dict(sr=int(m[1]), frm=ch(m[2]), to=ch(m[3]), kind=m[4], tcs=m[5]))
    def crust(start, end):
        d = {}
        for pg, ln in region(doc, start, end, 5):
            m = re.match(r"^\s*(Subgrade|GSB|Reinforced WMM|WMM|DBM|BC|DLC|PQC)\s{2,}(\d+)\s*$", ln)
            if m:
                d[m[1].upper().replace("REINFORCED ", "")] = (int(m[2]), pg)
        return d
    B["crust_flexible"] = crust(r"5\.3\.1\s+Main carriageway", r"Additionally, Main")
    B["crust_rigid"] = crust(r"rigid pavement as per TCS-13", r"5\.3\.2")
    # structure summary 7.7
    summ = {}
    for pg, ln in region(doc, r"7\.7\s+A summary", r"^\s*8\s+Traffic", 5):
        m = re.match(r"^\s*(\d+\.?)\s+([A-Za-z ]+?)\s{2,}(\d+|-)\s+-?\s*$", ln)
        if m:
            summ[m[2].strip()] = (0 if m[3] == "-" else int(m[3]), pg)
    B["summary"] = summ
    return B
