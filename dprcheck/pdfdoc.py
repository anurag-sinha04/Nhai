"""PDF access with page tracking, so every extracted value can cite its page."""
import os, subprocess
from dataclasses import dataclass, field
from typing import List


@dataclass
class PdfDoc:
    logical: str          # "Schedule A"
    path: str
    pages: List[str] = field(default_factory=list)

    @property
    def file(self):
        return os.path.basename(self.path)

    @classmethod
    def load(cls, logical, path, mode="-layout"):
        out = subprocess.run(["pdftotext", mode, path, "-"], capture_output=True, text=True).stdout
        pages = out.split("\f")
        if pages and not pages[-1].strip():
            pages = pages[:-1]
        return cls(logical, path, pages)

    def lines(self):
        """Yield (page_no, line) over the whole document."""
        for i, p in enumerate(self.pages, 1):
            for ln in p.splitlines():
                yield i, ln

    def find_pages(self, needle):
        return [i for i, p in enumerate(self.pages, 1) if needle.lower() in p.lower()]
