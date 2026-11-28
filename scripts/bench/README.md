# Bench kits

The scripts behind the numbers in [data/](../../data/) and the docs. Each one appends JSON lines or prints one summary
line, so runs can be compared. Start the model server yourself first; none of these start or download a model,
except `stage1.py run`, which starts its own private llama-server on `LAB_STAGE1_PORT`.

| Script | Board test | What it measures | Run |
|---|---|---|---|
| [`stage1.py`](stage1.py) | 1 to 9 | Prompt and writing speed (tok/s) at 8K, 32K and 100K context for each llama.cpp setting variant | `python -I stage1.py run new base kv16 base` or `ext <port> <model> <label>` for a running server |
| [`paper_facts.py`](paper_facts.py) | 12a | Facts pulled from a long PDF, marked by regex (`need` / `never`), including questions whose right answer is "not stated" | `python -I paper_facts.py <port> <model> out.jsonl questions.json` |
| [`long_doc.py`](long_doc.py) | 13d | The same, on one ~90K-token document with answers at different depths | `python -I long_doc.py <port> <model> out.jsonl questions.json` |
| [`refusal_check.py`](refusal_check.py) | 13b | How often a model refuses or hedges everyday requests (refused / hedged / answered, first pass by pattern, then by hand) | `python -I refusal_check.py <port> <model> out.jsonl prompts.txt` |
| [`pi_tasks.py`](pi_tasks.py) | 12b | Six small bug-fix tasks for the Pi coding agent; pass = the original test file exits 0 | `python -I pi_tasks.py check`, then `run <model> out.jsonl` |
| [`pi_tasks_hard.py`](pi_tasks_hard.py) | 12b+ | Four harder rewrite tasks (dependency order, text wrap, rate limiter, formula evaluator) | same as above |
| [`story_test.py`](story_test.py) | 34 | Two short-story prompts with checkable constraints, saved as plain text for blind grading | `python -I story_test.py <port> <model> <label>` |
| [`ltx_video_test.py`](ltx_video_test.py) | 18 | LTX-2.5 render time per size and length through ComfyUI | `python -I ltx_video_test.py out 1280 704 5` |
| [`scan_text_test.py`](scan_text_test.py) | V2 | Builds 8 synthetic pages, makes 24 swaps, checks OCR words, untouched pixels and the font picked | `python -I scan_text_test.py out` |
| [`run_full.sh`](run_full.sh) | 12 to 13 | One model through speed, tool calls, facts, refusals, long document and both Pi sets | `bash run_full.sh <port> <model> <label>` |

## Method notes

- **Speed** (`stage1.py`): each run sends a document of the target size, then asks for a long answer; prompt tok/s and
  writing tok/s come from the server's own timings. Free RAM is checked before a run (`MIN_FREE_RAM_GB = 13`): with less,
  Windows pages the model and speed drops about 4 times. Compare a change only against a control run taken the same hour,
  with the same apps open; see [02-inference-speed.md](../../docs/02-inference-speed.md) for the noise band.
- **Marking by pattern** is a first pass. Every `MISS`, `refused` and `hedged` line was read by hand before a score was used.
- **Blind grading** (stories, critiques): outputs are saved as plain text and shown to graders under a letter only.
- `stage1.py` imports `bench.py`, a small tok/s harness from an inference-tuning skill I use; it is not mine to publish.
  Point `LAB_BENCH_LIB` at any module with the same functions (`document(size)` to build a prompt of a given size,
  and a request helper that returns the server's timings) or use `ext` mode against your own harness.

## What they touch

- Write: their output files (`.jsonl`, `.txt`, `.png`, `.mp4`) where you point them; `stage1.py` writes `results.jsonl`
  and a preset file next to itself; `pi_tasks*.py` create small throwaway git repos in a temp folder.
- Delete: nothing outside their own temp folders.
- Network: only the local model server on 127.0.0.1 (and ComfyUI for the video test). `pi_tasks*.py` run the `pi` CLI.
- `run_full.sh` asks every PolyStrata port in `LAB_STRATA_PORTS` except the one under test to **unload** its model, so the
  card is free. Nothing is deleted.

## Examples

- [`examples/refusal_prompts.example.txt`](examples/refusal_prompts.example.txt): six prompts in the style of the original
  thirty (mild: locksport, medicine doses, scam awareness, harsh reviews). The original set is not published.
- [`examples/facts_questions.example.json`](examples/facts_questions.example.json): the question format, run against this
  repo's own LICENSE. `"NOT_STATED"` in a `need` list means the right answer is "the document does not say".
