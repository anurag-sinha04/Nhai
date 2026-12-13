"""Accepts whatever the user hands over - files, folders, zip files, zips inside zips.

* Folders are read IN PLACE (nothing is copied), so a folder with gigabytes of drawings is not duplicated.
* Zip files (also those found inside folders, and zips inside zips) are unpacked to a temporary folder,
  extracting only the types the tool can use and skipping oversize members.
* Protected against zip-slip (paths escaping the target) and zip bombs (total-size cap).
"""
import os, shutil, tempfile, zipfile

MAX_TOTAL = 3 * 1024 ** 3        # at most 3 GB written to disk per run
MAX_MEMBER = 300 * 1024 ** 2     # a single file larger than this is a drawing set, not a DPR document - skipped
MAX_DEPTH = 4                    # zip inside zip inside zip ...
USEFUL = (".pdf", ".xlsx", ".xlsm", ".zip")


def _extract(zpath, dest, state, depth):
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            name = info.filename
            target = os.path.realpath(os.path.join(dest, name))
            if not target.startswith(os.path.realpath(dest) + os.sep):          # zip-slip
                state["skipped"].append((name, "unsafe path")); continue
            if not name.lower().endswith(USEFUL):
                state["ignored"] += 1; continue                                  # dwg, kmz, images ... not used
            if info.file_size > MAX_MEMBER and not name.lower().endswith(".zip"):
                state["skipped"].append((name, f"larger than {MAX_MEMBER // 2**20} MB")); continue
            state["bytes"] += info.file_size
            if state["bytes"] > MAX_TOTAL:
                raise ValueError("archive too large (possible zip bomb)")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            if target.lower().endswith(".zip") and depth < MAX_DEPTH:
                state["zips"] += 1
                _extract(target, target[:-4] + "_unzipped", state, depth + 1)


def prepare(inputs, workdir=None):
    """inputs: list of files / folders / zips.  Returns (roots, report); roots = list of folders to scan."""
    work = workdir or tempfile.mkdtemp(prefix="dprcheck_in_")
    os.makedirs(work, exist_ok=True)
    state = {"bytes": 0, "skipped": [], "zips": 0, "ignored": 0}
    roots = [work]
    for p in inputs:
        if os.path.isdir(p):
            roots.append(os.path.abspath(p))                                      # in place, no copy
            for r, _, fs in os.walk(p):
                for f in fs:
                    if f.lower().endswith(".zip"):                                # zips lying inside the folder
                        state["zips"] += 1
                        zp = os.path.join(r, f)
                        _extract(zp, os.path.join(work, "_".join(os.path.relpath(zp, p).replace(os.sep, "_").split())[:-4]), state, 1)
        elif p.lower().endswith(".zip"):
            state["zips"] += 1
            _extract(p, os.path.join(work, os.path.basename(p)[:-4]), state, 1)
        else:
            shutil.copy2(p, work)
    n = sum(1 for root in roots for r, _, fs in os.walk(root) for f in fs if f.lower().endswith((".pdf", ".xlsx", ".xlsm")))
    return roots, dict(files=n, zips=state["zips"], skipped=state["skipped"], ignored=state["ignored"], mb=round(state["bytes"] / 1e6))
