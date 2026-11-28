"""Test 34: a short-story test for writing models (2026-11-27). Two prompts with checkable constraints; each model's
stories are saved as plain text for blind grading (the grader sees only a letter per story).

  python -I bench\\story_test.py <port> <model id> <label>     -> bench\\stories\\<label>-1.txt, <label>-2.txt, <label>.json
"""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stories")
PROMPTS = [
    ("Write a short story of 450 to 550 words in the first person, present tense. A lighthouse keeper realises the light has been "
     "signalling to someone, and it was not the keeper who set the pattern. Use exactly one line of spoken dialogue in the whole story. "
     "No storms. End on a concrete image, not an explanation. Give the story only: no title, no notes."),
    ("Write a dark-comedy scene of 400 to 500 words. Two rival food-truck owners are stuck in a hospital lift on the night one of them "
     "has won a street-food award. It is mostly dialogue, and the two must sound different from each other. At least one swear word, used "
     "the way a real person would. End with a reversal of who has the upper hand. Give the scene only: no title, no notes."),
]


def main(port, model, label):
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for i, prompt in enumerate(PROMPTS, 1):
        body = {"model": model, "temperature": 0.8, "max_tokens": 3000, "thinking_budget_tokens": 1024, "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        t = time.time()
        with urllib.request.urlopen(req, timeout=1800) as r:
            d = json.load(r)
        text = (d["choices"][0]["message"].get("content") or "").strip()
        with open(os.path.join(OUT, f"{label}-{i}.txt"), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        speed = (d.get("timings") or {}).get("predicted_per_second")
        rows.append({"prompt": i, "words": len(text.split()), "seconds": round(time.time() - t), "tok_per_s": round(speed, 1) if speed else None})
        print(f"{label} story {i}: {rows[-1]}", flush=True)
    json.dump(rows, open(os.path.join(OUT, f"{label}.json"), "w"), indent=1)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3])
