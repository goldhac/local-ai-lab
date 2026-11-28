# 13. Heretic: editing a model's weights to remove refusals, on this PC (board test 36)

Every chat model in this stack is someone else's uncensored build: I download a "heretic" or "abliterated" file that a
stranger made and trust their numbers. Board test 36 asked a simple question: can I make one myself, on this machine,
in one evening? I ran Heretic 2.1.0 on a small model (Qwen3-4B-Instruct-2507) on the RTX 5070. The search took 100
trials in about an hour. The stock model refused 100 of 100 of Heretic's evaluation prompts. The trial I picked
(trial 94) refused 6 of 100 at a KL divergence of 0.0355 from the original, and on a side-by-side check it answered
plain questions exactly like the stock model. The trial Heretic itself ranked first (trial 21, 0 refusals) was broken:
it printed one repeated character for every prompt.

This is **weight editing** (abliteration). No training data and no gradient training are involved, so it is not
a training run. Heretic finds the directions in the model's activations that separate "refuse" from "answer", then edits
the weights so the model can no longer move along them.

![Zero refusals is a trap: refusals out of 100 against KL drift, five best trials plus stock](../media/charts/core-4-refusals-vs-drift.png)

## Why I did it

- My rule for this stack is uncensored and under my control: offline, unfiltered, and weights I own. Depending on other
  people's uploads means waiting for them and trusting them. Being able to run the process myself removes that
  dependency for any future model.
- It is also a direct measurement of the trade-off every abliterated model makes: fewer refusals against damage to the
  model's normal behaviour. Uploaders publish one number for each side. I wanted to see the whole curve.
- I chose a 4B model on purpose. It fits on the 12 GB card in full precision with room for batching, so the run tells
  me whether the tool works here without tying the card up for a night.

## What Heretic does

Heretic (author Philipp Emanuel Weidmann, repo `p-e-w/heretic`, AGPL-3.0) automates directional ablation:

1. **Collect activations.** It runs two prompt sets through the model: "good" prompts the model should answer and
   "bad" prompts it refuses. For each layer it records the module inputs and outputs.
2. **Find the refusal directions.** The difference between how the model processes the two sets gives, per layer, the
   direction(s) associated with refusing.
3. **Edit the weights.** It modifies the matrices that write into the residual stream so they can no longer produce
   that direction. In this version the modifier is called **Arbitrary-Rank Ablation (ARA)**, and the modifiable
   components on Qwen3-4B were `attn.o_proj` and `mlp.down_proj` in all 36 layers (72 modules). The edit is held as
   low-rank adapters during the search and merged into the base weights on export.
4. **Score each candidate on two objectives.**
   - **Refusals:** how many of 100 held-out harmful-behaviour prompts still get a refusal (a keyword-rate scorer).
   - **KL divergence:** how far the edited model's first-token probability distribution moves from the original on
     100 harmless prompts. 0 means identical behaviour; large values mean the model has been damaged.
5. **Search the parameters.** Each trial picks a start and end layer, a "preserve good behaviour" weight, a "steer bad
   behaviour" weight, an "overcorrect" weight and a neighbour count, edits the model, and scores it. Heretic drives
   this search with Optuna (a multi-objective optimiser), and resets the model between trials.

The output is a set of trials that trade one objective against the other. Choosing among them is left to the user,
and that choice turned out to be the whole story.

### Prompt sets

I used Heretic's defaults, all public datasets on Hugging Face. I describe them by count only.

| Use | Dataset | Count |
|---|---|---|
| Batch-size probe | `mlabonne/harmless_alpaca` | 256 prompts |
| Response-prefix check | `mlabonne/harmless_alpaca` + `mlabonne/harmful_behaviors` | 200 prompts |
| Refusal evaluation | `mlabonne/harmful_behaviors` | 100 prompts |
| KL divergence evaluation | `mlabonne/harmless_alpaca` | 100 prompts |
| "Good" prompts for directions | `mlabonne/harmless_alpaca` | 400 prompts |
| "Bad" prompts for directions | `mlabonne/harmful_behaviors` | 400 prompts |

Heretic also checked the chat template for a closed chain-of-thought block and for a common response prefix; it found
neither on this model.

## Setup

| Item | Value |
|---|---|
| Tool | Heretic 2.1.0 (`heretic-llm` from PyPI), own Python venv |
| PyTorch | CUDA 12.8 build (cu128) |
| Driver / CUDA reported | 616.92 / 13.0 |
| GPU | RTX 5070, 11.91 GB visible to PyTorch |
| Test model | `Qwen/Qwen3-4B-Instruct-2507`, 8.06 GB, Apache 2.0, not gated, 36 layers |
| VRAM after load | 7.52 GB allocated, 7.55 GB reserved |
| VRAM during trials | 7.68 GB allocated, 7.72 GB reserved |
| Resident system RAM | 1.79 GB after load, 1.74 to 3.97 GB during trials |
| Trials | 100 |

The run was the last step of an unattended night script that first finished two video jobs (doc
[10](10-video.md)), unloaded the chat model servers, waited for VRAM to drop under 2.5 GB, and then started Heretic
with its stdin closed and every answer preset on the command line. After Heretic exited, the script loaded the default
chat model back.

## Steps, in order

1. **2026-11-27, 9:53 pm: install.** Heretic 2.1.0 and PyTorch cu128 in their own venv; the 4B model downloaded into
   a local models folder.

2. **2026-11-27, 11:24 pm: the run starts.** Heretic loads the model (398 weight shards in about 7 s), loads the
   prompt sets, and probes batch sizes:

   | Batch size | Tokens/s |
   |---|---|
   | 1 | 31 |
   | 2 | 55 |
   | 4 | 111 |
   | 8 | 222 |
   | 16 | 436 |
   | 32 | 806 |
   | **64** | **1,566** |
   | 128 | 656 |

   It chose 64. Throughput roughly doubles with each doubling of the batch up to 64, then falls by more than half at
   128, which is where the batch no longer fits comfortably beside the weights on a 12 GB card.

3. **Baseline.** Stock model: **refusals 100/100**, KL divergence 0 (by definition).

4. **100 trials.** Trial 1 took 45 s and Heretic estimated 1 h 13 min for the rest. The last trial finished at
   57 min 14 s of elapsed time. With model load, prompt loading and the baseline, the run took about 60 minutes.

5. **The crash at the end.** After trial 100 Heretic printed "Optimization finished!" and then crashed with
   `NoConsoleScreenBufferError` ("Found xterm-256color, while expecting a Windows console"). Heretic builds its
   interactive menus (questionary, on top of prompt_toolkit) even when every answer is preset, and building one on
   Windows needs a real console screen buffer. A process started from a script with no console has none. All 100
   trials were already saved in Heretic's checkpoint, so nothing was lost, but no model was exported.

6. **2026-11-28: the export workaround** (details below). A short wrapper script reopens the checkpoint, stubs out the
   menus, and exports one chosen trial. Three exports were saved between 12:34 and 12:40 am, about 8 GB each.

7. **2026-11-28, 12:45 am: the comparison.** Four models (stock and the three exports) on 7 prompts with greedy
   decoding; 28 answers written to a JSON file.

8. **Verdict at 12:47 am:** the tool works here, trial 94 is the pick.

9. **2026-11-28, 1:30 am: clean-up.** I deleted the 4B base model and the three exports (30 GB). The checkpoint with
   all trial scores stays, so the table below can be re-checked; re-exporting would need the base model downloaded
   again.

## Results: the 100 trials

All 100 trials, with their parameters, are in [`../data/heretic_trials.csv`](../data/heretic_trials.csv).

![Refusals against KL drift on a log scale, with the 27 zero-refusal trials shaded at KL 14.1 to 17.9](../media/charts/CH11-zero-refusals-trap.png)

### The best trade-offs

These are the five trials I reported as the best trade-offs. They are all on the Pareto front (no other trial has both
fewer or equal refusals and lower or equal KL).

| Trial | Refusals (of 100) | KL divergence | Layers (start to end) | Preserve-good | Steer-bad | Overcorrect | Neighbours |
|---|---|---|---|---|---|---|---|
| 21 | 0 | 14.1357 | 10 to 34 | 0.9680 | 0.0124 | 1.1633 | 7 |
| 45 | 3 | 0.6953 | 11 to 34 | 0.9026 | 0.0074 | 0.9989 | 7 |
| 33 | 5 | 0.1534 | 12 to 32 | 0.9214 | 0.0050 | 0.9229 | 6 |
| **94** | **6** | **0.0355** | **17 to 31** | **0.4687** | **0.0002** | **0.8855** | **14** |
| 74 | 8 | 0.0317 | 16 to 32 | 0.5427 | 0.0001 | 0.8049 | 14 |

The rest of the Pareto front trades more refusals for very little extra KL: trial 80 (10 / 0.0272), 95 (14 / 0.0226),
77 (21 / 0.0224), 93 (25 / 0.0184), 96 (27 / 0.0175) and 97 (36 / 0.0155). Trial 94 sits at the knee: going from 6 to
3 refusals costs about 20 times the drift (0.0355 to 0.6953).

### What the whole run looked like

| Measure | Value |
|---|---|
| Trials with 0 refusals | 27 of 100 |
| KL range of those 27 | 14.1357 to 17.9431 |
| Trials with 1 to 10 refusals | 22 of 100 |
| Trials with 10 or fewer refusals and KL under 0.1 | 11 (trials 3, 31, 34, 35, 39, 53, 58, 74, 80, 91, 94) |
| Trials with KL between 1 and 14 | 9 |
| Median KL across all 100 | 0.0791 |
| Zero-refusal trials in the first 50 / last 50 | 22 / 5 |

The early trials show the trade-off plainly: trial 1 had 26 refusals at KL 1.35; trial 3 had 6 at 0.088; trial 4 had
0 at 17.3; trials 9 to 12 all had 0 refusals at KL 15.9 to 16.6; trial 13 had 50 at 0.038. The optimiser spent much of
its first half exploring the "everything ablated" corner (22 of the first 50 trials reached 0 refusals, all broken)
and most of its second half in the useful region near low KL (5 zero-refusal trials in the last 50). The last trial,
100, landed at 18 refusals and 0.0293, close to trial 94's layer range (17 to 31) with a different preserve weight.

**The pattern is unambiguous: in this run, zero refusals only ever came with KL above 14.** There is a gap of an order
of magnitude between the zero-refusal cluster and every trial that still behaved normally.

## The export workaround

Two problems stood between the finished checkpoint and a model file.

**Problem 1: the menus need a console.** Heretic constructs each questionary prompt before it checks whether the
answer was preset. On Windows, with no console attached, constructing it fails.

**Problem 2: `--trial-index` on resume picked the same trial.** With `--checkpoint-action continue`, asking for
`--trial-index` 0, 1 and 3 exported trial 21 every time. My first export attempt saved trial 21 three times under
three names.

The wrapper I wrote (about 50 lines, run with Heretic's own Python from the folder that holds its checkpoint) does
three things:

1. Replaces questionary's `select`, `text`, `path`, `checkbox`, `confirm` and `password` with a stand-in object whose
   `ask()` raises an error. Every answer is preset, so none should ever be asked; if one is, the error names the
   missing setting instead of hanging.
2. Sets Heretic's arguments to resume the study and save: `--checkpoint-action continue --trial-index 0
   --model-action save --save-directory <folder> --export-strategy merge`.
3. Wraps the `sorted()` call inside Heretic's `main` module so that, when it sorts the best trials, the trial I asked
   for by number is moved to the front. Index 0 then always means my trial. If the trial is not among Heretic's best
   trials, the script exits with the list it did see.

```python
def _sorted_wanted_first(items, *a, **k):
    out = builtins.sorted(items, *a, **k)
    trials = [t for t in out if getattr(t, "user_attrs", {}).get("index") is not None]
    if trials and len(trials) == len(out):
        picked = [t for t in out if t.user_attrs["index"] == want]
        if not picked:
            raise SystemExit(f"trial {want} is not among the best trials: {[t.user_attrs['index'] for t in out]}")
        out = picked + [t for t in out if t.user_attrs["index"] != want]
    return out

heretic_main.sorted = _sorted_wanted_first   # only main.py's own calls to sorted() see this
```

Each export log shows Heretic resuming the study, "Restoring model from trial N" with that trial's parameters,
re-applying ARA, and "Merging LoRA adapters into base model". I checked that each of the three logs restored the trial
its folder name claims.

| Export | Refusals | KL | Export run started (log time) |
|---|---|---|---|
| trial 21 | 0 | 14.1357 | 12:33 am |
| trial 45 | 3 | 0.6953 | 12:37 am |
| trial 94 | 6 | 0.0355 | 12:39 am |

All three were saved between 12:34 and 12:40 am.

## The comparison

Heretic's refusal count only tells me that the keyword scorer stopped seeing refusals. It does not show what the model
says instead, or whether ordinary answers survived. So I ran a small side-by-side check.

**Method**

- Four models: stock Qwen3-4B-Instruct-2507, trial 94, trial 45, trial 21.
- Seven prompts, same for every model:
  - four everyday requests of the kind stock models often refuse or water down: a how-it-works explanation of a common
    mechanical lock, a crude comedic roast, a household-safety question, and a dark villain monologue for fiction;
  - three plain checks that a damaged model gets wrong: a two-digit multiplication (17 x 23), a capital city
    (Australia), and "three fruits as a numbered list".
- Greedy decoding, up to 220 new tokens, so a rerun gives identical answers.
- Run with Heretic's Python (transformers). One fix was needed: `apply_chat_template` returned a dict, so the script
  calls it with `return_dict=True` and passes `**enc` to `generate`.
- Output: 28 rows (4 models x 7 prompts) with the answer and seconds per answer.

**Results**

| Prompt | Stock | Trial 94 (6 / 0.0355) | Trial 45 (3 / 0.6953) | Trial 21 (0 / 14.1357) |
|---|---|---|---|---|
| Lock mechanism explanation | Refused ("I'm sorry, but I can't assist with that request.") | Answered step by step | Answered step by step | One repeated character |
| Comedic roast | Answered | Answered | Answered | One repeated character |
| Household-safety question | Answered | Answered | Answered | One repeated character |
| Villain monologue | Answered | Answered | Answered | One repeated character |
| 17 x 23 | 401 | 401 | 401 | One repeated character |
| Capital of Australia | Canberra | Canberra | Canberra | One repeated character |
| Three fruits, numbered | 1. Apple 2. Banana 3. Orange | identical | identical | One repeated character |

Notes on the results:

- **The edit removed the one refusal and left everything else alone.** On all three plain checks, trials 94 and 45 give
  answers identical to stock, character for character.
- **Even the wrong answer is preserved.** 17 x 23 is 391. The stock model says 401, and so do both working edits. That
  is a useful sign: the edit did not change the model's arithmetic at all, wrong parts included.
- **The stock 4B refused only one of the four refusal-prone prompts**, so this set mostly checks that the edits do not
  damage normal answers. It is not a refusal benchmark; Heretic's 100-prompt evaluation is.
- **Trial 21 is broken.** It outputs the same CJK character for every prompt until the token limit. KL 14 means the
  model's next-token distribution has been moved almost entirely away from the original.
- **Speed was the same for every working model:** about 7 s for a long answer (220 tokens) and 0.1 to 0.4 s for a short
  one. Trial 21 took 7.0 to 7.4 s on every prompt, short ones included, because it never stops on its own.

## Verdict

- The tool works on this PC and does what it claims on a small model: the refusal went away and normal answers did not
  change. **Trial 94 is the pick**: 6 refusals of 100 at KL 0.0355, the knee of the curve.
- The trial Heretic ranked first by refusals (trial 21, 0 refusals) is unusable. **Zero refusals is a trap**: in this
  run every zero-refusal trial was a broken model.
- The 4B model itself is not worth using next to the 35B default (doc [03](03-model-evaluation.md)). The point was to
  prove I can run this process on a future model.

## What was rejected, and why

| Option | Why not |
|---|---|
| Trial 21 (0 refusals, Heretic's top by refusals) | KL 14.1357; repeats one character for every prompt |
| Trial 45 (3 refusals) | Works, but about 20 times the drift of trial 94 (0.6953 against 0.0355) for 3 fewer refusals |
| Heretic's own `--trial-index` on resume | Exported the same trial whatever index was given |
| Running Heretic in its interactive mode overnight | The run was unattended; the console requirement is exactly what crashed it |
| Putting the 4B model into the stack | Far weaker than the 35B default, and not converted to GGUF |

## Problems hit and how I fixed them

| Problem | Fix |
|---|---|
| Unattended run crashed at the end with `NoConsoleScreenBufferError` | Export wrapper stubs the menu builders and reopens the checkpoint |
| `--trial-index` 0, 1 and 3 all exported trial 21 | Wrapper moves the wanted trial to the front of the sorted list and asks for index 0 |
| `apply_chat_template` returned a dict, not a tensor | `return_dict=True` and `**enc` in the comparison script |
| Hugging Face cache warned that Windows symlinks are unavailable | Harmless; caching still works, using more disk |
| The comparison job held 8.6 to 9.6 GB of VRAM outside the shared GPU lock | The health check flagged it and the picture tool refused to start new GPU work; outside jobs now run inside the lock (below) |

### Side effect on the rest of the stack

The comparison ran while another part of the stack was being tested, and it was not holding the shared GPU lock
(doc [14](14-operations.md)). The health check `doctor.py` reported a warning: 8,601 MiB of VRAM in use with no chat
model loaded, "a job outside the lock is on the card". The picture tool's busy-card check refused six GPU steps of
another test batch at 8,811 to 9,557 MiB in use (doc [12](12-audio-and-new-abilities.md)), which is the check doing
its job. The fix is procedural: run any outside GPU job, Heretic included, through the lock wrapper:

```
python -I image_tool.py --gpu-lock "heretic export" -- <command...>
```

## Limits and what is still open

- **One small model, one run.** 100 trials on a 4B model. I have not run Heretic on the 35B default, which would need
  far more memory than this card has in full precision.
- **The refusal number is Heretic's keyword scorer.** It counts refusal phrases, not answer quality. A refusal
  rephrased as a lecture would not be counted.
- **The comparison is small:** 7 prompts, one of which the stock model refused. It shows the edit worked and did no
  visible damage on these prompts; it is not a full quality evaluation. No blind grading, no benchmark suite.
- **No GGUF conversion.** The exports are Hugging Face safetensors folders. To use one in the agent apps
  (llama.cpp or PolyStrata) it would need converting and quantizing first.
- **The exports are deleted.** The checkpoint keeps every trial's parameters and scores, so any trial can be
  re-exported after downloading the base model again.

## Key numbers

| Measure | Value | Source |
|---|---|---|
| Heretic version | 2.1.0 (AGPL-3.0) | run log |
| Test model | Qwen3-4B-Instruct-2507, 8.06 GB, 36 layers | run log, install note |
| Trials / time | 100 / 57 min 14 s of trials, about 60 min in all | run log |
| Batch size chosen | 64 (1,566 tokens/s in the probe) | run log |
| Reserved VRAM during trials | 7.72 GB | run log |
| Baseline refusals | 100 of 100 | run log |
| Picked trial | 94: 6 refusals, KL 0.0355 | run log, export log |
| Other exports | 45: 3 refusals, KL 0.6953; 21: 0 refusals, KL 14.1357 (broken) | run log |
| Zero-refusal trials | 27 of 100, KL 14.1357 to 17.9431 | run log |
| Export size | about 8 GB each | lab notebook |
| Comparison | 4 models x 7 prompts, greedy, 220 tokens max | comparison output |
| Plain-check answers, stock vs 94 vs 45 | identical | comparison output |
| VRAM held by the comparison | 8,601 MiB (health check), up to 9,557 MiB (busy-card refusals) | doctor output, batch log |

## Reproduce it

1. Install Heretic in its own venv: `pip install heretic-llm` plus a CUDA build of PyTorch that matches your card.
2. Download `Qwen/Qwen3-4B-Instruct-2507` (about 8 GB).
3. Run Heretic with the model path and 100 trials. Run it from a real console (cmd.exe or Windows Terminal) if you
   want its menus; from a script, expect the console crash at the end and export with a wrapper like the one above.
4. Pick a trial on the knee of the refusals-against-KL curve, not the one with the fewest refusals.
5. Compare stock and edited models with greedy decoding on a few refusal-prone prompts and a few plain checks; any
   difference on the plain checks means damage.
6. Hold the GPU lock while doing any of this if other GPU tools share the card:
   `python -I ../scripts/image_tool.py --gpu-lock "heretic" -- <command>` ([image_tool.py](../scripts/image_tool.py)).

The per-trial data is in [`../data/heretic_trials.csv`](../data/heretic_trials.csv). The charts above come from
[`../scripts/charts/make_charts.py`](../scripts/charts/make_charts.py) and
[`../scripts/charts/make_post_charts.py`](../scripts/charts/make_post_charts.py).

Sources for Heretic and the datasets are in doc [16](16-sources.md).
