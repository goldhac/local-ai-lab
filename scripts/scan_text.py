r"""Replace a word or line of text in a scan, photo of a page or screenshot, with no AI drawing, so the new text lands
exactly where the old text was and nothing else on the page changes.

1. Windows OCR (win_ocr.ps1 -Boxes) finds the boxes of the words that spell the old text. OCR lines are joined into
   visual rows, and punctuation stuck to the first or last word ("Thompson,") is kept.
2. The page's tilt is measured on its longest row. The old text is rendered in each candidate Windows font, size and
   tilt; the best few by overlap are refitted against the real pixels (scan = paper + (ink - paper) * glyphs, with
   blur), and the best fit wins. Text under 6 characters takes its font family, size and tilt from the longest row.
3. If the new text is wider and would run into the next word of the same phrase, or narrower and would leave a gap,
   those following words are retyped after it, shifted. Words past a wide gap (another table column) never move.
4. The box is refilled with paper plus grain copied from the nearby paper, and the new text is drawn on the old
   baseline with the fitted ink, blur and tilt.

  python -I scan_text.py <image> "<old text>" "<new text>" [out.png] [occurrence]
Needs Pillow and numpy (both in the system Python). image_tool.py exposes it to chat as the replace_text tool.
Tested on 8 kinds of page by bench\scan_text_test.py.
"""
import json, os, string, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.environ.get("LAB_FONT_DIR", r"C:\Windows\Fonts")
# Common document fonts that ship with Windows. A scan in another font gets the closest of these (see "match" in the result).
FONTS = ["cour.ttf", "courbd.ttf", "lucon.ttf", "consola.ttf", "arial.ttf", "arialbd.ttf", "verdana.ttf", "tahoma.ttf",
         "segoeui.ttf", "segoeuib.ttf", "calibri.ttf", "calibrib.ttf", "Candara.ttf", "trebuc.ttf", "times.ttf",
         "timesbd.ttf", "georgia.ttf", "cambria.ttc"]
TWINS = [("cour.ttf", "courbd.ttf"), ("arial.ttf", "arialbd.ttf"), ("times.ttf", "timesbd.ttf"),
         ("calibri.ttf", "calibrib.ttf"), ("segoeui.ttf", "segoeuib.ttf")]
PAD = 8   # pixels of paper kept around the old text's box while matching and fitting
PUNCT = string.punctuation + "“”‘’«»"


def ocr_words(path):
    """[(row, x, y, w, h, word)] from the Windows OCR engine, sorted by row then x. OCR sometimes splits one printed
    line ("Bill to: Jordan" / "Ellis"), so lines whose heights overlap by half and that sit side by side become one row."""
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "win_ocr.ps1"),
                          os.path.abspath(path), "-Boxes"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                         stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=120).stdout
    words = []
    for row in out.splitlines():
        head, _, text = row.partition("\t")
        if text.strip() and len(head.split()) == 5:
            line, x, y, w, h = (int(v) for v in head.split())
            words.append([line, x, y, w, h, text.strip()])
    boxes = {}
    for wd in words:
        b = boxes.setdefault(wd[0], [wd[1], wd[2], wd[1] + wd[3], wd[2] + wd[4]])
        b[:] = [min(b[0], wd[1]), min(b[1], wd[2]), max(b[2], wd[1] + wd[3]), max(b[3], wd[2] + wd[4])]
    parent = {k: k for k in boxes}

    def root(k):
        while parent[k] != k:
            k = parent[k]
        return k
    for a in boxes:
        for b in boxes:
            A, B = boxes[a], boxes[b]
            overlap = min(A[3], B[3]) - max(A[1], B[1])
            side_by_side = A[2] <= B[0] or B[2] <= A[0]
            if a < b and side_by_side and overlap >= 0.5 * min(A[3] - A[1], B[3] - B[1]):
                parent[root(b)] = root(a)
    for wd in words:
        wd[0] = root(wd[0])
    words.sort(key=lambda t: (t[0], t[1]))
    return [tuple(w) for w in words]


def norm(s):
    return "".join(s.split()).lower()


def find(words, old, occurrence=None):
    """The run of consecutive words in one row that spells `old` (case and spaces ignored; punctuation stuck to the
    run's ends is allowed and reported). Returns dict(box, first, lead, trail, after, count, row_text):
    first = (x, y, text) of its first word, which anchors the text (on a tilted row the union box's top comes from the
    highest word); lead/trail = the extra punctuation; after = the words that follow in the row. With several runs,
    `occurrence` (1 = top-most) must say which; without it a ValueError lists them."""
    key, hits = norm(old), []
    for i in range(len(words)):
        acc = ""
        for j in range(i, len(words)):
            if words[j][0] != words[i][0]:
                break
            acc += norm(words[j][5])
            pos = acc.find(key)
            if pos >= 0 and all(c in PUNCT for c in acc[:pos] + acc[pos + len(key):]):
                lead, trail = acc[:pos], acc[pos + len(key):]   # punctuation stuck to the run's ends, kept as is
                ws = words[i:j + 1]
                x0, y0 = min(w[1] for w in ws), min(w[2] for w in ws)
                row = [v for v in words if v[0] == ws[0][0]]
                hits.append(dict(box=(x0, y0, max(w[1] + w[3] for w in ws) - x0, max(w[2] + w[4] for w in ws) - y0),
                                 first=(ws[0][1], ws[0][2], ws[0][5]), lead=lead, trail=trail,
                                 after=[v for v in row if v[1] > ws[-1][1]], row_text=" ".join(v[5] for v in row)))
                break
            if len(acc) > len(key) + 6:   # already longer than the key plus a little punctuation
                break
    if not hits:
        rows = {}
        for w in words:
            rows.setdefault(w[0], []).append(w[5])
        seen = "\n".join(" ".join(v) for v in rows.values()) or "(no text found)"
        raise ValueError(f"could not find {old!r} as whole words on the page. The text reader saw:\n{seen}\n"
                         "Use the words exactly as read above.")
    hits.sort(key=lambda t: (t["box"][1], t["box"][0]))   # top to bottom, then left to right
    if len(hits) > 1 and not occurrence:
        raise ValueError(f"{old!r} appears {len(hits)} times; say which with occurrence:\n" +
                         "\n".join(f"{i}: on the line \"{t['row_text']}\"" for i, t in enumerate(hits, 1)))
    k = int(occurrence or 1)
    if not 1 <= k <= len(hits):
        raise ValueError(f"occurrence must be 1 to {len(hits)}")
    return dict(hits[k - 1], count=len(hits))


def glyphs(text, font, origin, angle, size):
    """Glyph coverage 0..1 (float array, `size` = (w, h)) with the text drawn at `origin` and turned by `angle`
    degrees around that point."""
    im = Image.new("L", size, 0)
    ImageDraw.Draw(im).text(origin, text, fill=255, font=font)
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, center=origin)
    return np.asarray(im, dtype=np.float32) / 255


def ink_mask(gray, box):
    """Pixels darker than halfway between paper (the region's median) and ink (the darkest 3% inside the text's box).
    Taking the ink level from the box, not the whole region, keeps scanner speckle out of the mask (it put speckle in
    and picked the wrong font on speckled pages, 2026-11-27)."""
    x, y, w, h = box
    inside = gray[max(0, y):y + h, max(0, x):x + w]
    mask = gray < (np.median(gray) + np.percentile(inside, 3)) / 2
    # Drop specks: keep a pixel only if 7 or more of the 25 around it are ink too. Strokes keep about 10; scanner dots
    # do not. Heavy speckle (3% of pixels) made the tilt read backwards on a Courier page, 2026-11-27.
    H, W = mask.shape
    integral = np.zeros((H + 5, W + 5), np.int32)
    integral[1:, 1:] = np.pad(mask.astype(np.int32), 2).cumsum(0).cumsum(1)
    count = integral[5:, 5:] - integral[:-5, 5:] - integral[5:, :-5] + integral[:-5, :-5]
    return mask & (count >= 7)


def row_tilt(gray, box):
    """Tilt in degrees of the text in `box`: turned straight, a line of text gives the sharpest row profile."""
    x, y, w, h = box
    mask = Image.fromarray(ink_mask(gray, box).astype(np.uint8) * 255)
    cx, cy = x + w / 2, y + h / 2
    return float(max(np.arange(-3.0, 3.01, 0.25),
                     key=lambda a: (np.asarray(mask.rotate(-a, resample=Image.BILINEAR, center=(cx, cy)), np.float32).sum(1) ** 2).sum()))


def region_of(page, box, extra_w):
    # Extra room above and below: on a tilted page Windows OCR reports boxes as if the page were straightened, so a
    # box can sit several pixels off the ink (7 px above it on a page turned 0.8 degrees, 2026-11-27).
    x, y, w, h = box
    vpad = PAD + h // 2
    rx0, ry0 = max(0, x - PAD), max(0, y - vpad)
    rx1, ry1 = min(page.width, x + w + PAD + extra_w), min(page.height, y + h + vpad)
    region = np.asarray(page.crop((rx0, ry0, rx1, ry1)), dtype=np.float32)
    return region, (rx0, ry0), (x - rx0, y - ry0, w, h)


def match(gray, box, first, text, fonts, sizes, angles):
    """Best (score, font file, size, angle, origin) of each font for `text` inside `gray` (the region around the box);
    `first` = (x, y, text) of its first word, in region coordinates. `sizes` = extra sizes to try."""
    x, y, w, h = box
    fx, fy, ftext = first
    ink = ink_mask(gray, box)
    H, W = gray.shape
    reach = 4 + h // 2   # how far off the OCR box the ink may sit (see region_of)

    def shifted(a, dy, dx):
        out = np.zeros_like(a)
        out[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)] = a[max(0, -dy):H - max(0, dy), max(0, -dx):W - max(0, dx)]
        return out

    def score(fname, size, angle):
        font = ImageFont.truetype(os.path.join(FONT_DIR, fname), size)
        l, t = font.getbbox(ftext)[:2]
        origin = (fx - l, fy - t)   # puts the first word's ink on its OCR box; shifts below find the real spot
        cov = glyphs(text, font, origin, angle, (W, H)) > 0.5   # turning is about the origin, so a shift moves it exactly
        best = (-1, None)
        for dy in range(-reach, reach + 1):
            for dx in range(-4, 5):
                c = shifted(cov, dy, dx)
                inter, union = np.logical_and(c, ink).sum(), np.logical_or(c, ink).sum()
                if union and inter / union > best[0]:
                    best = (inter / union, (origin[0] + dx, origin[1] + dy))
        return best

    trials = []
    for fname in fonts:
        f = ImageFont.truetype(os.path.join(FONT_DIR, fname), 100)
        l, _, r, _ = f.getbbox(text)
        s = max(6, round(100 * w / max(1, r - l)))   # the size whose ink is as wide as the OCR box
        for size in sorted({s - 1, s, s + 1} | set(sizes)):
            for angle in angles:
                sc, origin = score(fname, size, float(angle))
                trials.append((sc, fname, size, float(angle), origin))
    # The best size and tilt of every font goes on to the pixel fit: on blurred or noisy scans bold fonts win the
    # overlap score, and a top-8 shortlist held only bold ones (Times photocopy matched Courier Bold, 2026-11-27).
    best = {}
    for t in trials:
        if t[1] not in best or t[0] > best[t[1]][0]:
            best[t[1]] = t
    return sorted(best.values(), key=lambda t: -t[0])


def fit_ink(region, near, cov):
    """(error, blur, coef): least-squares fit of pixel = paper + (ink - paper) * blurred glyphs over the `near` pixels.
    coef[0] is the paper colour, coef[0] + coef[1] the ink colour."""
    best = None
    for sigma in (0.0, 0.4, 0.7, 1.0, 1.4, 2.0):
        c = np.asarray(cov.filter(ImageFilter.GaussianBlur(sigma)) if sigma else cov, dtype=np.float32)[near] / 255
        A = np.stack([np.ones_like(c), c], 1)
        coef = np.linalg.lstsq(A, region[near], rcond=None)[0]   # one column per colour channel
        err = float(((A @ coef - region[near]) ** 2).sum())
        if best is None or err < best[0]:
            best = (err, sigma, coef)
    return best


def identify(page, box, first, text, fonts, sizes, angles, extra_w=0):
    """Font, size, tilt, position, paper, ink and blur of `text` at `box`. The working region reaches `extra_w`
    pixels past the box, for wider new text."""
    region, at, lbox = region_of(page, box, extra_w)
    gray = region.mean(axis=2)
    x, y, w, h = lbox
    size_wh = (region.shape[1], region.shape[0])
    # every candidate is judged on the same pixels: the box's columns, the region's full height (the ink may sit off the box)
    near = np.zeros(gray.shape, bool)
    near[:, max(0, x - 3):x + w + 3] = True
    # The overlap score shortlists; the font that best reproduces the actual pixels (with fitted paper, ink and blur)
    # wins. Overlap alone picked bold Courier with washed-out ink on a short "$86.40" (tested 2026-11-27).
    best = None
    for sc, fname, size, angle, origin in match(gray, lbox, (first[0] - at[0], first[1] - at[1], first[2]), text, fonts, sizes, angles):
        font = ImageFont.truetype(os.path.join(FONT_DIR, fname), size)
        cov0 = Image.fromarray((glyphs(text, font, origin, angle, size_wh) * 255).astype(np.uint8))
        err, sigma, coef = fit_ink(region, near, cov0)
        if best is None or err < best["err"]:
            best = dict(err=err, score=sc, fname=fname, size=size, angle=angle, origin=origin, font=font, sigma=sigma,
                        coef=coef, region=region, gray=gray, lbox=lbox, size_wh=size_wh, near=near, at=at, cov0=cov0)
    # where the old ink really is, with its blur halo: what gets painted over
    halo = 2 + int(np.ceil(2 * best["sigma"]))
    bb = best["cov0"].getbbox() or (x, y, x + w, y + h)
    best["oldbb"] = (bb[0] - halo, bb[1] - halo, bb[2] + halo, bb[3] + halo)
    return best


def replace(image, old, new, out, occurrence=None):
    """Writes `out` and returns what was found and done. Raises ValueError when the old text is not on the page, or is
    on it several times and `occurrence` does not say which."""
    if not old.strip():
        raise ValueError("old text must not be empty")
    words = ocr_words(image)
    hit = find(words, old, occurrence)
    page = Image.open(image).convert("RGB")
    old_t, new_t = hit["lead"] + old + hit["trail"], hit["lead"] + new + hit["trail"]
    notes = []

    # tilt and, for short text, font family and size come from the page's longest row
    rows = {}
    for wd in words:
        rows.setdefault(wd[0], []).append(wd)
    longest = max(rows.values(), key=lambda r: len(norm(" ".join(v[5] for v in r))))
    ltext = " ".join(v[5] for v in longest)
    lbox_page = (min(v[1] for v in longest), min(v[2] for v in longest),
                 max(v[1] + v[3] for v in longest) - min(v[1] for v in longest),
                 max(v[2] + v[4] for v in longest) - min(v[2] for v in longest))
    lregion, lat, llbox = region_of(page, lbox_page, 0)
    tilt = row_tilt(lregion.mean(axis=2), llbox)
    angles, fonts, sizes, family_from = (tilt - 0.25, tilt, tilt + 0.25), FONTS, (), None
    if len(norm(old_t)) < 6 and len(norm(ltext)) >= 10:
        # A few characters cannot tell fonts apart ("40" matched Cambria on a Courier page, 2026-11-27).
        # shortcut: assumes the short text is in the page's main font family; a page mixing families may need it named.
        ref = identify(page, lbox_page, (longest[0][1], longest[0][2], longest[0][5]), ltext, FONTS, (), angles)
        family_from, angles, sizes = ref["fname"], (ref["angle"],), (ref["size"] - 1, ref["size"], ref["size"] + 1)
        fonts = next((list(t) for t in TWINS if family_from in t), [family_from])
        notes.append(f"the text is short, so the font was taken from the page's longest line ({family_from})")

    x, y, w, h = hit["box"]
    m = identify(page, hit["box"], hit["first"], old_t, fonts, sizes, angles)
    # New text of another width: carry the rest of the phrase along, right so it is not typed over, or left so no gap
    # is left ("9 percent   this quarter", 2026-11-27).
    space = m["font"].getlength(" ")
    grow = m["font"].getlength(new_t) - m["font"].getlength(old_t)
    carried, edge = [], x + w
    for wd in hit["after"]:
        if wd[1] - edge > 2.5 * space:   # a wide gap: another column, left where it is
            break
        if not carried and grow >= -0.3 * space and edge + grow + 0.6 * space < wd[1]:   # -0.6 left "ten  working" (Arial)
            break   # the new text fits before the next word and leaves no visible gap
        carried.append(wd)
        edge = wd[1] + wd[3]
    if carried:
        tail = " " + " ".join(v[5] for v in carried)
        old_t, new_t = old_t + tail, new_t + tail
        x1, y1 = max(x + w, *(v[1] + v[3] for v in carried)), max(y + h, *(v[2] + v[4] for v in carried))
        y0 = min(y, *(v[2] for v in carried))
        box = (x, y0, x1 - x, y1 - y0)
        m = identify(page, box, hit["first"], old_t, [m["fname"]], (m["size"],), (m["angle"],), extra_w=int(max(0, grow)) + 10)
        notes.append(f"the new text is {'wider' if grow > 0 else 'narrower'}, so the following words "
                     f"({' '.join(v[5] for v in carried)}) were moved {'right' if grow > 0 else 'left'}")
    elif grow > 0:
        m = identify(page, hit["box"], hit["first"], old_t, [m["fname"]], (m["size"],), (m["angle"],), extra_w=int(grow) + 10)
    sc, fname, size, angle, origin, font, sigma, coef = (m[k] for k in ("score", "fname", "size", "angle", "origin", "font", "sigma", "coef"))
    region, gray, lbox, size_wh, near, (rx0, ry0) = (m[k] for k in ("region", "gray", "lbox", "size_wh", "near", "at"))
    paper, ink = coef[0], coef[0] + coef[1]

    # grain: how the nearby paper (pixels far from any ink) differs from the fitted paper colour
    ex0, ey0, ex1, ey1 = m["oldbb"]
    away = np.ones(gray.shape, bool)
    away[max(0, ey0 - 2):ey1 + 2, max(0, ex0 - 2):ex1 + 2] = False
    blank = (gray > (paper.mean() + ink.mean()) / 2 + 0.25 * (paper.mean() - ink.mean())) & away
    grain = region[blank] - paper if blank.sum() > 50 else np.zeros((1, 3), np.float32)
    rng = np.random.default_rng(len(new) * 7919 + x)

    # new text on the old baseline
    covn = Image.fromarray((glyphs(new_t, font, origin, angle, size_wh) * 255).astype(np.uint8))
    covn = np.asarray(covn.filter(ImageFilter.GaussianBlur(sigma)) if sigma else covn, dtype=np.float32) / 255
    nb = Image.fromarray((covn > 0.05).astype(np.uint8) * 255).getbbox()
    if nb:
        ex0, ey0, ex1, ey1 = min(ex0, nb[0] - 2), min(ey0, nb[1] - 2), max(ex1, nb[2] + 2), max(ey1, nb[3] + 2)
    ex0, ey0 = max(0, ex0), max(0, ey0)
    ex1, ey1 = min(size_wh[0], ex1), min(size_wh[1], ey1)
    patch = paper + grain[rng.integers(0, len(grain), (ey1 - ey0, ex1 - ex0))] + (ink - paper) * covn[ey0:ey1, ex0:ex1, None]
    region[ey0:ey1, ex0:ex1] = patch
    page.paste(Image.fromarray(np.clip(region, 0, 255).round().astype(np.uint8)), (rx0, ry0))
    page.save(out)

    nxt = [v for v in hit["after"] if v not in carried]
    if nb and nxt and rx0 + nb[2] + 2 > nxt[0][1]:
        notes.append(f"the new text runs into \"{nxt[0][5]}\" to its right; use shorter text or edit both together")
    # No "weak match" warning: the overlap score did not tell a right font from a wrong one (Courier, right, 0.54;
    # Garamond retyped in Georgia, 0.52 to 0.56; tested 2026-11-27).
    return {"path": out, "box": [int(v) for v in hit["box"]], "font": fname, "size": size, "tilt": angle,
            "match": round(float(sc), 2), "blur": sigma, "paper": [int(v) for v in np.clip(paper, 0, 255)],
            "ink": [int(v) for v in np.clip(ink, 0, 255)], "moved": len(carried), "notes": notes}


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    src, old, new = sys.argv[1:4]
    dest = sys.argv[4] if len(sys.argv) > 4 else os.path.splitext(src)[0] + "_edited.png"
    print(json.dumps(replace(src, old, new, dest, sys.argv[5] if len(sys.argv) > 5 else None), indent=1))
