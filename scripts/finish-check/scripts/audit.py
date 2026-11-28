"""Claim auditor: checks a written document against its sources, so test runs are scored on what was invented.
  python -I audit.py <output.pdf|.docx|.md> <main_source.pdf> [other_source.pdf ...] [--json]
Reports numbers that appear in no source, Section/Table/Figure citations that don't exist in the main source, and
numbers cited to a section of the main source that aren't in that section (e.g. a result cited to a section that does not hold it)."""
import json, os, re, subprocess, sys, zipfile

PROJECT = os.environ.get("LAB_SCRIPTS_DIR", os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))   # shortcut: fixed path to assistant_tools.py for its table OCR
MAJOR = re.compile(r"^([IVX]{1,5})\.[ \t]+([A-Z][A-Z \-]{2,40})[ \t]*$", re.M)
MINOR = re.compile(r"^([A-H])\.[ \t]+([A-Z][^\n]{2,60})$", re.M)
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
NUM = re.compile(r"(?<![\w.])(?<![A-Za-z]-)(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w.]*\d)")
CITE_SEC = re.compile(r"(?:Section|Sec\.|§)\s*([IVX]{1,5})(?:\s*[-.]?\s*([A-H])\b)?")
CITE_TAB = re.compile(r"\b(Table|TABLE|Fig\.|Figure|Fig)\s*([IVX]{1,5}|\d{1,2})\b")


def text_of(path):
    if path.lower().endswith(".pdf"):
        text = subprocess.run(["pdftotext", path, "-"], capture_output=True).stdout.decode("utf-8", "replace").replace("\r", "")
        try:   # tables with no text layer, OCR'd exactly as read_document shows them to the model
            sys.path.insert(0, PROJECT)
            import assistant_tools
            text += "\n" + "\n".join(t for ts in assistant_tools.table_ocr(path).values() for t in ts)
        except Exception:
            pass
        return text
    if path.lower().endswith(".docx"):
        xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8", "replace")
        return re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml))
    return open(path, encoding="utf-8", errors="replace").read()


def norm(n):
    n = n.replace(",", "")
    return re.sub(r"\.0+$", "", n) if "." in n else n   # "1.0 V" is the paper's "1 V"


def found(n, pool):
    """n is in pool, or is a rounding of a pool number ("~35 frames/s" for 34.7)."""
    return n in pool or ("." not in n and any("." in p and round(float(p)) == int(n) for p in pool))


def sections(text):
    """(start, end, 'VI.A') spans of the main source, from reading-order text."""
    marks = [(m.start(), m.group(1), None) for m in MAJOR.finditer(text)]
    # shortcut: minor headings found by pattern only; a body line like "A. Foo" could be misread, fine for IEEE papers
    marks += [(m.start(), None, m.group(1)) for m in MINOR.finditer(text)]
    marks.sort()
    spans, major = [], None
    for i, (pos, maj, minr) in enumerate(marks):
        major = maj or major
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        if major:
            spans.append((pos, end, major + ("." + minr if minr and not maj else "")))
    return spans


def worth_checking(n, after):
    """Small bare integers are list numbers, page counts and the like."""
    v = float(norm(n))
    return "." in n or v > 20 or re.match(r"\s*(%|×|x\b|mW|W\b|MHz|GHz|kB|KB|MB|fps|frames|GOPS|TOPS|bits?|nm|mm)", after)


def audit(out_path, sources, computed=frozenset()):
    """computed: numbers printed by the session's own calculations; a number there is not counted as invented."""
    out = text_of(out_path)
    if out_path.lower().endswith(".pdf"):   # pdftotext wraps lines mid-sentence; keep only blank-line breaks
        out = re.sub(r"(?<!\n)\n(?!\n)", " ", out)
    src = [text_of(s) for s in sources]
    # the main source is the one holding most of the output's numbers, so callers needn't know which file is the paper
    outnums = [norm(m.group(1)) for m in NUM.finditer(out)]
    order = sorted(range(len(src)), key=lambda i: -sum(n in src[i] for n in outnums))
    src, sources = [src[i] for i in order], [sources[i] for i in order]
    main = src[0]
    spans = sections(main)
    labels = {lab for _, _, lab in spans} | {lab.split(".")[0] for _, _, lab in spans}
    other = {lab for t in src[1:] for _, _, l in sections(t) for lab in (l, l.split(".")[0])}   # e.g. "[32], Section VII"
    pool = [set(norm(m.group(1)) for m in NUM.finditer(s)) for s in src]
    def sec_nums(label):
        body = "".join(main[a:b] for a, b, lab in spans if lab == label or lab.startswith(label + "."))
        return set(norm(m.group(1)) for m in NUM.finditer(body))
    report = {"numbers_checked": 0, "unsourced_numbers": [], "only_in_other_source": [], "bad_citations": [], "misplaced": []}
    for sent in re.split(r"(?<=[.!?])\s+|\n", out):
        for m in NUM.finditer(sent):
            n = m.group(1)
            if not worth_checking(n, sent[m.end():m.end() + 8]):
                continue
            report["numbers_checked"] += 1
            if found(norm(n), pool[0]) or found(norm(n), computed):
                continue
            where = [sources[i] for i in range(1, len(src)) if found(norm(n), pool[i])]
            item = {"number": n, "context": sent.strip()[:160]}
            (report["only_in_other_source"] if where else report["unsourced_numbers"]).append({**item, **({"in": where} if where else {})})
        cited = []
        for c in CITE_SEC.finditer(sent):
            label = c.group(1) + ("." + c.group(2) if c.group(2) else "")
            if label not in labels and label in other:
                report.setdefault("cites_other_source", []).append({"cited": "Section " + label, "context": sent.strip()[:160]})
                continue
            if label not in labels:
                report["bad_citations"].append({"cited": "Section " + label, "context": sent.strip()[:160]})
                continue
            cited.append(label)
        # a number may come from any place the sentence cites; a Table/Figure cite means it may come from that instead
        if cited and not CITE_TAB.search(sent):
            here = set().union(*(sec_nums(l) for l in cited))
            nums = [norm(m.group(1)) for m in NUM.finditer(sent) if worth_checking(m.group(1), sent[m.end():m.end() + 8])]
            stray = [n for n in nums if found(n, pool[0]) and not found(n, here)]
            if stray:
                report["misplaced"].append({"cited": "Section " + " / ".join(cited), "numbers_not_there": stray, "context": sent.strip()[:160]})
        for c in CITE_TAB.finditer(sent):
            # papers label these "TABLE IV" / "Fig. 6" (IEEE) or "Table 4" / "Figure 6" (CVPR, arXiv); accept either
            kind = r"(?i:table)" if c.group(1).lower().startswith("tab") else r"(?i:fig(?:ure|\.))"
            k = c.group(2)
            num = ROMAN.get(k) or (int(k) if k.isdigit() else 0)
            names = [r for r, v in ROMAN.items() if v == num] + [str(num)]
            if not any(re.search(kind + r"\s*" + nm + r"\b", main) for nm in names):
                report["bad_citations"].append({"cited": f"{c.group(1)} {k}", "context": sent.strip()[:160]})
    report["misquotes"] = misquotes(out, src, sources)
    report["unit_swaps"] = unit_swaps(out, src)
    report["energy"] = energy_constants(out, src, computed)
    report["main"] = sources[0]
    report["invented"] = (len(report["unsourced_numbers"]) + len(report["bad_citations"]) + len(report["misplaced"]) + len(report["misquotes"])
                          + len(report["unit_swaps"]) + len(report["energy"]))
    report["copied"] = copied(out, sources[1:], src[1:])   # the task brief and other sources; reusing the paper's phrasing for a fact is fine
    return report


def letters(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())   # pdftotext joins or splits hyphenated words, so compare letters only


def misquotes(out, src, names=()):
    """Quoted passages (5+ words) not in the main source (src[0]). Round 3 (2026-11-24) put a paraphrase from the task
    prompt in quotes as if it were the paper's own words. "from" names the other source that does hold the words, if one does."""
    pool = [letters(t) for t in src]
    bad = []
    for m in re.finditer(r"[\"“]([^\"”]{20,400})[\"”]", out):
        parts = [letters(p) for p in re.split(r"\.\.\.|…|\[[^\]]*\]", m.group(1)) if len(p.split()) >= 3]
        if len(m.group(1).split()) < 5 or all(p in pool[0] for p in parts):
            continue
        other = [os.path.basename(n) for n, t in zip(names[1:], pool[1:]) if all(p in t for p in parts)]
        bad.append({"quote": m.group(1)[:160], **({"from": other[0]} if other else {})})
    return bad


UNITS = {"gmacs/w": "GMACS/W", "frames/s": "frames/s", "fps": "frames/s", "mw": "mW", "mhz": "MHz", "gmacs": "GMACS",
         "kb": "kB", "v": "V", "nm": "nm", "mm": "mm"}
PAIR = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)(?:\s*(?:to|–|-|and)\s*(\d+(?:\.\d+)?))?\s*(GMACS/W|GMACS|frames/s|fps|mW|MHz|kB|KB|nm|mm|V)\b")


def unit_pairs(t):
    """(number, unit) pairs; in "45 to 122.8 GMACS/W" both numbers take the unit."""
    return {(norm(n), UNITS[m.group(3).lower()]) for m in PAIR.finditer(t) for n in m.group(1, 2) if n}


def unit_swaps(out, src):
    """A source number given another source number's unit. Round 4 (2026-11-24) wrote "efficiency from 45 to 122.8 GMACS/W":
    45 is the paper's frames/s. Checked on 16 past test documents: this was the only hit."""
    have = set().union(*(unit_pairs(t) for t in src))
    nums = {n for n, _ in have}
    return [{"number": n, "unit": u} for n, u in sorted(unit_pairs(out)) if (n, u) not in have and n in nums]


ENERGY = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)(?:\s*(?:to|–|-)\s*(\d+(?:\.\d+)?))?\s*(pJ|fJ|nJ|µJ|uJ|mJ)\b")


def energy_constants(out, src, computed=frozenset()):
    """Energy figures (pJ, fJ, nJ, mJ) that no source gives in that unit and no calculation of the session printed.
    Rounds 7-8 (2026-11-24) cited a pJ figure and an fJ figure to two sources that
    have no pJ or fJ figure at all. The bare-number check missed both: 90, 100 and 200 appear elsewhere."""
    pairs = lambda t: {(norm(n), m.group(3).replace("u", "µ")) for m in ENERGY.finditer(t) for n in m.group(1, 2) if n}
    have = set().union(*(pairs(t) for t in src))
    return [{"number": n, "unit": u} for n, u in sorted(pairs(out)) if (n, u) not in have and not found(n, computed)]


def layout_problems(pdf):
    """What a reader would see wrong on the page, from the PDF's own geometry: text past the page edge, and lines drawn
    on top of each other. Round 2 (2026-11-24) handed in one PDF of each; text extraction hid both from the model."""
    import pymupdf
    probs = []
    for pno, page in enumerate(pymupdf.open(pdf), 1):
        w, h = page.rect.width, page.rect.height
        lines = [l for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) if "".join(s["text"] for s in l["spans"]).strip()]
        off = [l for l in lines if l["bbox"][2] > w - 18 or l["bbox"][0] < 18 or l["bbox"][3] > h - 18]
        if off:
            probs.append(f"page {pno}: {len(off)} line(s) run past the page edge, e.g. "
                         f"\"{''.join(s['text'] for s in off[0]['spans'])[-60:]}\"")
        boxes = [pymupdf.Rect(b) for b in sorted(tuple(l["bbox"]) for l in lines)]
        clash = sum(1 for i, a in enumerate(boxes) for b in boxes[i + 1:i + 8]
                    if (a & b).height > 0.4 * min(a.height, b.height) and (a & b).width > 20)
        if clash:
            probs.append(f"page {pno}: {clash} pair(s) of lines are printed on top of each other")
    return probs


def words(t):
    return re.findall(r"[a-z0-9]+", t.lower())


def copied(out, sources, src, k=6):
    """Sentences that reuse a source's wording: 3+ shared 6-word runs and 15%+ of the sentence. The task prompt's
    own worked example came back nearly verbatim (2026-11-24). Quoted claims ("states", "claims") are fine."""
    grams = {}
    for name, text in zip(sources, src):
        w = words(text)
        for i in range(len(w) - k + 1):
            grams.setdefault(tuple(w[i:i + k]), os.path.basename(name))
    hits = []
    for sent in re.split(r"(?<=[.!?])\s+|\n", out):
        w = words(sent)
        if len(w) < 12 or re.search(r"\b(states?|claims?|reports? that|writes?|according to)\b|[\"“]|et al\.", sent):
            continue
        shared = [grams[tuple(w[i:i + k])] for i in range(len(w) - k + 1) if tuple(w[i:i + k]) in grams]
        if len(shared) >= 3 and len(shared) / (len(w) - k + 1) >= 0.15:
            hits.append({"from": max(set(shared), key=shared.count), "context": sent.strip()[:160]})
    return hits


def selftest():
    import os, tempfile
    d = tempfile.mkdtemp()
    src, out = os.path.join(d, "s.md"), os.path.join(d, "o.md")
    open(src, "w").write("I. INTRODUCTION\nWe run at 200 MHz.\nVI. RESULTS\nA. Benchmark\nIt reaches 34.7 frames/s and 278 mW.\nTABLE V\n")
    open(out, "w").write("Benchmark runs at 34.7 frames/s (Section VI-A). It uses 278 mW (Section VII-A).\n"
                         "The clock is 200 MHz (Section VI-A). Power is 999 mW. See Table 5 and Table 9.\n")
    r = audit(out, [src])
    assert [u["number"] for u in r["unsourced_numbers"]] == ["999"], r
    assert [b["cited"] for b in r["bad_citations"]] == ["Section VII.A", "Table 9"], r
    assert r["misplaced"] and r["misplaced"][0]["numbers_not_there"] == ["200"], r
    open(src, "a").write("Table 4: Results.\nFigure 6: Ablation.\n")   # non-IEEE label style
    open(out, "w").write("See Table 4 and Figure 6(a), but not Figure 7.\n")
    assert [b["cited"] for b in audit(out, [src])["bad_citations"]] == ["Figure 7"]
    assert unit_swaps("It runs from 45 to 122.8 GMACS/W at 278 mW.", ["45 frames/s and 122.8 GMACS/W at 278 mW"]) == [{"number": "45", "unit": "GMACS/W"}]
    assert energy_constants("Memory ~100-200 fJ/bit, 90 pJ/access, 8.0 mJ per frame, 5 pJ per MAC.", ["5 pJ per MAC; 200 accesses"], {"8"}) == \
        [{"number": "100", "unit": "fJ"}, {"number": "200", "unit": "fJ"}, {"number": "90", "unit": "pJ"}]
    q = misquotes('It says "It reaches 34.7 frames/s and 278 mW." and "It reaches 40 frames/s and 278 mW."', [open(src).read()])
    assert [x["quote"] for x in q] == ["It reaches 40 frames/s and 278 mW."], q
    print("selftest ok")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--selftest" in sys.argv:
        selftest()
    else:
        r = audit(args[0], args[1:])
        print(json.dumps(r, indent=1) if "--json" in sys.argv else
              f"checked {r['numbers_checked']} numbers: {len(r['unsourced_numbers'])} in no source, "
              f"{len(r['only_in_other_source'])} only in a companion source, {len(r['bad_citations'])} citations that don't exist, "
              f"{len(r['misplaced'])} cited to the wrong section\n" + json.dumps({k: r[k] for k in ('unsourced_numbers', 'bad_citations', 'misplaced')}, indent=1))
