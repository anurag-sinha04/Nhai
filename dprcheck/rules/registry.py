"""Rule registry: a rule is a function (corpus, log, out) -> None that appends CheckLog / Observation items."""
import traceback
from ..models import Observation, CheckLog, Evidence  # noqa

REGISTRY = []


def rule(rule_id, title, needs=()):
    def deco(fn):
        REGISTRY.append(dict(id=rule_id, title=title, needs=tuple(needs), fn=fn))
        return fn
    return deco


def run_all(corpus, only=None):
    out, log, errors, skipped = [], [], [], []
    for r in REGISTRY:
        if only and r["id"] not in only:
            continue
        if not corpus.has(*r["needs"]):
            skipped.append((r["id"], "missing: " + ", ".join(n for n in r["needs"] if n not in corpus.files)))
            continue
        from ..health import REQUIRES, compute
        need = REQUIRES.get(r["id"], [])
        if need:
            h = compute(corpus, set(need))
            dead = [f"{v['document']}: no {v['item']} recognised" for k, v in h.items() if v["count"] == 0]
            if dead:
                skipped.append((r["id"], "layout not recognised - " + "; ".join(dead)))
                continue
        try:
            r["fn"](corpus, log, out)
        except Exception as e:  # a failing rule must never take down the report
            errors.append((r["id"], f"{type(e).__name__}: {e}", traceback.format_exc(limit=3)))
    order = {"Critical": 0, "Major": 1, "Minor": 2, "Advisory": 3}
    out.sort(key=lambda o: (order[o.severity], o.rule_id))
    for i, o in enumerate(out, 1):
        o.obs_id = f"OBS-{i:03d}"
    return out, log, errors, skipped


def near(x, items, key="ch"):
    return min(items, key=lambda it: abs(it[key] - x)) if items else None
