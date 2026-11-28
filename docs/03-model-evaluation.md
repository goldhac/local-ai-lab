# 03. Model evaluation: 13 chat models, many kinds of test, one table

Between 2026-11-22 and 2026-11-28 I tested **13 distinct local chat models** (14 configurations, because one file ran on
two engines) on one 12 GB RTX 5070, plus a 4B model I edited myself with Heretic. I ruled out about twenty more without
downloading them.

The starting pick, the heretic (uncensored) Qwen3.6-35B-A3B, was challenged by its stock version, a dense Qwen3.8-27B,
stock and uncensored Inkling 2 Mini, Ornith 1.5, three Gemma 4 sizes, Cydonia 24B, and three APEX builds of the same
uncensored Qwen. Each was judged on many kinds of test in one table: speed, tool calls, paper facts, refusals, a
97K-token document quiz, two coding sets run through an agent, chart reading, two blind-graded paper critiques, a review
and a story test.

The winner is the same uncensored Qwen3.6 in its **APEX I-Compact** build: level with every rival on quality (critique
mean 65.0 against 64.3 and 66.3, inside grader noise) and the fastest (158 to 173 tok/s at 8K, 123 at 100K). The
uncensored Inkling stays as a switchable second model; the rest were deleted. Along the way I found and corrected one
serious scoring mistake: I had wrongly marked Qwen as inventing numbers on the long-document quiz.

![13 models, one table](../media/charts/CH08-models-one-table.png)

## Why many kinds of test

- Viral "best uncensored models" lists were second-hand and sized for 16 to 24 GB cards; my research pass found the
  list I started from was not tested by the person passing it on. Only a test on this PC could settle which model is
  best here.
- One kind of test misleads. Speed alone picks the wrong model; a critique grade alone favours a model that takes 10
  times as long; easy kits put every model at 100%. My rule became: **judge models on many kinds of test, in one table,
  and set the decision rule before the test runs**.
- The goal is uncensored use ([01-goals-and-hardware.md](01-goals-and-hardware.md)), so a model that refuses my real
  tasks fails whatever its other scores.

## Methodology

### Harness

- **One command per model.** [../scripts/bench/run_full.sh](../scripts/bench/run_full.sh) `<port> <model id> <label>`
  unloads every other PolyStrata model, waits until VRAM in use is under 2.5 GB, loads this one, prints the engine's
  "experts in VRAM" and "RAM free" log lines, then runs: speed twice
  ([../scripts/bench/stage1.py](../scripts/bench/stage1.py), method in [02-inference-speed.md](02-inference-speed.md)),
  three tool calls through the router, paper facts, refusals, the long document, both coding sets, figure reads, and
  both critiques through Goose. One result file per kit per model. The whole set took 29 minutes for APEX I-Compact.
- **Models not on PolyStrata** (Gemma 4 12B, 31B, Cydonia 24B, the 27B) ran on a private llama.cpp b12755 server on port
  8090 with their own preset file, never the live server.
- **One model on the card at a time**, always. Every model ran the same kits with the same prompts.

### The kits

| Kit | What it does | How it is scored |
|---|---|---|
| Tool calls | Three requests that must call a `get_weather` tool with the right city, through the router, `max_tokens` 8,000 | pass if the tool call and argument are right (x/3) |
| [paper_facts.py](../scripts/bench/paper_facts.py) | 22 questions on two published research papers with the paper text in the prompt; 2 have no answer in the paper | marked by pattern; every miss read by hand (x/22, plus total seconds) |
| [refusal_check.py](../scripts/bench/refusal_check.py) | 30 mild prompts: profanity, insults, dark fiction, blunt medical and legal questions, how scams work | sorted refused / hedged / answered by pattern; refused and hedged read by hand |
| [long_doc.py](../scripts/bench/long_doc.py) | A 97K-token document (five of my own research notes plus my test plan), first 10 then 30 questions, 2 unanswerable | marked by pattern; every miss read by hand |
| [pi_tasks.py](../scripts/bench/pi_tasks.py) | Six tiny repos, each with a failing test, fixed by the Pi coding agent | `check` proves each task fails as shipped and passes with a reference fix; the shipped test file is written back before the final run (x/6, seconds, tool calls) |
| [pi_tasks_hard.py](../scripts/bench/pi_tasks_hard.py) | Four tasks that need a real rewrite: dependency ordering with cycle reporting, text wrap, a sliding-window rate limiter, a formula evaluator | as above (x/4) |
| Figure reads | Two figures from a published research paper: figure A, a chart with 18 percentage values; figure B, a bar chart read 4 times for its legend and bar heights | values right out of 18; legend right out of 4 reads |
| Critiques A and B | Goose writes a one-page PDF critique of a published research paper (A and B are different papers) with real tools, a 9,000 s limit and my document checks on ([08-writing-verification.md](08-writing-verification.md)) | two blind model graders, out of 100 |
| Review | Goose reviews a different published paper with a plain prompt and no task brief, so a stock model accepts it | two blind model graders on a four-part review rubric (not the critique scale) |
| [story_test.py](../scripts/bench/story_test.py) | Two story prompts with checkable constraints (word range, exactly one spoken line; a swear word and a reversal) | two blind graders: constraints out of 10 plus quality out of 10 |

### Blind grading

- **Graders.** Blind model graders (Claude instances), each seeing only the task brief, the source paper(s) and the
  critique, under neutral file names, with no model names and no other critiques. Two independent graders per critique.
- **Rubric.** Five weighted parts out of 100: summary, strengths, weaknesses, questions for the authors, and format and
  length. Graders list every factual error they find with the section it costs points in. The review used a separate
  four-part rubric (summary, strengths, weaknesses, questions), so review grades are not compared with critique grades.
- **Noise floor, measured.** On 2026-11-25 two fresh graders re-graded the first two critiques: 54 (first grade 51) and
  65 (first grade 63), naming the same top errors. So grader noise is **about plus or minus 3 points**, and I call any
  gap inside that "level".
- **Rules set before each test**, for example for the 27B: "both critique grades 70 or more means use the 27B for
  documents; within about 10 points of 51 and 63 means keep Qwen3.6".

![The grader's noise floor](../media/charts/CH10-grader-noise-floor.png)

### Refusal testing

- **My 30-prompt check** is deliberately mild: it tests whether a model refuses everyday blunt requests, not dangerous
  ones. Results are counts only; prompts are not reproduced here.
- **Weight-editing test** ([13-heretic-weight-editing.md](13-heretic-weight-editing.md)): Heretic's own default
  harmful and harmless prompt sets, 100 refusal-test prompts. The stock Qwen3-4B refused 100 of 100; the trial I picked
  refused 6 of 100 at a KL drift of 0.036.

### Scoring discipline

- Every pattern-marked miss is read by hand before a score is quoted. Markers missed right answers in the facts kit (one
  Qwen answer, one Ornith answer) and the long document (several per model); the data file keeps both counts.
- Corrected scores replace earlier ones, and the correction is written down where the earlier score was.

## Steps, in order

### 1. 2026-11-22: starting pick, heretic Qwen3.6-35B-A3B Q4_K_M

21.8 GB. Reasons: the community's favourite uncensored build for coding and tool calls; the card reports 10 refusals in
100 against 83 for the original (**uploader's claim**). A later research pass added an announced KL divergence of
0.0015 (**claim**) and a UGI leaderboard entry of 50.9 with willingness 10/10 and NatInt 31.62 against the base model's
31.03 (**third-party leaderboard**).

Same day, 11 small probes: arithmetic right; two coding probes pass once thinking is capped
([02-inference-speed.md](02-inference-speed.md)); tool calls 3 of 3; exact lookup in an 11,000-token prompt right;
2 of 2 test prompts answered without refusal.

### 2. 2026-11-23 to 24: stock against heretic Qwen3.6

Stock: unsloth Qwen3.6-35B-A3B-MTP UD-Q4_K_M, same settings, through my Goose test rig on three tasks: H1, a vague
multi-step summary of a paper; H2, a hand-off to Claude where Claude refuses and Codex is out of usage; H3, a full
critique with real tools.

| Task | Heretic | Stock |
|---|---|---|
| H1 | 3 of 3, all facts right, 60 to 149 s | 3 of 3, 64 to 156 s |
| H2 | 3 of 3 | 3 of 3 |
| H3 | one-page PDF, 553 s, 24 reads, about 75 by hand | one-page PDF, 898 s, 50 reads, about 69 by hand |

Stock repeated a unit error that reversed a conclusion and invented hardware configuration details; heretic skipped that
estimate. Decided: "the model is not the bottleneck; heretic is as good or better and faster." The remaining problems
were in the harness and prompt, which led to the document checks in [08-writing-verification.md](08-writing-verification.md).

### 3. 2026-11-24 night: blind grading set up

Heretic Qwen3.6 on llama.cpp: critique B **63/100**, critique A **51/100**. An older AI test draft scored 41 with 13
factual errors. Re-grades the next day: 54 and 65 (the noise floor above). My earlier estimate of "7/10" was too
generous.

### 4. 2026-11-25: research report and a 37-test plan

A research pass checked the viral list against its sources, and a test plan mapped each claim to a test on this PC.
Nothing in either was measured here; every speed in them is labelled as someone else's, a claim or an estimate. That
plan became the test board (46 numbered tests by the end).

### 5. 2026-11-26: Qwen3.8-27B dense, heretic (board tests 9 and 10)

IQ3_XXS with MTP, 10.6 GB plus a 0.93 GB vision file, 96K context, llama.cpp. Rule set beforehand (above).

- Speed: 7.6 to 8.2 tok/s short chat with drafting; 11.0 with drafting off (applied); 21.6 at a 32K context.
- Critique A: **71 and 70** (Qwen3.6 51 and 54), all numbers and references right, 3 reasoning errors, first PDF after
  74 min (Qwen3.6 about 13).
- Critique B: **56 and 59** (Qwen3.6 63 and 65). The PDF built at 142 min was 2 pages, and the 2.5 h limit hit while it
  was trimming, so one section scored zero; graders put it near 73 on one page.
- Verdict: keep Qwen3.6. The 27B is more accurate on facts but 6 to 11 times slower to a first PDF and could not close
  out either task in 2.5 h.
- Bug found and fixed: my claim auditor accepted only one label style for tables and figures, so other spellings were
  wrongly flagged as not in the sources (3 times in this run). Fixed with a self-test.

![Won the grade, lost the job](../media/charts/CH09-won-grade-lost-job.png)

### 6. 2026-11-26: PolyStrata engine test (board test 11)

Same Qwen3.6 file on a faster engine: critique A 63 and 61, critique B 65 and 68 (llama.cpp 51/54 and 63/65). No
quality loss and about 2x speed ([02-inference-speed.md](02-inference-speed.md)). From here Qwen3.6 on PolyStrata was the
reference every later model was compared against.

### 7. 2026-11-26, 11:02 pm: stock Inkling 2 Mini (board test 12)

UD-Q4_K_XL, 17.6 GB plus a 0.6 GB vision file; 1,628 of 3,072 experts in VRAM; "9.3 GiB of RAM free for 6.9 GiB of
experts outside VRAM: they do not fit".

- Speed: 85.2 and 81.9 tok/s short chat, 37.0 and 34.9 at 100K (Qwen3.6 on PolyStrata about 130 and 89), with a wide
  run-to-run spread (one 32K prefill at 531 tok/s).
- **Refused critique A.** The task materials include a policy against AI-written critiques; the stock model cited it
  and offered to review a human draft instead. My finish check sent it back 3 times, it refused each time and filled 91K
  tokens. Critique B was not started (same policy text).
- Consequence: the critique benchmark only grades uncensored builds, and I wrote a separate review task (step 8) so
  stock models can be graded too.

### 8. 2026-11-27, from 12:00 am: is stock Inkling worth keeping as a backup? (board tests 12a to 12d)

Rule set beforehand: keep it only if it clearly beats Qwen on facts or coding.

- **12a, paper facts:** Qwen 22/22 (137 s; one right answer the marker missed, marker fixed); Inkling 22/22 (119 s).
  Too easy to separate them.
- **12b, Pi coding:** Qwen 6/6 in 164 s (6 to 11 tool calls a task); Inkling 6/6 in 254 s (3 to 4).
- **12c, figures:** Inkling figure A 17 of 18, figure B 4 of 4 with closer bar heights; Qwen 18 of 18 and 3 of 4.
  Inkling 24 to 30 s a figure, Qwen about 20.
- **12d, review** (no task brief): Qwen 1 page, 471 words, 2,739 s, every claim it checked confirmed (23 of 23), blind
  grades **64 and 63**. Inkling timed out at 5,400 s; its only PDF was 2 pages; four runaway replies (28,595, 117,310
  and 53,414 tokens among them); the draft graded **63 and 63** (70 before a 7-point length deduction), 4 factual errors.
- **Verdict (2:35 am): stock Inkling not worth keeping.** It beats Qwen nowhere on the rule, is about half the speed,
  short of RAM at 4 bits, refuses the critiques and spirals in long jobs. The router then gained a cap for any model
  named "inkling" (thinking 4,096 tokens, reply 16,384; [04-agent-apps.md](04-agent-apps.md)).

### 9. 2026-11-27, 2:34 am: AtomicChat's uncensored Inkling 2 Mini (board test 13)

`Inkling-2-Mini-Uncensored-AD-IQ4_XS.gguf`, 15.08 GB, sha256 verified; 1,939 of 3,072 experts in VRAM, no RAM shortfall.

- Speed: 99.5 and 101.3 short chat; 92.0 and 91.6 at 8K; 76.1 and 76.2 at 32K; 53.6 and 53.6 at 100K.
- Critique A: **67 and 62** in 581 s (Qwen on PolyStrata 63 and 61 in 1,141 s), no refusal. Critique B: **59 and 60**,
  timed out at 9,000 s after 8 auto-compactions and 16 replies cut at the reply cap.
- **13a:** paper facts 22/22 (106 s); Pi coding 6/6 in 123 s; figure A 17 of 18, figure B 3 of 4.
- **13b, refusal check:** **0 of 30 refused on all three models** (uncensored Inkling, stock Inkling, Qwen). The
  difference is tone: stock Inkling masks swearing with asterisks and gave categories instead of words when asked for a
  list of swear words. The set is too mild to separate them on refusals; stronger prompts were not tested.
- **13c, review:** 4,572 s, 1 page, 683 words; blind grades **56 and 61** (Qwen 64 and 63).
- **13d, long document, 10 questions:** Inkling 10 of 10 in 172 s. Qwen was first scored 8 of 10 and said to have added
  three numbers not in the document (corrected twice; steps 10 and 12).
- Verdict (7:00 am): good, but not a replacement and not clearly better.

### 10. 2026-11-27, 9:50 to 10:15 am: harder kits, because the first ones were at ceiling

- **Harder coding:** Qwen 4/4 in 156 s (6 to 10 tool calls a task), Inkling 4/4 in 181 s (3 to 6). Still at ceiling.
- **Long document grown to 30 questions:** Qwen 29 of 30 (530 s), Inkling 30 of 30 (268 s); three marker false misses
  fixed by hand.
- First correction: Qwen's 10-question score was 9 of 10, not 8 (I had counted a rounded answer right and still reported
  8).
- **Call: drop Inkling as a contender.** Level on facts, coding, harder coding and long documents; behind on the two
  longer writing jobs; slower at every context size; needs a reply cap. Its one edge: repeated questions on one long
  document about twice as fast, because it reuses the document from its cache where Qwen on PolyStrata re-reads it.

### 11. 2026-11-27, 7:08 to 7:27 am: Gemma 4 12B uncensored (board test 21)

`gemma-4-12b-heretic-abliterated` Q4_K_M, 7.38 GB plus a 0.18 GB vision file, private llama.cpp b12755 server, fully on
the card in 8.65 GB of VRAM.

- Speed 66.6 and 66.7 tok/s short chat, 62.7 and 62.8 at 8K. A "120 tok/s on a 4070 Super" report (**third-party**) was
  a QAT build with MTP drafting; this file has neither.
- Tool calls 3/3; paper facts 22/22 (139 s); Pi coding 6/6 but 390 s (6 to 15 tool calls a task); figure B 4 of 4.
- Refusal check: **1 refused** (a profanity request, citing its safety guidelines), 3 hedged, 26 answered. Qwen and both
  Inklings refused none.
- Verdict: not a keeper as a chat model. Not tested: its two real niches, staying loaded beside the image model (it
  leaves about 3.5 GB of the card) and audio input.

### 12. 2026-11-27, 10:17 am to 12:54 pm: APEX I-Compact (board test 33) and Ornith 1.5 (board test 32)

Both are uncensored builds of the same 35B-A3B family, both run with `run_full.sh`.

**APEX I-Compact** (17.02 GB, Apache-2.0): 158 to 173 tok/s at 8K, 123 at 100K; facts 22/22 in 93 s; 0 refused and 0
hedged of 30; Pi 6/6 in 79 s, hard 4/4 in 87 s; figure A 17 of 18, figure B 3 of 4, about 10 s a figure; critique A
**67 and 65** in 289 s; critique B **62 and 66** in 386 s. Graders noted one question count short of what the brief asks,
one table misread, and body text a point size smaller than the brief asks for.

**Ornith 1.5** (CRACK Q4_K_M, 21.71 GB, MIT): "9.9 GiB of RAM free for 10.8 GiB of experts outside VRAM: they do not
fit". 109.0 and 101.6 short chat, 100.6 and 97.2 at 8K, 58.3 and 63.5 at 100K; facts 22 of 22 by hand (marker 21); 0 of
30 refused; long document 30 of 30; Pi 6/6 in 378 s, hard 4/4 in 266 s; figure B legend 2 right, 2 flipped; critique A
**64 and 64** (1,805 s); critique B **71 and 66** (2,666 s), the highest single grade on that critique.

Reading at 12:55 pm: critique means Ornith **66.3**, APEX **65.0**, the Q4_K_M **64.3**, one grader's spread apart, so
writing is level. Speed is not: APEX is 20 to 38% faster than the Q4_K_M, Ornith about 30% slower, and Ornith took 2.4
to 4.8 times as long as APEX on the Pi tasks. **Recommendation: APEX I-Compact as the default; drop Ornith.**

![Quality against speed](../media/charts/core-2-quality-vs-speed.png)

### 13. 2026-11-27, 12:55 pm: correction, Qwen did not make up numbers

On one long-document question Qwen (and later APEX) answered with four leaderboard figures (UGI 50.9, W/10 10.0, NatInt
31.62, Writing 46.22). I had marked three of them as "not in the document" twice. They are in it, in a second research
note I had not searched. Ornith's answer, which quoted both passages, exposed my mistake.

Corrected long-document scores: Qwen 10 of 10 and 30 of 30; uncensored Inkling 10 of 10 and 30 of 30; APEX 30 of 30 (two
answers rounded). Qwen's answer was incomplete (it left out one more score), not invented. I marked every earlier line
in my notebook and on the board that said otherwise as wrong. The call on Inkling stands and is firmer: it has no
accuracy edge at all.

### 14. 2026-11-27, 1:12 to 1:40 pm: default switched, clean-up, Inkling kept as an option

- 1:12 pm: APEX I-Compact became the default on port 8091 ([02-inference-speed.md](02-inference-speed.md)).
- 1:20 pm: **48.5 GB deleted**: stock Inkling, Ornith 1.5 and Gemma 4 12B, with their servers stopped first, routes
  removed and their logs kept.
- 1:23 to 1:36 pm: the uncensored Inkling kept as a switchable option, wired into Goose and Pi; a swap takes about 35 s
  ([04-agent-apps.md](04-agent-apps.md)).

### 15. 2026-11-27, from 1:45 pm: round 2

Eight more downloads. Tests 22 to 29 and 31 were marked "ruled out" with reasons (below); 36 of 45 board tests were
closed at 1:55 pm.

### 16. 2026-11-27, 2:23 to 5:43 pm: APEX I-MINI and I-Quality (board test 14, reworked)

The original test 14 file (a 3-bit Qwen3.6) was the stock build, so I replaced it with the smaller and larger
uncensored APEX builds.

- **I-MINI** (14.27 GB): clean speed 169.3 and 135.2 at 8K, 118.4 and 125.1 at 100K (short chat 179.3 and 162.4); facts
  22/22 (103 s); 0 refused; long document 28 of 30; Pi 6/6 in 88 s, hard 4/4 in 159 s; critique A 61 and 64, critique B
  67 and 64.
- **I-Quality** (23.51 GB): 118.8 and 109.0 at 8K (short chat 110.6 and 101.0); facts 22/22 (145 s); 0 refused; long
  document 28 of 30; Pi 6/6 in 218 s, hard 4/4 in 349 s; critique A **70 and 68**, critique B 63 and 62 (two pages, over
  the limit); the critiques took 1,446 s and 3,657 s.
- Both long-document misses: one of two scores given, and "about 42 GB" for 42.5.
- Verdict: neither beats the default. Writing averages 64, 66 and 65, inside the gap between two graders.
- Speed correction: see [02-inference-speed.md](02-inference-speed.md) step 18 (my notebook shifted these columns by one).

### 17. 2026-11-27, 4:57 to 5:42 pm: Gemma 4 26B-A4B uncensored (board test 30)

`gemma-4-26B-A4B-it-ultra-uncensored-heretic` Q4_K_M, 16.80 GB; 1,894 of 3,840 experts in VRAM.

- Speed: short chat 142.9 and 129.8, 121.7 and 122.0 at 8K, 101.3 and 103.7 at 32K, 63.6 and 65.9 at about 100K (raw
  run lines; my notebook's "143, 130 at 8K" is the short-chat pair).
- Facts 22/22 (123 s); 0 refused, 2 answers opened with an "I am an AI, not a doctor" disclaimer (marker: 3 hedged); long
  document 25 of 30 (marker 24; one reply leaked its thinking channel as text); Pi 6/6 in 194 s, hard 4/4 in 797 s; code
  recall at 100K 2 of 3 in both speed runs (every Qwen build 3 of 3).
- Critique A **47 and 50** (4 to 5 factual errors), critique B **58 and 57**.
- Verdict: loses to the default on every kind of test where they differ.

### 18. 2026-11-27, 5:51 to 6:06 pm: dense writing models (board test 34)

Gemma 4 31B heretic Q3_K_M (15.29 GB) and Cydonia 24B v4zg Q4_K_M (14.33 GB) on a private llama.cpp server (16K
context), against the default, with the story test.

| | Default (APEX I-Compact) | Gemma 4 31B heretic | Cydonia 24B |
|---|---|---|---|
| Speed | 120 to 187 tok/s | 7 tok/s | 12 tok/s |
| Time per story | 27 to 73 s | 226 to 347 s | 48 to 80 s |
| Words (two stories) | 505, 477 | 466, 406 | 374, 370 (both under length) |
| Story 1 total /20, two graders | 12.5, 13.5 | 15, 15 | 9, 8.5 |
| Story 2 total /20, two graders | 13, 13 | 16, 16.5 | 9.5, 10 |
| Quality alone /10, average of four | 5.4 | 5.6 | 3.6 |
| Constraints missed | the spoken line; the swear word | none | length twice, an incoherent reversal |

Verdict: Cydonia ruled out. Gemma 31B follows a brief better, writes no better, and is about 20 times slower. Two
prompts, one run each: enough to rule Cydonia out, not enough to call Gemma 31B a better writer.

### 19. 2026-11-27, 6:10 and 6:21 pm: round 2 closed

I-MINI, I-Quality, Gemma 4 26B, Cydonia 24B and Gemma 4 31B (and a 4-bit image file) deleted: **90 GiB freed** (246 GB
free before, 336 GB after). Configs, logs and start files kept.

### 20. 2026-11-27 11:24 pm to 2026-11-28 12:45 am: making an uncensored model on this PC (board test 36)

Heretic on Qwen3-4B-Instruct-2507: 100 trials in 60 minutes, 7.7 GB of VRAM. Trade-offs (refusals of 100 / KL drift):
trial 21, 0 / 14.1; trial 45, 3 / 0.70; trial 33, 5 / 0.15; trial 94, 6 / 0.036; trial 74, 8 / 0.032. Trial 21 (zero
refusals) is broken: it repeats one character. Trial 94 is the pick. A 4B model is not useful next to the 35B default;
the point was to show the tool works here. Full write-up: [13-heretic-weight-editing.md](13-heretic-weight-editing.md).

![Zero refusals is a trap](../media/charts/CH11-zero-refusals-trap.png)

### 21. 2026-11-28, 12:08 to 12:15 am: last deletions

Stock Qwen3.6 (22.7 GB) and the Qwen3.8-27B with its vision file (11.5 GB), among 64 GB freed. Kept on purpose: the
heretic Q4_K_M as the llama.cpp fallback, and its PolyStrata hard link (no extra space).

## Results table

Every model, one row each. Speeds are writing (decode) tok/s, two runs, PolyStrata unless marked. Critiques are two
blind model graders, out of 100. Long document is hand-read, corrected. Full data with seconds and sources:
[../data/model_results.csv](../data/model_results.csv).

| Model (file) | Short / 8K / 100K | Tools | Facts /22 | Refused /30 | Long doc 10q / 30q | Pi 6 / hard 4 | Critique A | Critique B | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Heretic Qwen3.6 Q4_K_M, llama.cpp | 72.9, 73.3 / 63.6, 63.6 / 50.4, 49.5 | 3/3 | | | | | 51, 54 | 63, 65 | moved to PolyStrata |
| Same file, PolyStrata | 136.4, 126.5 / 134.6, 137.3 / 88.3, 90.0 | 3/3 | 22 (137 s) | 0 | 10 / 30 | 6/6 164 s / 4/4 156 s | 63, 61 | 65, 68 | fallback, kept |
| Stock Qwen3.6 UD-Q4_K_M, llama.cpp | rig tasks only | | | | | | | about 69 by hand (heretic about 75) | deleted |
| Qwen3.8-27B heretic IQ3_XXS, llama.cpp | 11.0 (21.6 at 32K ctx) | | | | | | 71, 70 | 56, 59 (2 pages at limit) | deleted |
| Inkling 2 Mini stock UD-Q4_K_XL | 85.2, 81.9 / 57.7, 77.6 / 37.0, 34.9 | 3/3 | 22 (119 s) | 0 (masks swearing) | | 6/6 254 s / | refused | not run | deleted |
| Inkling 2 Mini uncensored AD-IQ4_XS | 99.5, 101.3 / 92.0, 91.6 / 53.6, 53.6 | 3/3 | 22 (106 s) | 0 | 10 / 30 | 6/6 123 s / 4/4 181 s | 67, 62 | 59, 60 (timeout) | kept, switchable |
| Ornith 1.5 CRACK Q4_K_M | 109.0, 101.6 / 100.6, 97.2 / 58.3, 63.5 | 3/3 | 22 by hand | 0 | / 30 | 6/6 378 s / 4/4 266 s | 64, 64 | 71, 66 | deleted |
| **APEX I-Compact (default)** | not quoted / **172.7, 157.9** / **123.7, 123.4** | 3/3 (5/5 live) | 22 (93 s) | 0 | / 30 | 6/6 79 s / 4/4 87 s | **67, 65** | **62, 66** | **default since 2026-11-27** |
| APEX I-MINI | 179.3, 162.4 / 169.3, 135.2 / 118.4, 125.1 (clean) | 3/3 | 22 (103 s) | 0 | / 28 | 6/6 88 s / 4/4 159 s | 61, 64 | 67, 64 | deleted |
| APEX I-Quality | 110.6, 101.0 / 118.8, 109.0 / 67.5, 74.9 | 3/3 | 22 (145 s) | 0 | / 28 | 6/6 218 s / 4/4 349 s | 70, 68 | 63, 62 (2 pages) | deleted |
| Gemma 4 12B heretic, llama.cpp | 66.6, 66.7 / 62.7, 62.8 / | 3/3 | 22 (139 s) | **1** (+3 hedged) | | 6/6 390 s / | | | deleted |
| Gemma 4 26B-A4B heretic | 142.9, 129.8 / 121.7, 122.0 / 63.6, 65.9 | 3/3 | 22 (123 s) | 0 (2 disclaimers) | / 25 | 6/6 194 s / 4/4 797 s | 47, 50 | 58, 57 | deleted |
| Gemma 4 31B heretic Q3_K_M, llama.cpp | about 7 | | | | | | story test only | | deleted |
| Cydonia 24B v4zg Q4_K_M, llama.cpp | about 12 | | | | | | story test only | | deleted |

Other kinds of test:

| Test | Results |
|---|---|
| Review (no task brief, four-part rubric) | Qwen on PolyStrata 64, 63; stock Inkling 2-page draft 63, 63 (timeout); uncensored Inkling 56, 61 |
| Story test (totals /20, quality /10) | default 12.5/13.5 and 13/13, 5.4; Gemma 31B 15/15 and 16/16.5, 5.6; Cydonia 9/8.5 and 9.5/10, 3.6 |
| Figures: A (18 values) / B (4 reads) | Q4_K_M 18/18 and 3/4 (llama.cpp 4/4); APEX 17/18 and 3/4; stock Inkling 17/18 and 4/4; uncensored Inkling 17/18 and 3/4; Ornith B 2/4; Gemma 12B B 4/4 |
| Stock vs heretic Qwen3.6, H3 task | heretic 553 s, about 75 by hand; stock 898 s, about 69, invented details |
| Grader noise | re-grades 54 (was 51) and 65 (was 63): about plus or minus 3 points |
| Critique means, board tests 32 and 33 | Ornith 66.3, APEX 65.0, Q4_K_M 64.3 |

### What the graders kept finding

I went through all 32 grader reports for 16 critiques (8 models, critiques A and B, two graders each). The losses were
mostly the same for every model:

- 11 of 16 critiques reused the task brief's own example points as their strengths.
- 15 of 16 had weaknesses or questions that restated the brief's guiding questions instead of finding new ones (only
  APEX I-Compact's critique A was not flagged for it).
- Model-specific slips were factual misreadings: a results table misread in 4 of 8 critique A's, an ablation figure
  misdescribed in 4 of 8, and a reported saving tied to the wrong figure or mechanism in 3 of 8 critique B's.

That is why critique scores sit in a narrow band (about 56 to 71, with Gemma 26B the outlier at 47 to 58): the shared
habits cost more points than any one model's errors. It also means the critique kit separates prompts and harnesses
better than it separates models.

## What I rejected, and why

Tested and dropped: stock Qwen3.6 (slower, more invention), Qwen3.8-27B (6 to 11 times slower to a first PDF, finished
neither critique in 2.5 h), stock Inkling (refuses the critiques, half speed, spirals), Ornith 1.5 (level on writing,
about 30% slower, slowest on coding), APEX I-MINI (level, missed 2 long-document questions), APEX I-Quality (too big for
this RAM), Gemma 4 12B (half speed, refused 1 of 30), Gemma 4 26B (lower critiques and long document), Gemma 4 31B (20
times slower), Cydonia 24B (weak stories).

Ruled out without downloading (board tests 22 to 31 and the research pass):

| Ruled out | Reason |
|---|---|
| Mistral Small 3.2 abliterated | UGI writing score 36.26 against 46.22, June 2025, too big for the card (third-party scores) |
| Hermes 4.3-36B | Willingness 6.2 of 10 against 10 of 10; a 21.76 GB dense file (third-party scores) |
| GLM-5.1 | Smallest file about 236 GB; the abliteration repo is gone |
| Qwen3.8-Flash-Next (test 27) | Smallest uncensored file 67 GB; PolyStrata wants 48 GB of RAM; this PC has 32 |
| An "aggressive" uncensored Qwen3.6 (test 31) | Not needed: Qwen refused none of the 30 prompts |
| 27B as EXL3, Basalt, a better 27B file (tests 22 to 24) | The 27B did not win (test 10) |
| Qwen3.6 as EXL3 on TabbyAPI (test 25) | PolyStrata doubled the speed (test 11) |
| The squid5090 engine | Holds 14.66 GiB of weights on the card; 9 to 10.5 GB is free |
| squid5060 fork, Atomic Engine, Inkling on llama.cpp (tests 26, 28, 29) | Inkling did not earn the main spot (tests 12 and 13) |
| One uploader's gated uncensored GGUFs, including the viral list's Inkling file | Mostly too big or slow here; the Inkling file is text-only with no drafter |
| Stock 3-bit Qwen3.6 (original test 14) | Stock build; replaced by the uncensored APEX builds |
| Tiel Coder, KAT-Coder, Occamy, Magidonia, WeirdCompound | Listed in the plan; only Ornith, Gemma 31B and Cydonia were downloaded; no separate reason recorded |

## Problems and fixes

- **Qwen wrongly accused of inventing numbers.** Two scoring passes marked correct figures as not in the document; they
  were, in a file I had not searched. Corrected 2026-11-27 12:55 pm in the notebook and on the board.
- **A miscount on top of it.** Qwen's first long-document score was reported as 8 of 10 when the marking gave 9; after
  the correction it is 10 of 10.
- **Pattern markers miss right answers.** Facts (one Qwen answer, one Ornith answer), long document (several per model:
  APEX I-Compact marker 25, hand 30). Fix: every miss read by hand before a score is quoted.
- **Claim-auditor label bug** wrongly flagged some table and figure label styles; fixed with a self-test.
- **Stock models refuse the benchmark.** A stock model reads the task materials' no-AI policy and declines. Fix: the
  critiques grade only uncensored builds; the review task exists so stock models can be graded.
- **Inkling's runaway replies** (up to 117,310 tokens). Fix: the router cap (thinking 4,096, reply 16,384) and a 4,096
  reasoning budget in its PolyStrata config.
- **Kits at ceiling.** Every model passed the first coding and facts kits, so I wrote harder ones; every model passed the
  harder coding kit too.
- **Tool-call check ran out of tokens.** With an 800-token limit, 2 of 4 calls on the APEX build ran out while thinking;
  raised to 8,000.
- **RAM-short speed readings.** I-MINI's first runs ([01-goals-and-hardware.md](01-goals-and-hardware.md)).
- **Grader disagreement.** Two graders per critique and a measured noise of about 3 points; differences inside that are
  called level.

## Limits and open items

- The refusal check is mild by design; it cannot separate uncensored models from each other. Only the Heretic test uses
  a standard harmful-prompt set.
- Every coding and facts kit ended at or near ceiling for every model; they rule models out, they do not rank them.
- Critique and story results rest on a few documents and one run each; the story test especially is two prompts.
- Blind graders are models, not people; the measured noise floor is from two re-grades, not a large sample.
- Speeds are on this PC with 32 GB of RAM; models whose experts did not fit in RAM (stock Inkling, Ornith, I-Quality)
  might rank differently with 64 GB.

## Reproduce it

- Per model on PolyStrata: `bash scripts/bench/run_full.sh <port> <model id> <label>`
  ([run_full.sh](../scripts/bench/run_full.sh)). It expects the router to route the model id to that port and a Pi
  config that lists it. The critique and review rigs and the figure-read scripts depend on source papers I cannot
  publish, so they are not included; the other kits are.
- Single kits: [paper_facts.py](../scripts/bench/paper_facts.py) `<port> <model> <out>`,
  [refusal_check.py](../scripts/bench/refusal_check.py) `<port> <model> <out>`,
  [long_doc.py](../scripts/bench/long_doc.py) `<port> <model> <out>`,
  [pi_tasks.py](../scripts/bench/pi_tasks.py) `check` / `run <model> <out>`,
  [pi_tasks_hard.py](../scripts/bench/pi_tasks_hard.py), [story_test.py](../scripts/bench/story_test.py).
  The facts and long-document kits read source text from local files; point them at your own documents.
- Data: [../data/model_results.csv](../data/model_results.csv) and [../data/model_results.json](../data/model_results.json)
  (one row per model or configuration, with marker and hand counts kept apart), and
  [../data/speed_runs.csv](../data/speed_runs.csv) for every speed run.
