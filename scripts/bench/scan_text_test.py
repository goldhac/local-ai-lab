r"""Variation test for scan_text.py (the replace_text chat tool), 2026-11-27.

Builds 8 kinds of page with known fonts, tilt, paper, ink, noise, blur and compression, makes 2 to 4 text swaps on
each, and checks every swap automatically:
  words   - OCR of the result reads exactly the original words with the old ones swapped for the new ones
  others  - not one pixel changed inside any other word's box
  font    - the font it picked (information: a close lookalike can still pass the checks above)
It also saves a before/after strip of every swap for looking at by eye.

  python -I bench\scan_text_test.py [out folder]      (default bench\scan-text-test-2026-11-27)
"""
import collections, io, json, os, random, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import scan_text as st

F = os.environ.get("LAB_FONT_DIR", r"C:\Windows\Fonts")
# name: page settings, lines as (font, size, text), and swaps as (old, new, occurrence or None)
PAGES = {
    "1-typewriter": dict(paper=(236,) * 3, ink=(30,) * 3, tilt=0.8, noise="speckle", blur=0.7, jpeg=None,
                         lines=[("cour.ttf", 34, t) for t in ["ACME SUPPLY CO.", "Invoice No. 48213", "Date: 12 March 2025",
                                "Bill to: Jordan Ellis", "Steel brackets   40   $312.00", "Total due: $398.40"]],
                         swaps=[("Date: 12 March 2025", "Date: 4 June 2026", None), ("Jordan Ellis", "Maria Gonzalez", None),
                                ("$312.00", "$298.50", None), ("40", "36", None)]),
    "2-arial-letter-jpeg": dict(paper=(250,) * 3, ink=(20,) * 3, tilt=0.0, noise="gauss", blur=0.5, jpeg=75,
                                lines=[("arial.ttf", 28, t) for t in ["Dear Mr. Thompson,", "Thank you for your order of 14 October.",
                                       "Your reference number is QX-7781.", "We will ship it within five working days.",
                                       "Kind regards, Sarah Lee"]],
                                swaps=[("Thompson", "Okafor", None), ("QX-7781", "QX-9042", None), ("five", "ten", None)]),
    "3-times-photocopy": dict(paper=(228,) * 3, ink=(45,) * 3, tilt=-1.5, noise="heavy", blur=1.0, jpeg=None,
                              lines=[("times.ttf", 30, t) for t in ["MEMORANDUM", "To: All department heads", "From: Office of the Dean",
                                     "Subject: Budget review on Friday", "The meeting starts at 10:00 in Room 204."]],
                              swaps=[("Friday", "Thursday", None), ("10:00", "2:30", None), ("Room 204.", "Room 118.", None)]),
    "4-colour-calibri": dict(paper=(245, 238, 220), ink=(30, 50, 140), tilt=0.4, noise="gauss", blur=0.6, jpeg=None,
                             lines=[("calibri.ttf", 32, t) for t in ["Certificate of Attendance", "This certifies that Alex Morgan",
                                    "attended the Data Safety Workshop", "held on 3 May 2026 in Cityville."]],
                             swaps=[("Alex Morgan", "Chidi Okoro", None), ("3 May 2026", "17 May 2026", None), ("Cityville.", "Townsend.", None)]),
    "5-small-lowres-jpeg": dict(paper=(240,) * 3, ink=(40,) * 3, tilt=0.3, noise="gauss", blur=0.8, jpeg=60,
                                lines=[("verdana.ttf", 16, t) for t in ["Order summary", "Item: USB-C cable, 2 m", "Quantity: 3",
                                       "Unit price: $9.99", "Shipping: standard (5-7 days)"]],
                                swaps=[("Quantity: 3", "Quantity: 5", None), ("$9.99", "$11.49", None)]),
    "6-mixed-bold-heading": dict(paper=(248,) * 3, ink=(25,) * 3, tilt=0.0, noise="gauss", blur=0.5, jpeg=None,
                                 lines=[("arialbd.ttf", 44, "QUARTERLY REPORT"), ("georgia.ttf", 26, "Revenue grew by 12 percent this quarter."),
                                        ("georgia.ttf", 26, "Costs fell in every region but the north."),
                                        ("georgia.ttf", 26, "Prepared by the finance team.")],
                                 swaps=[("QUARTERLY REPORT", "ANNUAL REPORT", None), ("12 percent", "9 percent", None),
                                        ("north.", "south.", None)]),
    "7-screenshot": dict(paper=(255,) * 3, ink=(32,) * 3, tilt=0.0, noise=None, blur=0.0, jpeg=None,
                         lines=[("segoeui.ttf", 22, t) for t in ["Settings", "Display name: user_a", "Email notifications: On",
                                "Storage used: 3.2 GB of 15 GB", "Last sign-in: 26 Nov 2026"]],
                         swaps=[("user_a", "user_b", None), ("On", "Off", None), ("26 Nov 2026", "27 Nov 2026", None),
                                ("GB", "TB", 2)]),   # "GB" is on the page twice: the second one
    "8-unknown-font": dict(paper=(238,) * 3, ink=(35,) * 3, tilt=0.5, noise="speckle", blur=0.7, jpeg=None,
                           lines=[("GARA.TTF", 32, t) for t in ["Garamond is not in the font list", "Booking for Table 12",
                                  "Guests: four people", "Time: 7:30 pm"]],
                           swaps=[("four", "six", None), ("7:30 pm", "8:15 pm", None)]),
}


def make_page(name, p, path):
    """Draws the page and returns it saved at `path`. Every swap's old text must be on it."""
    img = Image.new("RGB", (1240, 160 + 70 * len(p["lines"]) + 200), p["paper"])
    d = ImageDraw.Draw(img)
    y = 140
    for font, size, text in p["lines"]:
        d.text((110, y), text, fill=p["ink"], font=ImageFont.truetype(os.path.join(F, font), size))
        y += int(size * 1.9)
    rnd = np.random.default_rng(len(name))
    a = np.asarray(img, np.float32)
    if p["noise"] == "speckle":
        idx = rnd.integers(0, a.shape[0] * a.shape[1], a.shape[0] * a.shape[1] // 30)
        a.reshape(-1, 3)[idx] -= rnd.integers(40, 120, (len(idx), 1))
    elif p["noise"] == "gauss":
        a += rnd.normal(0, 4, a.shape[:2])[..., None]
    elif p["noise"] == "heavy":
        a += rnd.normal(0, 9, a.shape[:2])[..., None]
        idx = rnd.integers(0, a.shape[0] * a.shape[1], a.shape[0] * a.shape[1] // 60)
        a.reshape(-1, 3)[idx] -= 90
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if p["tilt"]:
        img = img.rotate(p["tilt"], resample=Image.BICUBIC, fillcolor=p["paper"])
    if p["blur"]:
        img = img.filter(ImageFilter.GaussianBlur(p["blur"]))
    if p["jpeg"]:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=p["jpeg"])
        img = Image.open(buf).convert("RGB")
        path = os.path.splitext(path)[0] + ".jpg"
        img.save(path, quality=95)   # what the tool reads is this JPEG's pixels
    else:
        img.save(path)
    return path


def words_of(path):
    return [w for w in st.ocr_words(path)]


def check(src, out, old, new, occurrence, moved):
    """`moved` = how many following words the tool says it carried along (those may change pixels)."""
    before, after = words_of(src), words_of(out)
    hit = st.find(before, old, occurrence or 1)
    box = hit["box"]
    x, y, w, h = box
    # Words are compared on the edited row only: other rows are covered by the pixel check below, and OCR reads an
    # unchanged row differently now and then ("due:" as "due;" with identical pixels, 2026-11-27).
    band = lambda ws: [wd for wd in ws if wd[2] < y + h and wd[2] + wd[4] > y]
    old_t, new_t = hit["lead"] + old + hit["trail"], hit["lead"] + new + hit["trail"]   # punctuation the tool keeps
    expect = collections.Counter(st.norm(w[5]) for w in band(before))
    expect.subtract(collections.Counter(st.norm(t) for t in old_t.split()))
    expect.update(collections.Counter(st.norm(t) for t in new_t.split()))
    got = collections.Counter(st.norm(w[5]) for w in band(after))
    words_ok = +expect == +got
    a = np.asarray(Image.open(src).convert("RGB"), np.int16)
    b = np.asarray(Image.open(out).convert("RGB"), np.int16)
    diff = np.abs(a - b).max(axis=2) > 0
    allowed = hit["after"][:moved]
    touched = []
    for wd in before:
        _, wx, wy, ww, wh, text = wd
        inside = wx >= x - 2 and wy >= y - 6 and wx + ww <= x + w + 2 and wy + wh <= y + h + 6
        if not inside and wd not in allowed and diff[wy:wy + wh, wx:wx + ww].any():
            touched.append(text)
    missing = sorted((+expect - got).elements())
    extra = sorted((+got - expect).elements())
    return words_ok, touched, missing, extra, box


def strip(src, out, box, path):
    x, y, w, h = box
    a, b = Image.open(src).convert("RGB"), Image.open(out).convert("RGB")
    c = (max(0, x - 60), max(0, y - 40), min(a.width, x + w + 260), min(a.height, y + h + 40))
    pa, pb = a.crop(c), b.crop(c)
    s = Image.new("RGB", (pa.width, pa.height * 2 + 6), (255, 0, 0))
    s.paste(pa, (0, 0))
    s.paste(pb, (0, pa.height + 6))
    s.save(path)


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "bench", "scan-text-test-2026-11-27")
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for name, p in PAGES.items():
        src = make_page(name, p, os.path.join(out_dir, f"{name}.png"))
        truth = p["lines"][0][0]
        for i, (old, new, occ) in enumerate(p["swaps"], 1):
            out = os.path.join(out_dir, f"{name}_swap{i}.png")
            t0 = time.time()
            try:
                r = st.replace(src, old, new, out, occ)
            except Exception as e:
                rows.append(dict(page=name, old=old, new=new, error=str(e)[:300], passed=False))
                print(json.dumps(rows[-1]), flush=True)
                continue
            words_ok, touched, missing, extra, box = check(src, out, old, new, occ, r["moved"])
            line_font = next((f for f, _, t in p["lines"] if old in t), truth)
            strip(src, out, box, os.path.join(out_dir, f"{name}_swap{i}_strip.png"))
            rows.append(dict(page=name, old=old, new=new, seconds=round(time.time() - t0, 1), passed=words_ok and not touched,
                             words_ok=words_ok, other_words_touched=touched, ocr_missing=missing, ocr_extra=extra,
                             font=r["font"], true_font=line_font, size=r["size"], tilt=r["tilt"], true_tilt=p["tilt"],
                             match=r["match"], notes=r["notes"]))
            print(json.dumps(rows[-1]), flush=True)
    # negative cases: text on the page twice must not change without saying which; missing text must say what it read
    neg = {}
    for label, old in (("twice", "GB"), ("missing", "Password")):
        try:
            st.replace(os.path.join(out_dir, "7-screenshot.png"), old, "x", os.path.join(out_dir, "never.png"))
            neg[label] = "FAIL: changed the page"
        except ValueError as e:
            ok = ("appears 2 times" in str(e)) if label == "twice" else ("text reader saw" in str(e))
            neg[label] = ("pass: " if ok else "FAIL: ") + str(e).splitlines()[0][:100]
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"swaps": rows, "negative": neg}, f, indent=1)
    n = sum(r["passed"] for r in rows)
    print(f"\n{n} of {len(rows)} swaps passed; font right {sum(r.get('font') == r.get('true_font') for r in rows)} of {len(rows)}")
    print("negative cases:", json.dumps(neg))


if __name__ == "__main__":
    main()
