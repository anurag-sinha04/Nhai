"""Loads a DPR package folder, identifies each file by name pattern and exposes parsed structures."""
import hashlib, os, re, tempfile
from functools import cached_property
from .pdfdoc import PdfDoc
from .models import Evidence
from . import sniff
from .extract import tcs as tcsx, tcs_ocr, schedule_a, schedule_b, schedule_c, schedule_d, workbooks

# Patterns are matched against a NORMALISED file name: lower case, every run of non-alphanumeric
# characters (spaces, brackets, dashes, '&', underscores) replaced by a single underscore.
PATTERNS = [  # logical name, regex on normalised name, extension
    ("Schedule A", r"(?:schedule|sch)_?a(?![a-z])", "pdf"), ("Schedule B", r"(?:schedule|sch)_?b(?![a-z])", "pdf"),
    ("Schedule C", r"(?:schedule|sch)_?c(?![a-z])", "pdf"), ("Schedule D", r"(?:schedule|sch)_?d(?![a-z])", "pdf"),
    ("TCS Schedule", r"tcs_?schedule", "pdf"),
    ("TCS Drawings", r"^(?!.*schedule).*(?<![a-z])tcs(?![a-z])", "pdf"),
    ("Cost Estimate", r"cost_?estimate", "xlsx"), ("Curve Report", r"curve_?report", "xlsx"),
    ("Pavement Design Report", r"pavement_?design", "pdf"), ("DPR Main Report", r"draft_?dpr|dpr_?main_?report", "pdf"),
]


class Corpus:
    def __init__(self, folder, cache_dir=None, use_ocr=True, assign=None):
        roots = list(folder) if isinstance(folder, (list, tuple)) else [folder]
        self.folder = roots[0]
        self.cache_dir = cache_dir or os.path.join(tempfile.gettempdir(), "dprcheck_cache",
                                                   hashlib.md5("|".join(sorted(os.path.abspath(r) for r in roots)).encode()).hexdigest()[:10])
        self.use_ocr = use_ocr
        self.files, self.duplicates, self.unmatched, self.how = {}, {}, [], {}
        self.unmatched_names = []
        assign = {k.lower(): v for k, v in (assign or {}).items()}      # manual role per file name
        found = sorted((os.path.join(r, f) for root in roots for r, _, fs in os.walk(root) for f in fs
                        if ".dprcheck_cache" not in r), key=lambda p: (len(p), p))
        for path in found:
            f = os.path.basename(path)
            norm = re.sub(r"[^a-z0-9]+", "_", f.lower())
            matched = False
            if f.lower() in assign:                                   # the user said what this file is
                self.files.setdefault(assign[f.lower()], path); self.how.setdefault(assign[f.lower()], "manual assignment")
                continue
            for logical, rx, kind in PATTERNS:
                if f.lower().endswith("." + kind) and re.search(rx, norm):
                    # 'Road furniture' drawings are not the TCS drawings
                    if logical == "TCS Drawings" and re.search(r"furniture|plan|profile", f, re.I):
                        continue
                    matched = True
                    if logical in self.files:
                        self.duplicates.setdefault(logical, []).append(f)   # keep the first, report the rest
                    else:
                        self.files[logical] = path; self.how[logical] = "file name"
                    break
            if not matched and f.lower().endswith((".pdf", ".xlsx", ".xlsm")):
                self.unmatched.append(path)
        # second pass: identify the remaining files by their CONTENT (names may be arbitrary)
        still = []
        for path in self.unmatched:
            f = os.path.basename(path)
            if os.path.getsize(path) > 150 * 1024 * 1024:          # huge drawing files: not DPR text documents
                still.append(f); continue
            logical = sniff.identify_pdf(path) if f.lower().endswith(".pdf") else sniff.identify_xlsx(path)
            if logical and logical not in self.files:
                self.files[logical] = path; self.how[logical] = "content"
            elif logical:
                self.duplicates.setdefault(logical, []).append(f)
            else:
                still.append(f)
        self.unmatched = still
        self.unmatched_names = list(still)
        self._cache = {}

    # ---- helpers -----------------------------------------------------------------------
    def has(self, *names):
        return all(n in self.files for n in names)

    def file(self, logical):
        return os.path.basename(self.files.get(logical, ""))

    def ev(self, logical, page=None, ref="", value=""):
        return Evidence(doc=logical, file=self.file(logical), page=page, ref=ref, value=str(value))

    def pdf(self, logical, mode="-layout"):
        k = (logical, mode)
        if k not in self._cache:
            self._cache[k] = PdfDoc.load(logical, self.files[logical], mode)
        return self._cache[k]

    # ---- parsed structures -----------------------------------------------------------------
    def _memo(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    @property
    def A(self): return self._memo("A", lambda: schedule_a.parse(self.pdf("Schedule A")))
    @property
    def B(self): return self._memo("B", lambda: schedule_b.parse(self.pdf("Schedule B")))
    @property
    def C(self): return self._memo("C", lambda: schedule_c.parse(self.pdf("Schedule C")))
    @property
    def D(self): return self._memo("D", lambda: schedule_d.parse(self.pdf("Schedule D")))
    @property
    def tcs_sched(self): return self._memo("TS", lambda: tcsx.parse_schedule_rows(self.pdf("TCS Schedule")))
    @property
    def tcs_b(self): return self._memo("TB", lambda: tcsx.parse_sched_b_tcs(self.pdf("Schedule B")))
    @property
    def drawings(self): return self._memo("DR", lambda: tcsx.parse_drawings(self.pdf("TCS Drawings", "-raw")))
    @property
    def cost(self): return self._memo("COST", lambda: workbooks.load_cost(self.files["Cost Estimate"]))
    @property
    def hcr(self): return self._memo("HCR", lambda: workbooks.load_curves(self.files["Curve Report"]))

    @property
    def drawing_ocr(self):
        def run():
            if not self.use_ocr:
                return {}
            pages = [d["page"] for d in self.drawings]
            return tcs_ocr.ocr_all(self.files["TCS Drawings"], pages,
                                   os.path.join(self.cache_dir, "tcs_ocr.json"))
        return self._memo("OCR", run)

    def text_search(self, logical, pattern, flags=re.I):
        """Return [(page, snippet)] for a regex over whitespace-normalised page text."""
        out = []
        for i, p in enumerate(self.pdf(logical).pages, 1):
            flat = re.sub(r"\s+", " ", p)
            for m in re.finditer(pattern, flat, flags):
                out.append((i, flat[max(0, m.start() - 40): m.end() + 60], m))
        return out
