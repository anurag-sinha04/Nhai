# Live Demo : https://nhai-dpr.streamlit.app

# DPR Review Assistant (dprcheck)

Evidence-linked, cross-document validation of Detailed Project Reports (DPRs) for National Highway projects.
Built for the **NHAI Innovation Hackathon 8.0** problem statement *"AI-enabled automation of DPR review and validation"*.

The tool reads the contract schedules (A-D), the typical-cross-section (TCS) schedule and drawings, the cost-estimate
workbook, the alignment (curve) report and the DPR / pavement reports, extracts their tables, and runs **29 rule families**
(244 individual check items on the sample package) across them. Every observation carries its **evidence** (document, page, table row, value found), the
**requirement** relied upon, a **severity** (Critical / Major / Minor / Advisory) and a **suggested action**, and is marked
*"MACHINE-GENERATED - FOR OFFICER REVIEW"*.

> **Data-handling notice.** The sample DPR material supplied by NHAI may not be shared or published. This repository
> contains **code only**. Do not commit the sample files; `data_inbox/` is git-ignored for that reason.
> `sample_output/` contains the findings generated from the sample package (values quoted from it) - share it only
> with NHAI.

## Quick start

```bash
# system packages (Ubuntu/Debian): poppler-utils for pdftotext/pdftoppm, tesseract-ocr for drawing tables
sudo apt-get install -y poppler-utils tesseract-ocr
pip install -r requirements.txt

# 1. hand over the DPR package in any form: folders, several ZIP files, zips inside zips, or loose files
#    (zips are unpacked safely; sub-folders are searched; files are recognised by name)
# 2a. command line
python run_validation.py pkg1.zip pkg2.zip some_folder/ -o output     # --no-ocr skips drawing-table OCR
# 2b. interactive demo
streamlit run app.py
```

Outputs (in `output/`): `DPR_review_observations.xlsx` (Summary, Observations with officer-decision columns, Evidence,
Checks run), `DPR_review_report.html` (stand-alone report), `DPR_review_observations.json` (machine-readable).

## Upload limits

The web demo accepts files up to 2 GB each (`.streamlit/config.toml`, Streamlit's own default is 200 MB). Archives are
unpacked up to 3 GB in total as protection against zip bombs (`MAX_TOTAL` in `dprcheck/ingest.py`). Very large zips are
faster from the command line, where nothing is uploaded: `python run_validation.py big.zip -o output`.

## File recognition

Files are identified **by name first, then by content**: a file whose name is not recognised is opened and recognised by its
title text (e.g. 'SCHEDULE - B', 'TYPICAL CROSS SECTION') or, for workbooks, by its sheet names (Bridge / Culvert / Lane Configuration;
HCR). So renamed files such as `doc_07.pdf` still work. The report states how each document was identified.


If a file is still not recognised, assign it by hand: in the app an expander lists unrecognised files with a drop-down
per file ('Re-run with these assignments'); on the command line use `--assign "Doc_07.pdf=Schedule B"`.

(older note on names follows)


Any mix of folders and ZIP archives (nested up to 4 levels, 3 GB limit, zip-slip protected) is accepted. If the same document type appears twice, the first (shallowest path) is used and the duplicate is listed in the report. Files are recognised by name: `Schedule_A..D`, `TCS_Schedule`, `...TCS...` (drawings), `Cost_Estimate...xlsx`,
`Curve_Report...xlsx`, `Pavement_Design...`, `Draft_DPR...`. A rule whose input file is missing is skipped and reported
as such - the tool works with any subset of the package.

## Project layout

```
run_validation.py        CLI
app.py                   Streamlit officer-review UI (filter, inspect evidence, accept/reject, export)
dprcheck/
  models.py              Observation / Evidence / CheckLog (the evidence-linked data model)
  corpus.py              file discovery + lazy parsing
  extract/               one parser per document family (+ OCR of drawing tables)
  rules/                 rule library (arith, tcs_rules, structures, facilities, design, references, cost)
  report/                Excel and HTML writers
  narrator.py            optional, grounded LLM re-wording (off by default)
tests/                   unit tests + seeded-error recall test
docs/                    concept note, technical documentation
sample_output/           reports generated from the NHAI sample package
```

## Adding a rule

```python
from dprcheck.rules.registry import rule
from dprcheck.models import Observation, CheckLog

@rule("XYZ-01", "Short description", needs=["Schedule B"])
def my_rule(c, log, out):
    for r in c.B["vup"]:
        ...
        log.append(CheckLog("XYZ-01", "what was checked", checked=1, passed=1))     # always log passes too
        out.append(Observation("XYZ-01", "title", "Major", "Cross-document", "finding text",
                               [c.ev("Schedule B", page, "para 2.9.2", "value")], "requirement", "action"))
```

## Tests

```bash
pytest -q          # DPR_SAMPLE_DIR=<folder> to point the seeded-error test at the sample package
```
