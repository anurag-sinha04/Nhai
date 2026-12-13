"""Chainage helpers. NHAI chainages are written km+m, e.g. 122+790 = 122790 m."""
import re

CH_RE = re.compile(r"(\d{1,3})\s*\+\s*(\d{3})(?:\.(\d+))?")


def parse(s) -> float:
    m = CH_RE.search(str(s))
    if not m:
        raise ValueError(f"not a chainage: {s!r}")
    v = int(m.group(1)) * 1000 + int(m.group(2))
    if m.group(3):
        v += float("0." + m.group(3))
    return float(v)


def find_all(s):
    return [parse(m.group(0)) for m in CH_RE.finditer(str(s))]


def fmt(m: float) -> str:
    m = float(m)
    km = int(m // 1000)
    rest = m - km * 1000
    if abs(rest - round(rest)) < 1e-6:
        return f"{km}+{int(round(rest)):03d}"
    return f"{km}+{rest:06.2f}"


def from_number(n) -> float:
    """Cost-estimate workbooks store chainage as plain metres (e.g. 117585)."""
    return float(n)
