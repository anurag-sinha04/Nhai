"""Extraction health: did each parser actually recognise the document layout?

A rule that depends on an empty extraction is NOT run (it would only produce false alarms such as
'declared 20 bridges, 0 listed'). Instead the report says which table was not recognised.
"""
CHECKS = {  # key: (document, description, function(corpus) -> item count)
    "tcs_sched": ("TCS Schedule", "TCS schedule rows", lambda c: len(c.tcs_sched)),
    "tcs_b": ("Schedule B", "Para 2.10 TCS table rows", lambda c: len(c.tcs_b)),
    "A.landuse": ("Schedule A", "land-use rows", lambda c: len(c.A["landuse"])),
    "A.row": ("Schedule A", "ROW rows", lambda c: len(c.A["row"])),
    "A.carriageway": ("Schedule A", "existing carriageway rows", lambda c: len(c.A["carriageway"])),
    "A.culverts": ("Schedule A", "culvert rows", lambda c: len(c.A["culverts"])),
    "A.minor_bridges": ("Schedule A", "minor-bridge rows", lambda c: len(c.A["minor_bridges"])),
    "A.counts": ("Schedule A", "structure-count lines", lambda c: len(c.A["counts"])),
    "A.junctions": ("Schedule A", "junction rows", lambda c: len(c.A["junctions"])),
    "B.vup": ("Schedule B", "VUP rows", lambda c: len(c.B["vup"])),
    "B.lvup": ("Schedule B", "LVUP rows", lambda c: len(c.B["lvup"])),
    "B.pup": ("Schedule B", "PUP rows", lambda c: len(c.B["pup"])),
    "B.junction_below_gs": ("Schedule B", "junctions below structures", lambda c: len(c.B["junction_below_gs"])),
    "B.bridge_recon": ("Schedule B", "bridge reconstruction rows", lambda c: len(c.B["bridge_recon"])),
    "B.bridge_major_new": ("Schedule B", "new major-bridge rows", lambda c: len(c.B["bridge_major_new"])),
    "B.box": ("Schedule B", "box-culvert rows", lambda c: len(c.B["box_new"]) + len(c.B["box_recon"])),
    "B.pipe_new": ("Schedule B", "pipe-culvert rows", lambda c: len(c.B["pipe_new"])),
    "B.summary": ("Schedule B", "structure summary lines", lambda c: len(c.B["summary"])),
    "B.crust": ("Schedule B", "minimum-crust lines", lambda c: len(c.B["crust_flexible"])),
    "B.service_roads": ("Schedule B", "service-road rows", lambda c: len(c.B["service_roads"])),
    "C.signs": ("Schedule C", "sign categories with totals", lambda c: sum(1 for x in c.C["sign_cats"] if x["total"] is not None)),
    "C.trees": ("Schedule C", "plantation rows", lambda c: len(c.C["trees"])),
    "C.bus": ("Schedule C", "bus-shelter rows", lambda c: len(c.C["bus_shelters"])),
    "C.km": ("Schedule C", "km/hm marker lines", lambda c: len(c.C["km"])),
    "D.speed": ("Schedule D", "design-speed rows", lambda c: len(c.D["speed"])),
    "drawings": ("TCS Drawings", "drawings identified (TCS-n caption)", lambda c: len(c.drawings)),
    "cost.bridges": ("Cost Estimate", "bridge rows", lambda c: len(c.cost["minor_bridges"]) + len(c.cost["major_bridges"])),
    "cost.culverts": ("Cost Estimate", "culvert rows", lambda c: len(c.cost["culverts"])),
    "cost.gs": ("Cost Estimate", "grade-separator rows", lambda c: len(c.cost["grade_sep"])),
    "cost.lane": ("Cost Estimate", "lane-configuration rows", lambda c: len(c.cost["lane_config"])),
    "hcr": ("Curve Report", "curve elements", lambda c: len(c.hcr)),
}
# rule id -> extraction keys it cannot work without
REQUIRES = {
    "ARITH-01": [], "ARITH-02": [], "ARITH-03": [],
    "COUNT-01": ["A.counts", "A.minor_bridges"],
    "TCS-01": ["tcs_sched", "tcs_b"], "TCS-02": ["tcs_sched", "drawings"], "TCS-03": ["tcs_sched", "cost.lane"],
    "TCS-04": ["drawings", "tcs_sched"], "TCS-05": ["B.crust", "drawings"], "TCS-06": ["tcs_sched"],
    "STR-01": ["B.vup", "B.junction_below_gs"], "STR-02": ["B.bridge_recon", "cost.bridges"],
    "STR-03": ["B.box", "B.pipe_new", "cost.culverts"], "STR-04": ["B.bridge_major_new"],
    "FAC-01": ["tcs_sched", "B.service_roads"], "FAC-02": ["C.bus"], "SIGN-01": ["C.signs"], "SIGN-02": ["C.km"],
    "SIGN-03": ["C.signs", "hcr"], "GEO-01": ["D.speed", "hcr"], "GEO-02": ["hcr"],
    "REF-03": ["A.landuse"], "REF-04": ["A.junctions"], "COST-03": ["tcs_sched"],
}


def compute(corpus, keys=None):
    out = {}
    for k, (doc, desc, fn) in CHECKS.items():
        if keys is not None and k not in keys:
            continue
        if doc not in corpus.files:
            continue
        try:
            n = fn(corpus)
        except Exception as e:  # a parser crash == not recognised
            n = 0
        out[k] = dict(document=doc, item=desc, count=n, status="OK" if n > 0 else "NOT RECOGNISED")
    return out
