"""Seeded-error recall test. Needs the NHAI sample package; skipped when it is not available.
Set DPR_SAMPLE_DIR to the folder holding the sample files."""
import os, sys, copy, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dprcheck.corpus import Corpus
from dprcheck.rules import run_all

SAMPLE = os.environ.get("DPR_SAMPLE_DIR", "/mnt/user-data/uploads")
pytestmark = pytest.mark.skipif(not os.path.isdir(SAMPLE), reason="sample DPR package not available")


def _run(mut):
    c = Corpus(SAMPLE, use_ocr=False)
    base_obs, _, _, _ = run_all(c, only={r for r in mut["rules"]})
    base = {(o.rule_id, o.finding) for o in base_obs}
    mut["apply"](c)
    obs, _, _, _ = run_all(c, only=set(mut["rules"]))
    return {(o.rule_id, o.finding) for o in obs} - base


MUTATIONS = {
    "TCS row length altered": dict(rules=["ARITH-02"], apply=lambda c: c.tcs_sched[10].__setitem__("length", c.tcs_sched[10]["length"] + 10)),
    "TCS number changed in schedule": dict(rules=["TCS-01"], apply=lambda c: c.tcs_sched[20].__setitem__("tcs", "TCS-2")),
    "Schedule D total altered": dict(rules=["ARITH-01"], apply=lambda c: c.D.__setitem__("speed_total", (c.D["speed_total"][0] + 100, c.D["speed_total"][1]))),
    "Estimate TCS length altered": dict(rules=["TCS-03"], apply=lambda c: c.cost["lane_config"][2].__setitem__("total_length", c.cost["lane_config"][2]["total_length"] + 50)),
    "Culvert added to estimate only": dict(rules=["STR-03"], apply=lambda c: c.cost["culverts"].append(dict(sheet="Culvert", row=999, ch=150000.0, kind="Box Culvert", n=1.0, span=3.0, proposal="New Construction"))),
    "Structure chainage shifted in Schedule B": dict(rules=["STR-01"], apply=lambda c: c.B["vup"][0].__setitem__("ch", c.B["vup"][0]["ch"] + 40)),
    "Bridge width changed in estimate": dict(rules=["STR-02"], apply=lambda c: c.cost["major_bridges"][4].__setitem__("width", 18.0)),
    "Gap introduced in TCS schedule": dict(rules=["ARITH-03"], apply=lambda c: c.tcs_sched.pop(30)),
}


@pytest.mark.parametrize("name", list(MUTATIONS))
def test_detected(name):
    assert _run(MUTATIONS[name]), f"seeded error not detected: {name}"


def test_wrong_documents_produce_no_false_findings(tmp_path):
    """A pavement report renamed 'Schedule_A' and a corrupt 'Schedule_B' must be reported as
    'layout not recognised' - never as discrepancies."""
    import shutil
    from dprcheck.pipeline import run
    shutil.copy(os.path.join(SAMPLE, "NH_753B_-_Pavement_Design_Report.pdf"), tmp_path / "Schedule_A_wrong.pdf")
    (tmp_path / "Schedule_B_corrupt.pdf").write_text("junk")
    obs, log, errors, skipped, meta = run(str(tmp_path), str(tmp_path / "out"), use_ocr=False)
    assert not obs and not errors
    assert meta["_health"]["A.landuse"]["status"] == "NOT RECOGNISED"


def test_arbitrary_file_names_are_identified_by_content(tmp_path):
    """Same package, but every file renamed to something meaningless -> identical findings."""
    import shutil
    from dprcheck.pipeline import run
    keep = ["Schedule_A", "Schedule_B", "Schedule_C", "Schedule_D", "TCS_Schedule", "NH_753B_TCS_-", "Cost_Estimate",
            "Curve_Report", "Pavement_Design", "Draft_DPR"]
    i = 0
    for f in sorted(os.listdir(SAMPLE)):
        if any(k in f for k in keep):
            i += 1
            shutil.copy(os.path.join(SAMPLE, f), tmp_path / f"doc_{i:02d}{os.path.splitext(f)[1]}")
    obs, log, errors, skipped, meta = run(str(tmp_path), str(tmp_path / "out"), use_ocr=False)
    assert "Documents not found" in meta and meta["Documents not found"] == "none", meta["Documents not found"]
    assert len(obs) >= 38 and not errors


def test_tricky_names_and_manual_assignment(tmp_path):
    """Names that tell nothing / misleading names; content decides. One file is assigned manually."""
    import shutil
    from dprcheck.corpus import Corpus
    m = {"Schedule_A__NH-753B_.pdf": "Final v3 (1).pdf", "Schedule_B__NH-753B_.pdf": "scope work copy.pdf",
         "Schedule_C__NH-753B_.pdf": "Annexure 5.pdf", "Schedule_D__NH-753B_.pdf": "SCH-D-signed.pdf",
         "TCS_Schedule_NH-753B__02-09-2026_.pdf": "list.pdf", "NH_753B_TCS_-02-09-2026.pdf": "drawings.pdf",
         "Curve_Reports_NH-753B.xlsx": "alignment.xlsx", "NH_753B_-_Pavement_Design_Report.pdf": "report 2.pdf"}
    for src, dst in m.items():
        shutil.copy(os.path.join(SAMPLE, src), tmp_path / dst)
    c = Corpus(str(tmp_path), use_ocr=False)
    assert {k for k in c.files} == {"Schedule A", "Schedule B", "Schedule C", "Schedule D", "TCS Schedule", "TCS Drawings", "Curve Report", "Pavement Design Report"}
    c2 = Corpus(str(tmp_path), use_ocr=False, assign={"Annexure 5.pdf": "Schedule C", "alignment.xlsx": "Curve Report"})
    assert c2.how["Schedule C"] == "manual assignment"
