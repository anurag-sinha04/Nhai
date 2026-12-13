"""Geometric design checks using the alignment (curve) report and Schedule D design-speed deviations."""
from ..models import Observation, CheckLog
from ..chainage import fmt
from .registry import rule

E_MAX, F = 0.07, 0.15   # IRC:38 / IRC:SP:73 basis for plain and rolling terrain (to be confirmed by the reviewing officer)


def _merge(iv):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _inter(x, y):
    return sum(max(0, min(b, q) - max(a, p)) for a, b in x for p, q in y)


@rule("GEO-01", "Design-speed sections: Schedule D deviation table vs alignment report", needs=["Schedule D", "Curve Report"])
def speed_sections(c, log, out):
    h80 = _merge([(h["start"], h["end"]) for h in c.hcr if h["kmph"] == 80 and h["start"] is not None])
    d80 = _merge([(r["frm"], r["to"]) for r in c.D["speed"]])
    len_h, len_d = sum(b - a for a, b in h80), sum(b - a for a, b in d80)
    ov = _inter(h80, d80)
    only_h = [(a, b) for a, b in h80 if _inter([[a, b]], d80) < 0.5 * (b - a)]
    only_d = [(a, b, _inter([[a, b]], h80) / (b - a)) for a, b in d80 if _inter([[a, b]], h80) < 0.6 * (b - a)]
    log.append(CheckLog("GEO-01", "80 km/h stretches in alignment report fall inside Schedule D Annex-II", len(h80), len(h80) - len(only_h)))
    if only_h:
        txt = "; ".join(f"{fmt(a)}-{fmt(b)} ({b-a:,.0f} m)" for a, b in only_h)
        out.append(Observation("GEO-01", "Design-speed stretches in the alignment report are missing from Schedule D", "Major", "Cross-document",
            f"The alignment report (sheet HCR) assigns 80 km/h to {len(h80)} stretches totalling {len_h:,.0f} m; Schedule D Annex-II lists {len(d80)} stretches totalling {len_d:,.0f} m. "
            f"Only {ov:,.0f} m is common. Stretches designed for 80 km/h in the report but not (or only partly) in Schedule D: {txt}. " +
            (f"Conversely, Schedule D stretches that the report mostly shows at 100 km/h: " + "; ".join(f"{fmt(a)}-{fmt(b)} (only {p:.0%} at 80 km/h)" for a, b, p in only_d) + "." if only_d else ""),
            [c.ev("Schedule D", c.D["speed"][0]["page"], "Annex-II design-speed table", f"{len_d:,.0f} m at 80 km/h")] +
            [c.ev("Curve Report", None, f"Sheet 'HCR' 80 km/h rows", f"{fmt(a)}-{fmt(b)}") for a, b in only_h[:4]],
            "Schedule B para 2.2 (design speed 100 km/h except as listed in Schedule D) and Schedule D Annex-II.",
            "Reconcile the design speed adopted for geometry (HCR) with the deviation table; the deviation table is what the Concessionaire is bound to. Re-verify sight distance and curve checks for the affected stretches."))
    tot = 172900 - 116670
    out.append(Observation("GEO-01", "Reduced design speed applies to a large share of the project, not 'a few sections'", "Advisory", "Consistency",
        f"Schedule D para 2(i) says design speed is restricted to 80 km/h 'in few sections', whereas Annex-II restricts {len_d:,.0f} m, i.e. {len_d/tot:.0%} of the {tot/1000:.2f} km project, and Schedule B para 2.2 describes 100 km/h as the design speed.",
        [c.ev("Schedule D", c.D["speed"][0]["page"], "Para 2(i) vs Annex-II", f"{len_d:,.0f} m of {tot:,.0f} m")],
        "Schedule D deviation from the Manual must be justified and clearly stated.", "Reword para 2(i) / justify the extent of the deviation.", "Medium"))


@rule("GEO-02", "Horizontal curves: minimum radius and superelevation for the adopted design speed", needs=["Curve Report"])
def curves(c, log, out):
    bad_r, bad_e = [], []
    cur = [h for h in c.hcr if h["radius"] and h["kmph"]]
    for h in cur:
        v = h["kmph"]
        rmin = v * v / (127 * (E_MAX + F))
        if h["radius"] < rmin - 0.5:
            bad_r.append((h, rmin))
        if h["e"] is not None and h["e"] > E_MAX * 100 + 1e-6:
            bad_e.append(h)
    log.append(CheckLog("GEO-02", "Curve radius >= minimum radius for design speed (R = V^2 / 127(e+f), e=7%, f=0.15)", len(cur), len(cur) - len(bad_r)))
    log.append(CheckLog("GEO-02", "Superelevation <= 7%", len(cur), len(cur) - len(bad_e)))
    for h, rmin in bad_r:
        out.append(Observation("GEO-02", f"Curve at {fmt(h['start'])} is tighter than the minimum radius for {h['kmph']} km/h", "Major", "Geometric design",
            f"Radius {h['radius']:.0f} m at design speed {h['kmph']} km/h; minimum by R = V^2/127(e+f) is {rmin:.0f} m.",
            [c.ev("Curve Report", None, f"Sheet 'HCR' row {h['row']}", f"R={h['radius']:.0f} m, {h['kmph']} km/h")],
            "IRC:38 / IRC:SP:73 (minimum radius of horizontal curve for design speed) - clause to be confirmed by the reviewing officer.",
            "Increase the radius or lower the design speed (and record in Schedule D)."))
    for h in bad_e:
        out.append(Observation("GEO-02", f"Superelevation above 7% at {fmt(h['start'])}", "Major", "Geometric design",
            f"Superelevation {h['e']}% exceeds the 7% limit for plain/rolling terrain.", [c.ev("Curve Report", None, f"Sheet 'HCR' row {h['row']}", f"e={h['e']}%")],
            "IRC:73 / IRC:SP:73 maximum superelevation.", "Revise superelevation."))
