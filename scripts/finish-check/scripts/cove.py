"""Claim-by-claim check of a written document against its main source, 2026-11-24.
  python -I cove.py <output.pdf|.md> <main_source.pdf> [--budget SECONDS] [--json]
Each sentence is checked in a fresh model call that sees only that sentence, its neighbours, and the passages of the
paper that best match it, never the whole draft (the factored idea of Chain-of-Verification, arXiv:2309.11495), so the
draft can't talk the checker into its own mistakes. audit.py catches wrong numbers and labels; this catches wrong
meaning ("measured" for a simulated result, the wrong reuse type).

Design measured on round-6 test documents (3 documents, 56 sentences, 4 known slips), all with the local Qwen3.6:
- one call per sentence, "is it SUPPORTED/CONTRADICTED/...", no thinking: 1 of 4 slips caught;
- same with 600 thinking tokens: 1-2 of 4, depending on passage size;
- factored CoVe proper (question -> answer without the claim -> compare): caught a different slip, 1 false alarm in 11;
- both of those together: 3 of 4 but 9 false alarms, 5-6 min a document;
- this one: "is it WRONG, only if a passage directly states something incompatible", full thinking (1024 tokens):
  3 of 4 caught, 1 false alarm, 4-4.5 min a document. On the 11 flags from the combined run it kept all 3 real ones
  and dropped all 8 false ones."""
import json, math, os, re, sys, time, urllib.request
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit

URL = os.environ.get("COVE_URL", os.environ.get("LAB_ROUTER_URL", "http://127.0.0.1:8081") + "/v1/chat/completions")   # through router.py: "active" is the chat model on the card
MODEL = os.environ.get("COVE_MODEL", "active")
THINK = int(os.environ.get("COVE_THINK", "1024"))   # thinking tokens per sentence; 600 caught fewer slips
LABEL = re.compile(r"\b(?:Fig\.?|Figure|Table|Section|Sec\.)\s*([IVX]{1,5}(?:-[A-H])?|\d{1,2})\b", re.I)
STOP = set("the a an of to in and or for on with by is are was were be been this that these those it its as at from "
           "which than not but can has have had their they such each more most also into only use used using paper "
           "authors author would should could may might does do how what why when where whether since".split())
PROMPT = """A writer wrote this sentence in a critique of a research paper:
"{claim}"
(Surrounding text: "{context}")

Passages from the paper:
{passages}

Is the sentence WRONG about the paper? Answer WRONG only if a passage directly states something incompatible with what the sentence says the paper says or did (a different kind, type, method or condition, e.g. the paper says simulated where the sentence says measured, or names a different reuse type). The writer's own judgements, suggestions, and points about what the paper leaves out are not wrong. Rounded numbers are not wrong. If the passages don't settle it, answer OK.
Write two lines:
Quote: the passage words that settle it, or "none".
Verdict: WRONG or OK."""


def words(t):
    """Content words, crudely stemmed so "reused"/"reuses" match "reuse"."""
    ws = [w for w in re.findall(r"[a-z0-9]+(?:\.\d+)?", t.lower()) if w not in STOP and len(w) > 1]
    return [re.sub(r"(?<=[a-z]{3})(?:ing|ed|es|s)$", "", w) for w in ws]


def chunks(text, size=6, stride=3):
    """The source as overlapping windows of `size` sentences: short, on one topic, and long enough to keep a
    definition list ("1) ... 2) ... 3) ...") together."""
    sents = [x for x in re.split(r"(?<!\bFig\.)(?<!\bet al\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<=[.!?])\s+|\n+", text) if len(x.split()) >= 3]
    return [" ".join(sents[i:i + size]) for i in range(0, max(len(sents) - size, 0) + 1, stride)]


def labels(t):
    """Fig./Table labels as ('F', '16') / ('T', 'III'). Sections are left out: a paper rarely names its own section
    inside it, and "Section IV.A" must not pull in "TABLE IV"."""
    return {(m.group(0)[0].upper(), m.group(1).upper()) for m in LABEL.finditer(t) if m.group(0)[0] in "FfTt"}


def rank(query, passages, idf, k=4):
    """BM25 (k1 1.2, b 0.75) on the query's words, numbers left out (audit.py checks those), plus a large bonus for a
    passage naming the same Fig./Table as the query."""
    q, want = {w for w in words(query) if not w[0].isdigit()}, labels(query)
    avg = sum(len(words(p)) for p in passages) / max(len(passages), 1)
    def score(p):
        ws = words(p)
        tf, norm = Counter(ws), 1.2 * (0.25 + 0.75 * len(ws) / avg)
        return sum(idf.get(w, 0) * tf[w] * 2.2 / (tf[w] + norm) for w in q if w in tf) + 8 * len(want & labels(p))
    return sorted(passages, key=score, reverse=True)[:k]


def claims(out):
    """(sentence, surrounding text) pairs worth checking: prose, 8+ words, before any references list."""
    out = re.split(r"\n\s*(?:#+\s*)?References?\s*\n", out, flags=re.I)[0]
    out = re.sub(r"(?<!\n)\n(?!\n)", " ", out)   # PDF text wraps mid-sentence
    # bullets and paragraphs end a sentence. A bullet in a symbol font comes out of pdftotext as U+FFFD, but so does
    # the x in "12 x 14", so U+FFFD counts only after a sentence end or a heading word
    out = re.sub(r"\s*[•●▪*]\s+|(?:(?<=[.!?:])|(?<=[a-z]))\s+�\s+(?=[A-Z])|\n+", "\n", out)
    sents = [x for x in re.split(r"(?<=[.!?:])\s+(?=[A-Z(\"“])|\n", out) if x.strip()]
    # shortcut: "Fig. 16" and "e.g. 28" split sentences; rejoin when the piece before ends in an abbreviation.
    # A heading on its own line ("Strengths") is glued to the sentence after it, so check() can find where it starts
    merged = []
    for x in sents:
        if merged and (re.search(r"\b(?:Fig|Figs|Sec|e\.g|i\.e|vs|et al|cf|Eq|No)\.$", merged[-1])
                       or re.fullmatch(r"[A-Z][\w ]{0,30}", merged[-1]) and len(merged[-1].split()) <= 3):
            merged[-1] += " " + x.strip()
        else:
            merged.append(x.strip())
    keep = [i for i, x in enumerate(merged) if len(x.split()) >= 8 and not x.startswith("#")]
    return [(merged[i], " ".join(merged[max(i - 1, 0):i + 2])) for i in keep]


def call(prompt, think=THINK, timeout=90):
    body = {"model": MODEL, "temperature": 0, "max_tokens": think + 300, "thinking_budget_tokens": think,
            "chat_template_kwargs": {"enable_thinking": think > 0}, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)["choices"][0]["message"]["content"].strip()


def field(name, text):
    return (re.search(rf"^\W*{name}\W*:\s*(.*)$", text, re.I | re.M) or [None, ""])[1].strip('"* ')


def check(out_path, main_source, budget=300, skip=frozenset()):
    """The sentences found wrong, each with the paper's words; stops (and says how far it got) when the budget runs out.
    skip: sentences already checked, so a re-check after the model's fixes reads only new or rewritten ones."""
    out, src = audit.text_of(out_path), audit.text_of(main_source)
    passages = chunks(src)
    df = Counter(w for p in passages for w in set(words(p)))
    idf = {w: math.log(1 + (len(passages) - n + 0.5) / (n + 0.5)) for w, n in df.items()}
    start, results, todo = time.time(), [], claims(out)
    # shortcut: in a critique, start at Strengths; the summary restates the abstract and audit.py checks its numbers.
    # Every comprehension slip in rounds 3-6 was in Strengths/Weaknesses/Questions. Other documents: all sentences.
    todo = todo[next((i for i, (c, _) in enumerate(todo) if re.match(r"\W*Strengths?\b", c)), 0):]
    todo = [(c, ctx) for c, ctx in todo if c not in skip]
    for c, ctx in todo:
        if time.time() - start > budget:
            break
        # retrieve mostly on the sentence, plus one passage for its neighbours: "This breakdown, measured..." needs the
        # "Fig. 16" named the sentence before, but a neighbour's "Table III" must not crowd out the sentence's own topic
        found = rank(c, passages, idf)
        found += [p for p in rank(ctx, passages, idf, 3) if p not in found][:1]
        try:
            got = call(PROMPT.format(claim=c, context=ctx, passages="\n---\n".join(found)))
        except Exception as e:   # model busy or down: report what was checked rather than fail the hook
            sys.stderr.write(f"cove: {e!r}\n")
            break
        results.append({"claim": c, "wrong": "WRONG" in field("Verdict", got).upper(), "paper": field("Quote", got)})
    return {"checked": len(results), "total": len(todo), "seconds": round(time.time() - start),
            "wrong": [r for r in results if r["wrong"]], "all": results}


def selftest():
    assert [c for c, _ in claims("Intro.\nThe chip runs at 200 MHz as shown in Fig. 16 of the paper.\n\nReferences\n[1] x y z a b c d e f")] == \
        ["The chip runs at 200 MHz as shown in Fig. 16 of the paper."]
    assert [c for c, _ in claims("Weaknesses • The efficiency claim is simulated, not measured here. Section IV.A states it is 1.4x better on AlexNet.")] == \
        ["Weaknesses The efficiency claim is simulated, not measured here.", "Section IV.A states it is 1.4x better on AlexNet."]
    assert claims("Strengths\n• The paper measures power on a fabricated chip at 1 V.")[0][0].startswith("Strengths The paper")
    assert [c for c, _ in claims("A 12 � 14 array of PEs runs every layer of AlexNet fast. � Batch size N = 4 is chosen for energy, not latency.")] == \
        ["A 12 � 14 array of PEs runs every layer of AlexNet fast.", "Batch size N = 4 is chosen for energy, not latency."]
    ps = ["filter reuse depends on batch size N", "Fig. 16 shows the simulated power breakdown of the chip", "TABLE IV CHIP SPECIFICATIONS"]
    idf = {w: 1.0 for p in ps for w in words(p)}
    assert rank("Fig. 16 power breakdown was measured", ps, idf, 1) == [ps[1]]
    assert rank("Section IV.A says filter reuse needs a batch", ps, idf, 1) == [ps[0]]
    assert chunks("One two three four. Fig. 16 shows the power. Five six seven eight.", 6, 3) == \
        ["One two three four. Fig. 16 shows the power. Five six seven eight."]
    assert field("Verdict", "Quote: none\n**Verdict:** WRONG") == "WRONG"
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
        sys.exit()
    b = sys.argv.index("--budget") if "--budget" in sys.argv else None
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and (b is None or i != b + 1)]
    r = check(args[0], args[1], float(sys.argv[b + 1]) if b else 300)
    print(json.dumps(r if "--json" in sys.argv else {k: v for k, v in r.items() if k != "all"}, indent=1, ensure_ascii=True))
