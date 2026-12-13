import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dprcheck import chainage
from dprcheck.narrator import is_grounded
from dprcheck.models import Observation, Evidence


def test_chainage_roundtrip():
    assert chainage.parse("122+790") == 122790
    assert chainage.fmt(116670) == "116+670"
    assert chainage.find_all("from 116+670 to 117+240") == [116670, 117240]


def test_narrator_grounding_rejects_new_numbers():
    o = Observation("X", "t", "Minor", "c", "Total is 24,760 m but rows add up to 24,756 m.", [Evidence("Schedule D", page=11)])
    assert is_grounded(o, "The stated total of 24,760 m differs from the 24,756 m sum.")
    assert not is_grounded(o, "The stated total of 24,760 m differs from the 24,800 m sum.")


def test_ingest_nested_zip_and_zip_slip(tmp_path):
    import zipfile
    from dprcheck.ingest import prepare
    inner = tmp_path / "inner.zip"
    with zipfile.ZipFile(inner, "w") as z:
        z.writestr("Schedule_A_test.pdf", b"%PDF")
    outer = tmp_path / "outer.zip"
    with zipfile.ZipFile(outer, "w") as z:
        z.write(inner, "deep/inner.zip")
        z.writestr("../evil.pdf", b"x")
    roots, rep = prepare([str(outer)], str(tmp_path / "work"))
    assert rep["files"] == 1 and rep["skipped"]
    assert not (tmp_path / "evil.pdf").exists()


def test_windows_style_file_names_are_recognised(tmp_path):
    """Real downloads have spaces, brackets and '&' in names (not underscores)."""
    from dprcheck.corpus import Corpus
    names = {"Technical Schedules (PDF Files)": ["Schedule A (NH-753B).pdf", "Schedule B (NH-753B).pdf", "Schedule C (NH-753B).pdf",
                                                 "Schedule D (NH-753B).pdf", "TCS Schedule NH-753B (02-09-2026).pdf"],
             "Typical Cross Sections": ["NH 753B TCS -02-09-2026.pdf"],
             "Reports": ["Cost Estimate - Road works (R4) 15-09-2026.xlsx", "Curve Reports NH-753B.xlsx",
                         "NH 753B - Pavement Design Report.pdf", "NH 753B Draft DPR (Main Report)-R1.pdf"],
             "Plan & Profile & Alignment Data": ["NH 753B - Plan & Profile.pdf", "Netrang Road Furniture Drawing.pdf"]}
    for d, fs in names.items():
        (tmp_path / d).mkdir()
        for f in fs:
            (tmp_path / d / f).write_bytes(b"x")
    c = Corpus(str(tmp_path), use_ocr=False)
    assert set(c.files) == {"Schedule A", "Schedule B", "Schedule C", "Schedule D", "TCS Schedule", "TCS Drawings",
                            "Cost Estimate", "Curve Report", "Pavement Design Report", "DPR Main Report"}
    assert "NH 753B - Plan & Profile.pdf" in c.unmatched


def test_plain_language_layer_covers_every_rule():
    import dprcheck.rules as R
    from dprcheck.plain import RULES
    ids = {r["id"] for r in R.REGISTRY}
    assert ids <= set(RULES), ids - set(RULES)
    for head, why, check in RULES.values():
        assert head and why and check
