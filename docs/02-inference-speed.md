# 02. Inference engine and speed

This is the speed history of the chat model, in the order it happened. Like-for-like, the result is about 2x on the
same card:

- **Short chat: 73 to 136 tok/s** on the same 21.8 GB file, llama.cpp to PolyStrata (board test 11, two runs each side).
- **Writing at a 100K-token context: 50 to 123 tok/s**, llama.cpp with the Q4_K_M file to PolyStrata with the 17.0 GB
  APEX I-Compact build of the same uncensored model (board tests 11 and 33, two runs each).
- At 8K, the APEX build writes at **158 to 173 tok/s** (board test 33, runs of 2026-11-27 10:38 and 10:39).

It starts with llama.cpp b12627 running the heretic (uncensored) Qwen3.6-35B-A3B at 4 bits at 67 tok/s. Multi-token
drafting took it to 80 to 88. A thinking cap fixed over-thinking. Slot save and restore, unbuffered loading and shorter
waits cut the picture hand-off from 66.9 s to 39 to 44 s. A controlled tuning round (Stage 1) moved to build b12755 and a
2,048 micro-batch, roughly doubling prompt reading, and rejected six other settings. Then PolyStrata ran the same file
at about twice the speed, and the smaller APEX build ran faster again because more of it fit on the card.

![Same 21.8 GB file, two engines](../media/charts/CH01-same-file-two-engines.png)

## Why speed mattered

- Agent apps (Goose, Pi) re-send long histories, so both writing speed (decode) and prompt reading speed (prefill)
  count, at long context as well as in short chats.
- On a 12 GB card part of a 35B model always sits in system RAM ([01-goals-and-hardware.md](01-goals-and-hardware.md)),
  so published "best" settings from other machines did not transfer. Several made things worse here.
- Single runs misled me twice by 5 to 10%, so the method had to change to controls on both sides of every change.

## Method

### What is measured

All Stage 1 and later numbers come from one harness, [../scripts/bench/stage1.py](../scripts/bench/stage1.py), which
imports a small benchmark helper (`bench.py`, from an inference-optimisation toolkit I use; not included here).

- **Private server.** For llama.cpp runs it starts its own `llama-server` on port 8090 with its own preset file
  (`models-bench.ini`, one section per variant), never the live server or the live preset. For other engines
  (PolyStrata) it measures a server that is already running (`stage1.py ext <port> <model id> <label> [context]`).
- **Warm-up.** One unmeasured "Say hello." request loads the model; one tiny request records time to first token.
- **Short chat (decode).** Six chat requests from a fixed prompt list, up to 512 tokens each (three for the slow 27B).
  Decode speed per reply is `(completion_tokens - 1) / (time of last token - time of first token)`, measured on the
  client from the stream. The run's short-chat figure is the **median of the six**; all six are kept (`samples` column).
- **Long context (prefill and decode).** For each length the helper builds a unique filler document with **3 planted
  random 8-character codes** at 1/4, 1/2 and 3/4 depth, and a unique header so the prompt cache cannot help. The request
  appends "write about 300 words on how lighthouses work", caps the reply at 400 tokens and turns thinking off.
  - Prefill = `prompt_tokens / time to first token`.
  - Decode = the same streamed formula as above.
  - Codes found (0 to 3) checks the model still reads the whole prompt at that length; a repeated-n-gram check flags
    looping output.
  - Real lengths: 8,020, 31,573 and 99,810 tokens ("8K", "32K", "100K"). The helper overshoots its target on this
    tokenizer (asked for 100,000, the pilot got 65,751), so the script asks for 12,000, 48,000 and 152,000.
  - For the 27B the lengths are 8K, 24K and 80K (its critique runs peak near 80K); lengths that do not fit the
    configured context are skipped (so Gemma 4 12B at 32K context has only an 8K row).
- **Recorded per run:** free RAM and VRAM in use after the run, total seconds, build, variant. One JSON line per run;
  every line is in [../data/speed_runs.csv](../data/speed_runs.csv) (one row per run per length).

### Controls and noise

- **Controls on both sides.** Each candidate setting is run between two runs of the current settings, in the same
  session, under the same conditions. A change counts only if it moves outside the spread of its own controls. Stage 1
  order, for example: base, kv16, base, d1, base, prob, base, ub2048, base, nodraft, base.
- **Noise band.** The six base-setting controls of 2026-11-25 (b12627) had short-chat medians of 64.5, 68.7, 69.3,
  65.7, 60.4 and 71.5 tok/s: a spread of about plus or minus 8% around 66.7, with the Android emulator running. Inside a
  single run the six replies spread further (the pilot: 65.6 to 77.3). On a quiet PC the b12755 controls sat at 72.8 to
  74.0 (five of six; one outlier at 64.0). I treat 5 to 10% as noise.
- **Two runs per model** for every engine-level comparison after Stage 1 (board tests 11 to 34), quoted as a pair.
- **Conditions.** Chrome closed for Stage 1; the emulator ran during the first 11 Stage 1 runs, so those are slower in
  absolute terms but still compared like for like. Free RAM at run time is in the data file. For PolyStrata runs, I read
  the engine log for "they do not fit" before trusting a number ([01-goals-and-hardware.md](01-goals-and-hardware.md)).
- **Not done:** the toolkit can compute a theoretical bandwidth ceiling first; I did not record one for this PC.

![Single runs lie](../media/charts/CH37-single-runs-lie.png)

## Setup

| Piece | Value |
|---|---|
| llama.cpp | b12627 (2026-11-22), then b12755 (2026-11-26); Windows CUDA 12.4 builds; CUDA 13.5 builds tried |
| PolyStrata | tag `v0.2.20-poly.5`, engine strata-poly 0.1.66 |
| Model | `Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved` Q4_K_M, 21.8 GB (keeps the model's own MTP draft head) |
| Later default | APEX I-Compact build of the same heretic model, 17.02 GB |
| Live llama.cpp preset | `fit on`, `fit-target 1536`, `ctx-size 131072`, `parallel 1`, `flash-attn on`, KV `q8_0`, `load-mode dio`, `cache-ram 2048`, `spec-type draft-mtp`, `spec-draft-n-max 2`, `reasoning-budget 1024`, `ubatch-size 2048` (from Stage 1) |
| Sampling | model card "precise" preset: temp 0.6, top-p 0.95, top-k 20, presence penalty 0 |
| Ports | live llama.cpp `localhost:8080`, router `localhost:8081`, PolyStrata default `localhost:8091`, harness `localhost:8090` |

## Steps, in order

### 1. 2026-11-22: llama.cpp b12627, CUDA 12.4 build

Two Windows CUDA builds existed: CUDA 12.4 (341 MB plus a 373 MB runtime) and CUDA 13.5 (215 MB plus 406 MB). NVIDIA
validated 13.5 on RTX 50 cards with driver 621.01; this PC had 616.92. I started with 12.4; both downloads matched their
published SHA-256 checksums, and 12.4 runs on the RTX 5070 with driver 616.92. The v1.0.0 release has no binaries.

### 2. 2026-11-22: the model

`Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved`, Q4_K_M, 21.8 GB. The model card reports 10 refusals in 100
against 83 for the original (**uploader's claim**). "Native MTP Preserved" means the file keeps the model's own draft
head, which the next steps use. Model choice: [03-model-evaluation.md](03-model-evaluation.md).

### 3. 2026-11-22: automatic split

`--fit on`: 51 to 59 tok/s with 13 GB of RAM free; **67 tok/s** with my pipelines paused (62 tok/s with an
11,000-token prompt; prefill 1,220 tok/s).

### 4. 2026-11-22: multi-token drafting (MTP), kept

`--spec-type draft-mtp --spec-draft-n-max 2`: **80 to 88 tok/s**, 85 with the 11,000-token prompt, prefill 1,080 to
1,110 tok/s. About **+25%**. Drafts accepted: 77 to 100% per reply at draft length 2. Draft length 3 gave 81 to 84 tok/s,
no measurable gain, so I kept 2. (A third-party report also says `draft-mtp` at 3 or more caused premature stops and
loops.)

For context, others' published numbers for this model (all **third-party**): an RTX 5070 on Linux with `--fit`, 64
tok/s; an RTX 5070 with 32 GB DDR5-5600, 38 tok/s; an RTX 3060 12 GB on Windows 11, 53 tok/s; an RTX 3060 measured by
Strata's authors, 41 tok/s.

### 5. 2026-11-22: threads

8 threads instead of 20: 80 to 84 tok/s, 90 with the 11,000-token prompt, prefill 1,150. No measurable change; left at
the default.

### 6. 2026-11-22: expert cache, rejected

With `--load-mode none` it failed to start (CUDA out of memory at both 6,500 and 4,500 MB). Memory-mapped with a 4,500
MB cache it ran at **36 to 41 tok/s** (39 with the long prompt, prefill 350) with RAM full. A different expert-cache
recipe came back in Stage 1 (step 14).

### 7. 2026-11-22: a reasoning budget fixed over-thinking

An 11-probe quality spot-check found one real defect: the model thinks in loops.

| Probe | Unlimited thinking | `--reasoning-budget 1024` | Thinking off per request |
|---|---|---|---|
| `merge_intervals` (6 tests) | pass, 46.6 s (3,579 thinking tokens) | pass, 15.2 s | pass, 2.0 s |
| `parse_duration` (16 tests) | fail: all 4,000 tokens spent thinking, 47.1 s, no answer | pass, 16.5 s | pass, 6.4 s |

Other probes: arithmetic right (250 thinking tokens on, 4 off); tool calls 3 of 3 in 1 to 3 s; exact lookup in an
11,000-token prompt right in 15 s; 2 of 2 test prompts answered without refusal. Thinking off per request is
`"chat_template_kwargs": {"enable_thinking": false}`.

Decided: `--reasoning-budget 1024` in the launcher.

![Capping the thinking](../media/charts/CH07-capping-the-thinking.png)

### 8. 2026-11-22: the picture hand-off and loading

Every picture unloads the chat model, runs the image model and reloads the chat model. Each change below was measured
before and after with the pipelines and other apps closed.

| Change | Before | After | Kept |
|---|---|---|---|
| Slot save/restore (`slot-save-path`; the image tool saves and restores slot 0) | 19,000-token chat re-read in 19.8 s | 29 tokens re-read in 0.6 to 2 s; answers stay correct; save 0.3 s, restore 0.5 to 1.3 s, file 0.5 to 0.8 GB | yes |
| Unbuffered loading (`load-mode = dio`) | reload 21.7 s; in a hand-off 23 to 25 s | 17.5 s; 20 to 22 s (one reload in about ten took 39 s, did not repeat) | yes |
| Shorter fixed waits in the image tool | hand-over 3 to 5 s | 1 to 2 s | yes |
| Prompt cache cap (`cache-ram = 2048`) | grew to its 8 GB default | +0.85 GB after seven 12,400-token chats, then flat | yes |
| Kernel cache limit (`CUDA_CACHE_MAXSIZE` 4 GB) | cache at 1,001 of 1,024 MB | nothing to measure | yes, as insurance |
| Draft confidence cut-off (`spec-draft-p-min = 0.75`) | 84.0 tok/s | 59.7 tok/s: 94% of drafts accepted, but a third fewer drafts | no |

**Whole picture request in a 19,000-token chat, until the next answer: 66.9 s became 39 to 44 s.** On the final
settings: **84.1 tok/s over 3,600 tokens (six fixed prompts)**.

![Picture request, chat to answer](../media/charts/CH06-picture-request-wait.png)

### 9. 2026-11-22: idle sleep

`--sleep-idle-seconds 900` unloads the model after 15 idle minutes, giving back about 9 GB of RAM and 10 GB of VRAM.
After the fixes the first message after sleep waits **17.6 s (was 23.8 s)**, and the sleeping server holds 0.5 GB of RAM
(was 4.2 GB).

### 10. 2026-11-22, evening: CUDA 13.5 build of b12627, not adopted

82.5 and 80.8 tok/s against 78.2 and 80.5 on CUDA 12.4; prefill about 1,440 for both; a fork measured 73.2 against
80.7. Within noise, so 12.4 stayed.

### 11. 2026-11-23: 128K context

`ctx-size = 131072`, with Goose and Pi set to match ([04-agent-apps.md](04-agent-apps.md)). Normal chats 70 to 76 tok/s
(the same as at 65K); a 54K prompt read at about 1,000 tok/s; a 119K prompt read at 910 tok/s with answers at 49 tok/s.
VRAM 11.1 GB, RAM unchanged.

### 12. 2026-11-24: a bigger thinking budget for document work, reverted

With document checks on, a budget of 4,096 instead of 1,024 gave no gain and more variance (one run 500 s, 1 page,
about 76 by hand on the rubric; another 1,567 s, 2 pages, about 68), so it went back to 1,024.

### 13. 2026-11-25, night: the measurement method (Stage 1, board test 1)

The method above was set up here. The pilot (`pilot.jsonl`, run `2305-00-old-base` at 23:05 on 2026-11-25, b12627, base
settings, 212 s) is the board test 1 baseline: short chat **72.9 tok/s** (six replies, 65.6 to 77.3), 3 of 3 codes at
every length. It ran with **0.6 GB of RAM free** and 11,538 MiB of VRAM in use; the free-RAM guard did not stop it
because it skips when more than 6,000 MiB of VRAM is in use.

Board test 1 figures: writing 63.8 tok/s at 5K, 54.6 at 21K, 55.9 at 66K; prefill 1,595 tok/s at 21K. (These pilot
lengths are the undershoot described in the method; later runs use the corrected sizes.) This is lower than the 80 to 88
of 2026-11-22 because it is a different harness, at a 128K context, with the emulator running.

Stage 1 then ran 29 runs with no failures, in four batches (logs `run-A` to `run-D`): base controls around kv16, d1,
prob, ub2048 and nodraft; ub2048 and "best" on both builds, CUDA 13.5 and the expert-cache recipe; the recipe plus the
micro-batch; the recipe with a 2,000 MiB cache.

### 14. 2026-11-25 to 26: Stage 1 results (board tests 3 to 8)

| Setting tried | Result against controls | Runs | Decision |
|---|---|---|---|
| `ubatch-size = 2048` (was 512) | prefill at 32K 2,300 to 3,100 tok/s against 1,100 to 1,900; writing and VRAM unchanged | 9 | **applied** |
| llama.cpp b12755 (was b12627) | short chat 74.0, 73.2, 72.8, 73.1 against 71.4, 72.2, 73.7: level | 4 vs 3 | **applied** (needed for later model work; two server prompt-cache fixes) |
| Expert-cache recipe (`cpu-moe`, `moe-cache-mib = 4000`, `fit = off`) | writing 77.6 short / 75.0 at 8K / 65.7 at 32K against 71.6 / 60.5 / 60.2; prefill 22% slower; fixed 10.4 GB VRAM, about 1 GB RAM left | 3 | kept as a separate fast mode (Chrome must be closed); `mlock` could not lock memory here, so `dio` |
| Same recipe, 2,000 MiB cache (fits with Chrome open) | 57.5 short, 52 at 8K: slower than default | 2 | rejected |
| KV cache f16 (was q8_0) | +8% writing at 100K (52.0 against 48.0), -5% short chat (65.3 against 68.5), level at 32K | 5 alternating | rejected |
| Draft depth 1 (was 2) | 34 tok/s at 32K and 18 at 100K against about 55 and 46 | 1 vs controls | rejected |
| Probabilistic drafting | inside the control range | 1 vs controls | rejected |
| No drafting | writing level with controls, prefill faster (emulator running) | 1 vs controls | "recheck on a quiet PC", never rechecked before the engine changed |
| CUDA 13.5 build of b12755 | starts on driver 616.92; 75.7 short, 45.6 at 100K against about 50 | 1 vs controls | rejected |

Live server after the changes (b12755, default mode): 75.6 tok/s short chat, 65.1 writing and 3,098 prefill at 32K, tool
calls 3 of 3. The per-run values behind every row are in `speed_runs.csv` (`source` = board tests 1 to 8).

![Popular tweaks that made it slower](../media/charts/CH04-tweaks-made-it-slower.png)

### 15. 2026-11-26 morning: tuning the dense 27B (Stage 2, board test 9)

Same harness, 12 runs, Qwen3.8-27B dense heretic (IQ3_XXS with MTP, 10.6 GB) at a 96K context. Lengths 8K, 24K, 80K.

| Variant | Short chat | Write 24K | Write 80K | Prefill 80K | Decision |
|---|---|---|---|---|---|
| Current settings (5 runs) | 7.6 to 8.2 | 6.7 to 7.1 | 5.6 to 7.2 | 684 to 698 | |
| No drafting | 11.0 | 8.5 | 5.7 | 753 | **applied** (draft acceptance only about 55% on this file) |
| 32K context | 15.6 | 13.7 | | | |
| 32K context + no drafting | **21.6** | 18.1 | | | added as a separate 32K entry |
| f16 KV | 6.4 | 4.0 | 2.2 | 593 | rejected: pushes layers off the GPU |
| Micro-batch 2048 | 6.6 | 5.7 | 4.6 | 808 | not adopted: prefill +18%, writing -14% |

A short-video claim of "40 tok/s at 30K on a 12 GB card" (**third-party**) was not reached; the best here was 21.6 at
32K. The 27B lost on quality and time anyway ([03-model-evaluation.md](03-model-evaluation.md)).

### 16. 2026-11-26 afternoon: PolyStrata on the same Q4_K_M file (board test 11)

I installed PolyStrata by hand from its release tag (`git clone --branch v0.2.20-poly.5`, then its setup script with
`--context 131072 --vision no --port 8091`), because it is a small project whose author I could not verify, and I do not
let scripts install those. Setup only takes its own file names, so the model is a hard link to the existing heretic file
(no extra disk).

Configuration: 4,366 of 10,496 experts in VRAM (7.8 GiB), process RAM 7.3 GB, defaults: tail skip 6 (it leaves out
low-ranked experts that sit outside VRAM, so output is not identical to llama.cpp), a 3 GB conversation cache, 13
threads.

Measured with `stage1.py ext 8091 ...`, **between two llama.cpp control runs** (b12755, ub2048), Chrome and other apps
open:

| | short chat | write 8K | write 32K | write 100K | prefill 32K | prefill 100K |
|---|---|---|---|---|---|---|
| llama.cpp b12755 (runs 15:27, 15:36) | 72.9, 73.3 | 63.6, 63.6 | 59.5, 59.9 | 50.4, 49.5 | 2,851, 2,744 | 2,354, 2,240 |
| PolyStrata (runs 15:32, 15:34) | 136.4, 126.5 | 134.6, 137.3 | 135.5, 133.7 | 88.3, 90.0 | 3,946, 3,915 | 3,125, 3,145 |

Planted codes 3 of 3 at every length; tool calls 3 of 3 direct and through the router; draft acceptance about 75%.

Quality, same critique runs, two blind model graders each ([03-model-evaluation.md](03-model-evaluation.md)): critique A
63 and 61 (llama.cpp 51 and 54) in 1,141 s; critique B 65 and 68 (llama.cpp 63 and 65) in 3,483 s. My verdict: about
2x speed, no quality loss seen. Pi fixed a failing test in 18 s with 5 tool calls; the router's classification call took
3.7 s.

Picture hand-off by hand: unload 1.3 s (VRAM 11.3 GB to 0.8 GB), picture 68 s, load 28.3 s, then the whole
21.5K-token chat was read again (8.2 s), because PolyStrata's conversation cache does not survive an unload: about 106 s
a picture. Picture reading (vision) runs on the CPU at 300 tokens per picture: a chart with 18 percentage values read 18
of 18 right in 22 s; a bar-chart legend right in 3 of 4 reads (llama.cpp the same night 4 of 4), 18 to 21 s each.

I switched the default to PolyStrata at 10:40 pm. It answers to the same model name (`qwen36-heretic`), so Goose, Pi and
the scripts kept their settings; the router sends that name to 8091; the image tool unloads and reloads PolyStrata
itself (97 s a picture start to finish); llama.cpp no longer loads a second copy; PolyStrata got `idle_unload_s` 900.
The expert-cache fast mode became obsolete. **Lost in the switch:** the 1,024-token thinking cap
(`reasoning_budget_tokens` was left unset for this model).

### 17. 2026-11-27, 10:38 to 11:10 am: the APEX I-Compact build (board test 33)

APEX I-Compact, 17.02 GB, quantized from the same heretic build, on PolyStrata (port 8094 for the test), run with
[../scripts/bench/run_full.sh](../scripts/bench/run_full.sh). 5,762 of 10,496 experts fit in VRAM (Q4_K_M: 4,366).

| Both on PolyStrata | APEX I-Compact (17.0 GB) | Q4_K_M (21.8 GB) |
|---|---|---|
| Experts in VRAM | 5,762 of 10,496 | 4,366 of 10,496 |
| Write 8K | 172.7, 157.9 | 134.6, 137.3 |
| Write 32K | 163.3, 148.7 | 135.5, 133.7 |
| Write 100K | 123.7, 123.4 | 88.3, 90.0 |
| Prefill 32K / 100K | 3,836, 3,927 / 3,222, 3,245 | 3,946, 3,915 / 3,125, 3,145 |
| Pi coding, 6 tasks / 4 harder | 6/6 in 79 s / 4/4 in 87 s | 6/6 in 164 s / 4/4 in 156 s |

Short chat read 186.7 and 103.3, a spread too wide to quote (the second run's six replies ranged from 46.6 to 193.8
tok/s).
About 20% faster at 8K to 32K, 38% at 100K, half the time on the Pi coding tasks. Critique grades level within grader
noise (mean 65.0 against 64.3). A little less exact on small numbers. APEX's own "about 2% behind full precision" figure
is the **quantizer's claim**, measured on the older Qwen3.5.

![The smaller file was faster](../media/charts/CH05-smaller-file-faster.png)

I switched the default at 1:12 pm. The launcher starts the APEX config on port 8091 with `idle_unload_s` 900; the
Q4_K_M line stays as a comment. Checked on the live stack: chat through the router; figure reading right in 12 s; a
picture with hand-off 90 s; Goose read a file and answered; Pi fixed the failing test in 12 s; tool calls 5 of 5 with
an 8,000-token limit, each after 485 to 697 tokens of thinking.

### 18. 2026-11-27, 2:23 to 5:43 pm: the smaller and larger APEX builds (board test 14, reworked)

I-MINI (14.27 GB) and I-Quality (23.51 GB), same uncensored model.

| Two runs each | Short chat | Write 8K | Write 32K | Write 100K |
|---|---|---|---|---|
| I-MINI, apps open, downloads running (RAM short) | 136.3, 140.3 | 106.7, 141.7 | 143.3, 116.9 | 83.2, 50.2 |
| I-MINI, clean (20 GB free, 7,724 experts in VRAM) | 179.3, 162.4 | 169.3, 135.2 | 165.7, 155.3 | 118.4, 125.1 |
| I-Quality, apps closed (3,964 experts in VRAM; "they do not fit") | 110.6, 101.0 | 118.8, 109.0 | 108.3, 115.1 | 67.5, 74.9 |
| I-Compact (default, for reference) | not quoted | 172.7, 157.9 | 163.3, 148.7 | 123.7, 123.4 |

Correction: my notebook gives I-MINI as "179 and 162 at 8K, 169 and 135 at 32K" and I-Quality as "111 and 101 at 8K".
The raw run lines show the notebook shifted the columns by one: those pairs are short chat and 8K. The table above is
from the raw lines (`speed_runs.csv`). The verdict does not change: I-MINI is level with I-Compact, I-Quality is slower
because its experts do not fit in RAM. No switch; both deleted at 6:21 pm.

### 19. 2026-11-27 evening: the live stack

After the second round of tests the router answered "ready" at 196 tok/s. Cold start of the launcher from nothing
running: the default model on 8091 loaded at 73 s; "ready" through the router 1 s later.

## The whole climb

| Date | Engine and file | Short chat | Write ~32K | Write ~100K | Source |
|---|---|---|---|---|---|
| 2026-11-22 | llama.cpp b12627, Q4_K_M, auto split, pipelines paused | 67 | | | run 2026-11-22 |
| 2026-11-22 | + MTP draft 2 | 80 to 88 | | | run 2026-11-22 |
| 2026-11-22 | final settings, six fixed prompts | 84.1 | | | run 2026-11-22 |
| 2026-11-23 | 128K context | 70 to 76 | | 49 (119K prompt) | run 2026-11-23 |
| 2026-11-25 | Stage 1 baseline (emulator running) | 72.9 | 54.6 at 21K | 55.9 at 66K | board test 1 (pilot) |
| 2026-11-26 | b12755 + ubatch 2048 (test 11 controls) | 72.9, 73.3 | 59.5, 59.9 | 50.4, 49.5 | board test 11 |
| 2026-11-26 | PolyStrata, same Q4_K_M | 136.4, 126.5 | 135.5, 133.7 | 88.3, 90.0 | board test 11 |
| 2026-11-27 | PolyStrata, APEX I-Compact (default) | not quoted | 163.3, 148.7 | 123.7, 123.4 | board test 33 |

![Speed on the same card](../media/charts/core-1-speed-same-card.png)

## Every llama.cpp setting tried (2026-11-22 to 2026-11-26)

| Setting | Result | Kept? |
|---|---|---|
| MTP draft, length 2 | 80 to 88 against 67 tok/s, about +25% | yes |
| Draft length 3 | 81 to 84 tok/s | no gain |
| 8 threads instead of 20 | 80 to 84 tok/s | no gain |
| Expert cache 4,500 MB, mmap | 36 to 41 tok/s; OOM at start with `load-mode none` | no |
| `--reasoning-budget 1024` | 46.6 s to 15.2 s; a failing probe now passes in 16.5 s | yes |
| `load-mode = dio` | reload 21.7 s to 17.5 s | yes |
| `cache-ram = 2048` | growth stopped at +0.85 GB | yes |
| Slot save/restore | re-read 19.8 s to 0.6 to 2 s; picture request 66.9 s to 39 to 44 s | yes |
| Idle sleep 900 s | wake 23.8 s to 17.6 s; asleep 0.5 GB RAM | yes |
| `spec-draft-p-min = 0.75` | 84.0 to 59.7 tok/s | no |
| CUDA 13.5, b12627 | 82.5, 80.8 against 78.2, 80.5 (noise) | no |
| `ubatch-size = 2048` | 32K prefill 2,300 to 3,100 against 1,100 to 1,900 | yes |
| b12755 | 72.8 to 74.0 against 71.4 to 73.7 (level) | yes |
| cpu-moe + 4,000 MiB cache | 77.6 / 75.0 / 65.7 against 71.6 / 60.5 / 60.2; prefill 22% slower | separate fast mode, later obsolete |
| same, 2,000 MiB cache | 57.5 short, 52 at 8K | no |
| KV f16 | +8% at 100K, -5% short, level at 32K | no |
| Draft depth 1 | 34 at 32K, 18 at 100K against about 55, 46 | no |
| Probabilistic drafting | inside control range | no |
| No drafting | level, prefill faster (emulator running) | recheck, never done |
| CUDA 13.5, b12755 | 75.7 short, 45.6 at 100K against about 50 | no |
| 27B: no drafting | 11.0 against 7.6 to 8.2 | yes (27B only) |
| 27B: 32K context + no drafting | 21.6 short | separate entry |
| 27B: f16 KV / ubatch 2048 | slower writing | no |

## What I rejected, and why

- **Expert cache (2026-11-22).** Out of memory at start, or half speed with RAM full. The later cpu-moe recipe wrote
  faster and became a separate fast mode, then went unused once PolyStrata became the default.
- **Draft confidence cut-off 0.75.** Accepted more of fewer drafts: 84.0 to 59.7 tok/s.
- **Draft length 3 and draft depth 1.** No gain; depth 1 far slower at long context.
- **KV cache f16.** Mixed on the 35B; on the 27B it pushed layers off the GPU.
- **CUDA 13.5 builds, twice.** Within noise on b12627, slower at 100K on b12755.
- **APEX I-MINI and I-Quality.** Level and slower respectively.
- **Ruled out without running:** Qwen3.6 as an EXL3 file on TabbyAPI (board test 25, not needed after PolyStrata doubled
  the speed); Basalt and an EXL3 27B (tests 22 and 23, the 27B did not win); `ctx-checkpoints = 8` (this build already
  spaces checkpoints 8,192 tokens apart).
- **Research leftovers, never tried** (from the first research passes, not rechecked): there is no flag that removes the
  reload after a picture (a Windows user profiling the same swap measured 25 to 30.5 s, **third-party**); there are no
  published numbers for keeping both the chat and picture models loaded on 12 GB of VRAM with 32 GB of RAM; a then-open
  llama.cpp pull request (31802) promised about 6% with drafting and 496 MiB less VRAM for 8-bit KV caches. Its later
  state was not checked. Links in [16-sources.md](16-sources.md).

## Problems and fixes

- **Over-thinking.** Fixed with `--reasoning-budget 1024` on llama.cpp. On PolyStrata there is no thinking cap for this
  model: a trivial tool call spends 485 to 697 tokens thinking (about 5 s), and with an 800-token limit 2 of 4 test calls
  ran out while still thinking. Fix for tests: `max_tokens` 8,000 in `run_full.sh`.
- **VRAM overflow (third-party warning).** Overshooting VRAM by even 200 MB spills into Windows "shared GPU memory"; one
  user saw 60 tok/s drop to 35. Advice I recorded: close GPU-heavy apps and relaunch with `--fit-target 2048` if speed
  halves.
- **Single runs misled.** Noise of 5 to 10%, more with the emulator running. Fixed with controls on both sides.
- **RAM-short readings.** Check the engine log for "they do not fit" before quoting.
- **Port 8081 taken** by an unrelated local web server, so the router could not start and the agent apps could not
  reach the model. Stopped it; tool calls 3 of 3 through 8081 again.
- **`.cmd` files with LF line endings.** cmd.exe failed `goto <label>`; the first two launches of a switch script died.
  Fixed by converting to CRLF.
- **PolyStrata loses its conversation cache on unload.** After a picture it re-reads the whole chat (8.2 s for 21.5K
  tokens). Not fixed; the picture round trip on PolyStrata is 90 to 97 s.
- **`mlock` could not lock memory** for the fast-mode recipe; `dio` was used instead.

## Limits and open items

- Two runs per model is enough to separate 2x differences, not 5% ones; the 5 to 10% noise band applies to every pair.
- No theoretical ceiling was computed, so I cannot say how close 123 tok/s at 100K is to this card's limit.
- PolyStrata's tail skip means its output is not bit-identical to llama.cpp; quality was checked by blind grading, not
  by token-level comparison.
- The thinking cap is missing on the PolyStrata default.
- "No drafting" on llama.cpp was never rechecked on a quiet PC.

## Reproduce it

- Harness: [../scripts/bench/stage1.py](../scripts/bench/stage1.py). `check` starts the private server and lists the
  variants; `run <build> base kv16 base d1 base` runs variants with controls between them; `ext <port> <model id>
  <label> [context]` measures a running engine; `show` prints the table. It needs the `bench.py` helper on its import
  path and your own build and model paths at the top of the file.
- Full per-model set: [../scripts/bench/run_full.sh](../scripts/bench/run_full.sh) (speed twice, then the quality kits).
- Data: [../data/speed_runs.csv](../data/speed_runs.csv), one row per run per length (`context` = short, 8K, 32K, 100K,
  or 24K/80K for the 27B), with prefill, decode, the six short-chat samples, codes found, free RAM, VRAM and the board
  test. Hand-copied rows from my notebook (2026-11-22 to 23, before the harness existed, and the story test) have an
  empty `run_id` and `harness` = "llama-server timings".
