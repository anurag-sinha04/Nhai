"""End-to-end run: load corpus -> run rules -> write reports."""
import json, os, time, datetime
from .corpus import Corpus
from .rules import run_all
from .report import excel, html as html_report
from . import __version__


def run(folder, outdir, use_ocr=True, cache_dir=None, narrator=None, assign=None, progress=None):
    from .ingest import prepare
    from .plain import explain
    step = progress or (lambda msg, frac: None)
    stamps = {}
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    inputs = folder if isinstance(folder, (list, tuple)) else [folder]
    step('Unpacking and finding files...', 0.05)
    roots, ing = prepare(inputs)
    stamps['unpack'] = time.time() - t0
    folder = roots
    corpus = Corpus(folder, cache_dir=cache_dir, use_ocr=use_ocr, assign=assign)
    step('Reading tables and running the checks (first run also reads drawing tables with OCR)...', 0.25)
    obs, log, errors, skipped = run_all(corpus)
    stamps['checks'] = time.time() - t0
    step('Writing reports...', 0.85)
    for o in obs:
        explain(o)
    if narrator:
        for o in obs:
            o.finding = narrator.refine(o)
    from .health import compute
    health = compute(corpus)
    meta = {"Tool": f"dprcheck {__version__}", "Run date": datetime.date.today().isoformat(),
            "Documents analysed": ", ".join(f"{k} ({corpus.file(k)}, identified by {corpus.how.get(k, 'file name')})" for k in corpus.files),
            "Input": f"{ing['files']} PDF/Excel files, {ing['zips']} zip archive(s) unpacked, {ing['ignored']} other files ignored" + (f"; skipped: " + "; ".join(f"{n} ({why})" for n, why in ing["skipped"][:5]) if ing["skipped"] else ""),
            "Duplicate documents ignored": "; ".join(f"{k}: {', '.join(v)}" for k, v in corpus.duplicates.items()) or "none",
            "Files seen but not recognised": "; ".join(corpus.unmatched[:25]) + (" ..." if len(corpus.unmatched) > 25 else "") or "none",
            "Documents not found": ", ".join(n for n, *_ in __import__("dprcheck.corpus", fromlist=["PATTERNS"]).PATTERNS if n not in corpus.files) or "none",
            "Rules skipped (documents missing)": "; ".join(f"{a}: {b}" for a, b in skipped) or "none",
            "Rules failed": "; ".join(f"{a}: {b}" for a, b, _ in errors) or "none",
            "Run time (s)": round(time.time() - t0), "Stage times (s)": ", ".join(f"{k} {v:.0f}" for k, v in stamps.items())}
    excel.write(os.path.join(outdir, "DPR_review_observations.xlsx"), obs, log, meta, health)
    open(os.path.join(outdir, "DPR_review_report.html"), "w", encoding="utf-8").write(html_report.render(obs, log, meta, health))
    json.dump({"meta": meta, "extraction_health": list(health.values()), "observations": [o.to_dict() for o in obs],
               "checks": [dict(rule=l.rule_id, description=l.description, checked=l.checked, passed=l.passed) for l in log]},
              open(os.path.join(outdir, "DPR_review_observations.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    meta["_health"] = health
    meta["_unmatched"] = list(corpus.unmatched_names)
    meta["_roles"] = [n for n, *_ in __import__("dprcheck.corpus", fromlist=["PATTERNS"]).PATTERNS]
    step('Done', 1.0)
    return obs, log, errors, skipped, meta
