#!/usr/bin/env python3
"""Command-line entry point:  python run_validation.py <folder with DPR files> [-o output_dir] [--no-ocr]"""
import argparse, collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dprcheck.pipeline import run

ap = argparse.ArgumentParser(description="NHAI DPR Review Assistant - cross-document validation")
ap.add_argument("inputs", nargs="+", help="folders, zip files (nested zips allowed) or individual files making up the DPR package")
ap.add_argument("-o", "--out", default="output", help="output folder (default: ./output)")
ap.add_argument("--no-ocr", action="store_true", help="skip OCR of drawing tables (faster)")
ap.add_argument("--assign", action="append", default=[], metavar='"file name=Role"', help='manually tell the tool what a file is, e.g. --assign "Doc_07.pdf=Schedule B" (roles: Schedule A-D, TCS Schedule, TCS Drawings, Cost Estimate, Curve Report, Pavement Design Report, DPR Main Report)')
a = ap.parse_args()
obs, log, errors, skipped, meta = run(a.inputs, a.out, use_ocr=not a.no_ocr, assign=dict(x.rsplit('=', 1) for x in a.assign))
c = collections.Counter(o.severity for o in obs)
print(f"{len(obs)} observations  " + "  ".join(f"{k}:{c.get(k,0)}" for k in ("Critical", "Major", "Minor", "Advisory")))
print(f"{len(log)} checks run, {sum(1 for l in log if not l.failed)} passed")
for e in errors: print("RULE FAILED:", e[0], e[1])
for s in skipped: print("SKIPPED:", *s)
print("Reports written to", os.path.abspath(a.out))
