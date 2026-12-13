"""OCR of the 'TCS LOCATION' tables, which are drawn as graphics (not text) inside the TCS drawings.

Reliability design: OCR output is NEVER trusted on its own. A row is accepted only if the two
chainages and the printed length are arithmetically consistent (to - from == length) and fall inside
the project chainage window. Everything else is discarded and counted as 'unreadable'.
"""
import glob, json, os, re, subprocess, tempfile
import cv2, numpy as np, pytesseract

TOK = re.compile(r"(1[1-7]\d)\s?[+4]\s?(\d{3})")


def _clean_table_image(png):
    im = cv2.imread(png, 0)
    H, W = im.shape
    crop = im[int(H * 0.675):int(H * 0.965), 0:int(W * 0.60)]
    _, bw = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (80, 1))
    vk = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 60))
    lines = cv2.add(cv2.morphologyEx(bw, cv2.MORPH_OPEN, hk), cv2.morphologyEx(bw, cv2.MORPH_OPEN, vk))
    lines = cv2.dilate(lines, np.ones((3, 3), np.uint8))
    clean = cv2.bitwise_and(bw, cv2.bitwise_not(lines))
    out = cv2.resize(255 - clean, None, fx=0.8, fy=0.8, interpolation=cv2.INTER_AREA)
    return out


def ocr_page(pdf, page, dpi=400, lo=116670, hi=172900):
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", "-png",
                        pdf, os.path.join(td, "p")], check=True)
        png = glob.glob(os.path.join(td, "p*.png"))[0]
        img = _clean_table_image(png)
    txt = pytesseract.image_to_string(
        img, config="--psm 6 -c tessedit_char_whitelist=0123456789+.ABCOTLENGHSr ")
    rows, unreadable = [], 0
    for line in txt.splitlines():
        # a text line may hold up to three side-by-side tables -> scan all (from,to,length) triples
        toks = [(m.start(), m.end(), int(m.group(1)) * 1000 + int(m.group(2))) for m in TOK.finditer(line)]
        i = 0
        while i + 1 < len(toks):
            a, b = toks[i], toks[i + 1]
            tail = line[b[1]:b[1] + 12]
            ml = re.match(r"\s?(\d{1,5})(?:\.\d+)?", tail)
            if ml and lo <= a[2] < b[2] <= hi and int(ml.group(1)) == b[2] - a[2]:
                rows.append((a[2], b[2], b[2] - a[2])); i += 2
            else:
                unreadable += 1; i += 1
    mt = re.search(r"TOTAL\s*LENGTH\s*(\d{3,6})", txt.replace(" ", ""), re.I) or \
         re.search(r"TOTALLENGTH\s*(\d{3,6})", txt)
    total = int(mt.group(1)) if mt else None
    return dict(page=page, rows=sorted(set(rows)), total=total, unreadable=unreadable)


def ocr_all(pdf, pages, cache=None):
    if cache and os.path.exists(cache):
        return {int(k): v for k, v in json.load(open(cache)).items()}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as ex:            # tesseract runs as a subprocess -> real parallelism
        res = dict(zip(pages, ex.map(lambda p: ocr_page(pdf, p), pages)))
    if cache:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        json.dump(res, open(cache, "w"))
    return res
