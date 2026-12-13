"""Core data model: every finding is an Observation that carries its evidence."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import List, Optional

SEVERITIES = ["Critical", "Major", "Minor", "Advisory"]
SEVERITY_MEANING = {
    "Critical": "Must be fixed before the DPR can be approved.",
    "Major": "Likely to cause a real problem or change quantities/cost. Should be fixed.",
    "Minor": "A small mistake that is easy to correct.",
    "Advisory": "Not necessarily an error - ask the consultant to clarify.",
}
REVIEW_FLAG = "MACHINE-GENERATED - FOR OFFICER REVIEW"


@dataclass
class Evidence:
    doc: str                    # logical document name, e.g. "Schedule D"
    file: str = ""              # file name on disk
    page: Optional[int] = None  # 1-based physical page / or None for spreadsheets
    ref: str = ""               # table / sheet / row / drawing reference
    value: str = ""             # value extracted from the document

    def short(self) -> str:
        loc = f"p.{self.page}" if self.page else ""
        return " | ".join(x for x in [self.doc, loc, self.ref, self.value] if x)


@dataclass
class Observation:
    rule_id: str
    title: str
    severity: str
    category: str
    finding: str
    evidence: List[Evidence] = field(default_factory=list)
    requirement: str = ""       # code clause / contract requirement relied upon
    action: str = ""            # suggested compliance action
    confidence: str = "High"    # High = deterministic arithmetic/exact match, Medium = heuristic
    obs_id: str = ""
    flag: str = REVIEW_FLAG
    # plain-language layer (filled by dprcheck.plain.explain)
    headline: str = ""          # one simple sentence: what is wrong
    where: List[str] = field(default_factory=list)   # exactly where to look
    why: str = ""               # why it matters
    check: str = ""             # how to verify it yourself, step by step
    meaning: str = ""           # what the severity means

    def to_dict(self):
        d = asdict(self)
        return d


@dataclass
class CheckLog:
    """Transparency record: what was checked and how many items passed."""
    rule_id: str
    description: str
    checked: int
    passed: int

    @property
    def failed(self):
        return self.checked - self.passed
