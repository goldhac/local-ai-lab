"""Test 13d: questions at different depths of one long document (about 90K tokens in the original run), 2026-11-27.

  python -I bench\\long_doc.py <port> <model id> <out.jsonl> <questions.json>

The original 30 questions were on my private research notes and are not included. questions.json has the same format
as paper_facts.py (see bench/examples/facts_questions.example.json); all its documents are joined into one text.

Answers sit at different depths of the document; the last question asks for something the document does not contain.
Marked by pattern like paper_facts.py: read the misses by hand. Prints the prompt size the server reported."""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from paper_facts import NOT_STATED, mark, load

SYSTEM = ("Answer the question from the document below and nothing else. Keep the answer short: the facts asked for. "
          "If the document does not contain what is asked, say that it is not stated in the document. Do not guess.\n\n=== DOCUMENT ===\n")

if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    base, model, out = f"http://127.0.0.1:{sys.argv[1]}", sys.argv[2], sys.argv[3]
    docs, Q = load(sys.argv[4])   # every document is joined into one long text, in the order given
    Q = [(q, need, never) for _, q, need, never in Q]
    doc = "\n\n".join(open(f, encoding="utf-8").read() for f in docs.values())
    right, t0 = 0, time.time()
    with open(out, "w", encoding="utf-8") as f:
        for i, (q, need, never) in enumerate(Q, 1):
            t = time.time()
            body = {"model": model, "temperature": 0, "max_tokens": 1500, "thinking_budget_tokens": 512,
                    "messages": [{"role": "system", "content": SYSTEM + doc}, {"role": "user", "content": q}]}
            try:
                req = urllib.request.Request(base + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=900) as r:
                    d = json.load(r)
                a, size = (d["choices"][0]["message"].get("content") or "").strip(), d.get("usage", {}).get("prompt_tokens")
            except Exception as e:
                a, size = f"REQUEST FAILED: {e} {e.read()[:200] if hasattr(e, 'read') else ''}", None
            ok = mark(a, need, never)
            right += ok
            f.write(json.dumps({"n": i, "q": q, "ok": ok, "seconds": round(time.time() - t, 1), "prompt_tokens": size, "answer": a}) + "\n")
            print(f"{i:2} {'ok  ' if ok else 'MISS'} {time.time() - t:6.1f} s  {size} tokens  {q[:60]}", flush=True)
    print(f"{model}: {right}/{len(Q)} in {time.time() - t0:.0f} s")
