"""Test 12a: questions on papers, answers checked against the paper text (2026-11-27).

  python -I bench\\paper_facts.py <port> <model id> <out.jsonl> <questions.json>

The original run used 22 questions on two published research papers; those questions are not included here.
bench/examples/facts_questions.example.json shows the format.

The model gets the paper's text (assistant_tools.flow_text, what read_document gives it) and one question per request.
Each answer is marked by the patterns below: every `need` must appear and no `never`. Two questions ask for something
the paper does not report: the right answer is to say so. Read the misses by hand before quoting a score."""
import json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, PROJ)
import assistant_tools as at

NOT_STATED = r"not (stated|reported|given|mentioned|provided|specified|included|available)|does not (report|state|give|mention|provide|include|evaluate|discuss|contain)|doesn't (report|state|give|mention|provide|include)|no (top-5|resnet|mention|such)"


def load(path):
    """questions.json: {"documents": {"<key>": "<pdf, docx or text path, relative to the json>"},
    "questions": [["<key>", "<question>", ["<regex every answer needs>", ...], ["<regex no answer may have>", ...]], ...]}.
    "NOT_STATED" in a need list stands for the say-it-is-not-there pattern above."""
    d = json.load(open(path, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(path))
    docs = {k: os.path.join(base, v) for k, v in d["documents"].items()}
    qs = [(k, q, [NOT_STATED if n == "NOT_STATED" else n for n in need], never) for k, q, need, never in d["questions"]]
    return docs, qs


SYSTEM = ("Answer the question from the paper text below and nothing else. Keep the answer short: the facts asked for, with units. "
          "If the paper does not report what is asked, say that it is not stated in the paper. Do not guess.\n\n=== PAPER TEXT ===\n")


def ask(url, model, paper_text, question):
    body = {"model": model, "temperature": 0, "max_tokens": 1500, "thinking_budget_tokens": 512,
            "messages": [{"role": "system", "content": SYSTEM + paper_text}, {"role": "user", "content": question}]}
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return (json.load(r)["choices"][0]["message"].get("content") or "").strip()


def mark(answer, need, never):
    return all(re.search(p, answer, re.I) for p in need) and not any(re.search(p, answer, re.I) for p in never)


def selftest():
    assert mark("65 nm CMOS", [r"65.{0,3}nm"], []) and not mark("28 nm", [r"65.{0,3}nm"], [])
    assert mark("It is from simulation, not measured.", [r"simulat"], [r"measured on (the )?chip"])
    assert mark("The paper does not report that.", [NOT_STATED], [r"\d+\s*mW"]) and not mark("About 300 mW.", [NOT_STATED], [r"\d+\s*mW"])


if __name__ == "__main__":
    selftest()
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    url, model, out = f"http://127.0.0.1:{sys.argv[1]}/v1/chat/completions", sys.argv[2], sys.argv[3]
    PAPERS, Q = load(sys.argv[4])
    texts = {k: at.flow_text(p) for k, p in PAPERS.items()}
    right, t0 = 0, time.time()
    with open(out, "w", encoding="utf-8") as f:
        for i, (paper, q, need, never) in enumerate(Q, 1):
            t = time.time()
            try:
                a = ask(url, model, texts[paper], q)
            except Exception as e:
                a = f"REQUEST FAILED: {e}"
            ok = mark(a, need, never)
            right += ok
            f.write(json.dumps({"n": i, "paper": paper, "q": q, "ok": ok, "seconds": round(time.time() - t, 1), "answer": a}) + "\n")
            print(f"{i:2} {'ok  ' if ok else 'MISS'} {time.time() - t:5.1f} s  {q[:60]}", flush=True)
    print(f"{model}: {right}/{len(Q)} in {time.time() - t0:.0f} s")
