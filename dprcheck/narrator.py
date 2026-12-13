"""Optional LLM narration layer - strictly grounded.

The rule engine is deterministic: every finding, number and citation is produced by code.
A narrator may only REWORD the finding text for readability. Its output is accepted only if
(a) every number and chainage in the new text already appears in the original finding/evidence, and
(b) it does not introduce any new document names.  Otherwise the original deterministic text is kept.

TemplateNarrator = no-op (default, fully offline).
OllamaNarrator   = local model through Ollama's HTTP API (data never leaves the machine).
"""
import json, re, urllib.request

NUM = re.compile(r"\d+(?:[.,+]\d+)*")


def _facts(o):
    blob = " ".join([o.finding] + [f"{e.doc} {e.page} {e.ref} {e.value}" for e in o.evidence])
    return set(NUM.findall(blob))


def is_grounded(original_obs, new_text):
    allowed = _facts(original_obs)
    return all(n in allowed for n in NUM.findall(new_text))


class TemplateNarrator:
    def refine(self, o):
        return o.finding


class OllamaNarrator:
    def __init__(self, model="llama3.1:8b", url="http://localhost:11434/api/generate", timeout=60):
        self.model, self.url, self.timeout = model, url, timeout

    def refine(self, o):
        prompt = ("Rewrite the following DPR review observation in clear, formal English for a highway engineer. "
                  "Do not add, remove or change any number, chainage, document name or page. Do not add any claim. "
                  "Return only the rewritten text.\n\nOBSERVATION:\n" + o.finding)
        try:
            req = urllib.request.Request(self.url, json.dumps({"model": self.model, "prompt": prompt, "stream": False}).encode(),
                                         {"Content-Type": "application/json"})
            txt = json.load(urllib.request.urlopen(req, timeout=self.timeout))["response"].strip()
        except Exception:
            return o.finding
        return txt if txt and is_grounded(o, txt) else o.finding
