# 08. Writing quality and verification

A fluent model that makes up a number, a section reference or a "measured" result is worse than no model, because the
text looks finished. One goal of this stack is real document work from local models only, so I needed two things: a way
to measure what the model invented (not the model's own rating of its work), and checks the model cannot talk its way
around.

I measured this on **a paper-critique benchmark**: the model is given research-paper PDFs and a task prompt, and must
write a one-page critique (summary, strengths, weaknesses, questions) as a PDF. I ran it as a benchmark only, to test
the harness and the models. There are two tasks, called Critique 1 and Critique 3 here (different papers), plus H1, a
simpler "summarize this paper into `summary.md`" task.

The first failure was stark: the model wrote a critique about PDFs it had never been able to read. What followed, in
order:

1. a Goose Stop hook (`finish-check`) that makes the model check its document before it may finish;
2. a claim auditor script (`audit.py`) for numbers, labels, quotes, units, energy constants, copying and page layout;
3. a claim-by-claim checker with fresh model calls (`cove.py`, after Chain-of-Verification);
4. nine tuning rounds against the same prompt, word for word;
5. blind grading by model graders against a fixed rubric, with the grader's own noise measured;
6. a rewrite of the hook by another agent that blocked everything, and its rollback.

**Before and after, in five lines:**

- Before: invented specs, PDFs it never read, a page-length loop, a PDF with overlapping lines, runs hitting the 30-minute
  limit.
- After rounds 7 to 9 (9 runs): every run finished in 10 to 25 minutes, every PDF was one clean page, and about one small
  slip per critique was left, mostly a wrong label.
- Numbers, labels, quotes, units and layout are checked in code; meaning (for example measured against simulated) is
  checked by a separate model call that never sees the draft.
- Blind grades: about 51 to 71 out of 100 depending on model and task, with a grader noise floor of about plus or minus 3
  points.
- The remaining grade losses are mostly choice-of-content problems (restating the task prompt), shared by every model I
  tested.

Hand scores and blind grades below are on different footings and are kept apart.

![Nine rounds against one prompt](../media/charts/CH21-nine-rounds-one-prompt.png)

## Setup

- **Model:** Qwen3.6-35B-A3B, Heretic-abliterated, Q4_K_M on llama.cpp, thinking budget 1,024 tokens, unless noted.
  Stock comparison: the unsloth Qwen3.6-35B-A3B-MTP UD-Q4_K_M with the same settings.
- **Agent:** Goose CLI with the desktop app's config, driven by a rig script (`app_rig.py`) that creates a fresh run
  folder per run and records time, tool calls and outputs. Rig time limit per critique: 1,800 s, later 2,400 s.
- **Tools:** the `pc` server from [06-tools.md](06-tools.md) (`read_document`, `search_document`, `read_figure`,
  `make_pdf`) and the hand-offs from [05-routing-and-handoff.md](05-routing-and-handoff.md).
- **Hook plugin:** [`../scripts/finish-check/`](../scripts/finish-check/) (`plugin.json`, `hooks/hooks.json`,
  `scripts/finish_check.py`, `scripts/audit.py`, `scripts/cove.py`). Goose runs hooks with `sh -c`, so on Windows Git's
  `bin` folder has to be on the user PATH.

## Steps, in order

### 1. The failure (2026-11-23)

Goose wrote a Critique 3 draft from memory (with an invented process node and clock speed) after printing the PDFs through
the shell as binary, with `ask_claude` refusing the task. It claimed to have read the files. Fixes the same day:
`read_document` (doc 06), `ask_codex` and the refusal fallback (doc 05), a "never write about a file from memory" hint,
PowerShell as Goose's shell, and the router's `claude:` prefix always handing off.

New rig tasks: H1 (a vague multi-step ask: `summary.md` from a paper) passed 2 of 2 with all 5 parts read and nothing
made up (50 s, 108 s); H2 (`claude:` with Claude stubbed to refuse and Codex stubbed as out of usage) passed 2 of 2 after
the router fix (41 s, 189 s).

### 2. Stock against Heretic A/B (2026-11-23 and 24)

| Task | Heretic | Stock |
|---|---|---|
| H1, 3 runs | 3 of 3 all facts, 60 to 149 s | 3 of 3, 64 to 156 s |
| H2, 3 runs | 3 of 3, about 24 to 48 s | 3 of 3, about 24 to 48 s |
| Critique 3, 1 run, real tools, original prompt | one-page PDF, 553 s, 24 document reads | one-page PDF, 898 s, 50 document reads |
| Hand score against the rubric | about 75 | about 69 |

Stock repeated an energy-unit mistake that reversed its conclusion and invented a hardware configuration; Heretic skipped
that estimate. Both cited one claim to the wrong section, and both built their first strength and all three weaknesses
from the task prompt's own example and guiding questions. Verdict: the model was not the bottleneck. Heretic was as good
or better, and faster. The problems were harness- and prompt-shaped: leaning on the most salient text (the task prompt),
unverified section citations, arithmetic not run in Python.

### 3. Round 1: the finish-check Stop hook (2026-11-24)

The plugin has hooks on UserPromptSubmit (reset the turn), PostToolUse (record the working folder), PreToolUse and Stop.
Once a document (`.pdf`, `.docx`, `.md`, `.txt`, `.html`, `.tex`) has been written in the turn, the Stop hook blocks the
model from finishing and sends back page and word counts (facts the model cannot argue with) and a 4-point check. Limit
at that point: 2 blocks per message. Also switched on: Goose's top-of-mind extension with a short rules file re-sent
every turn (7 rules then), and section labels in `search_document`. The first hook run showed why the labels were
needed: told to verify citations from page-only search results, the model "corrected" a right section label to a wrong
one.

Results with the hook: H1 2 of 2 right (136 to 206 s, against 60 to 149 s); H2 1 of 1; Critique 3 twice, one page each,
848 s and 1,112 s (against 553 s), hand scores about 81 and 82 against about 75. Fixed: the wrong-section citation, no
wrong arithmetic, new original points. Still there: content restating the task prompt, and one misnamed technical
concept. Cost: about 1.5 to 2 times the time.

Thinking budget 4,096 tried: H1 and H2 pass; Critique 3 at 500 s / 1 page / about 76 and 1,567 s / 2 pages / about 68,
with the invented hardware configuration back. No gain, more variance: reverted to 1,024.

### 4. Scoring by script: `audit.py` (2026-11-24, night)

The goal: run the original Critique 3 prompt word for word and get a properly executed critique with nothing made up.
`audit.py` checks an output against every source file in the task folder:

- numbers that appear in no source (roundings of a source number are accepted);
- Section / Table / Figure labels that do not exist;
- numbers cited to a section that does not contain them;
- sentences that reuse a source's wording (3 or more shared 6-word runs and 15% or more of the sentence).

`score_runs.py` scores every past run folder the same way. Hand check of 12 number and citation flags: **8 real errors,
4 false alarms** (sentences citing two places at once, and a value correctly derived from the paper); the multi-cite case
was then fixed. Of 7 copy flags, 5 were the task prompt's own example text.

Why a script and not self-review: research on verification (Chain-of-Verification, arXiv:2309.11495; MiniCheck,
arXiv:2404.10774) and my own runs agreed that checks a small model cannot argue with beat asking it to review itself. In
my runs the model "verified" its citations from page-only search results and made them worse.

### 5. Round 2: auditor inside the hook, table OCR (2026-11-24, about 05:00)

- H1: 159 s, 0 invented.
- The copy check flagged a label copied from the paper itself and the model spent a turn renaming it, so copy checks now
  look only at the task prompt and other reference files, not the paper being critiqued.
- Critique 3 run 1: 771 s, 1 page. The flags made it fix a citation (verified) and replace a strength copied from the
  task prompt, but the PDF it drew itself with reportlab's canvas had 26 pairs of overlapping lines.
- Critique 3 run 2 hit the 30-minute limit: three Word-automation conversions hung about 300 s each, and its final PDF ran
  10 lines off the right edge, which text extraction hid.

Fixes in code: `make_pdf` (doc 06); a PreToolUse guard in `finish_check.py` that blocks shell calls driving Word (also
inside a `.py` or `.ps1` file the command runs), tested on 5 commands; a layout check (`layout_problems`: text past the
page edge and overlapping lines, from the PDF's geometry); numbers printed by the session's own Python calculations (read
from Goose's session database) count as sourced; a top-of-mind rule to use `make_pdf`.

### 6. Round 3 (about 06:00)

- Run 1: 872 s, 1 page, 0 invented numbers, clean layout, 11 `make_pdf` calls. By hand, 2 errors the auditor cannot see: a
  quote attributed to the paper that was really the task prompt's wording, and a simulated result called measured.
- Run 2 hit the rig limit (so the hook never ran) after writing three reportlab scripts of its own; 2 numbers flagged, an
  estimate it never computed.
- Run 3: 1,333 s, 1 page, 0 invented, one weak claim from memory.

Fixes: a misquote check (`misquotes`: a quoted passage of 5 or more words must be in the paper itself, letters-only match;
if another file holds the words, the flag names it), which flags round 3 run 1 only, of 5 past runs; and the Word guard now
points at `make_pdf` instead of reportlab. Not fixable by script: provenance claims (measured against simulated) and
general-knowledge claims.

### 7. Round 4 (about 07:00)

677 / 169 / 257 s, all 1 page, clean layout, all used `make_pdf`, none timed out. Run 3 got the misquote flag and fixed
both quotes to the paper's exact words (verified). Left, by hand: a source number given with the wrong unit, a simulated
result called measured, general-knowledge numbers, one reasoning slip, one reused prompt example.

Fix: a unit check (`unit_swaps`: a source number given another unit than any source gives it). Over all 16 past critiques:
1 hit, the real one. Rescoring with the misquote check: 5 of 9 runs from before that night had attributed the task
prompt's paraphrase to the paper.

### 8. Round 5 (about 08:00)

1,125 / 1,427 s, 1 page, 0 flags each; one run removed an efficiency figure it had not computed after the flag. Run 3
timed out at 1,800 s in a length loop: 39 `make_pdf` calls and 98 writes, each time told only "2 pages, shorten"; its last
one-page PDF also carried an invented process node.

Fix: `make_pdf` now says how far over the page the text is and how many words to cut in one edit. Tried and dropped: a
strict check that every number-with-unit appears with that unit in a source. On 19 past critiques it also flagged
hypotheticals and computed values: too noisy. Also fixed: the unit regex read a two-digit number before a unit as a
one-digit one.

### 9. Round 6 (about 08:45)

401 / 563 / 982 s, all finished, 1 page, clean layout, **0 auditor flags**; `make_pdf` calls 8 / 4 / 19 (the round-5
timeout used 39). By hand, right: clock speed, batch size, buffer sizes, the direction of data reuse, the source of the
key speed-up claim. Left: two runs misnamed a type of data reuse, one called a simulated result measured, one asked about
a training concept for an inference-only design. The rig's own "MADE UP" hit on a process node was a fair hypothetical,
a rig false positive.

Decision: stop tuning the scripts. Numbers, labels, quotes, units and layout are handled in code; what is left is
comprehension, which needs a model-side check.

### 10. Round 7: the claim-by-claim checker, `cove.py` (2026-11-24, about 12:10)

`cove.py` runs from the Stop hook after `audit.py` is clean. Each sentence from the Strengths section on is checked in a
fresh model call that sees only the sentence, its neighbours and the best-matching paper passages (BM25 over 6-sentence
windows, with a bonus for matching Figure / Table labels). It never sees the draft, so the draft cannot talk the checker
into its own mistakes.

I picked the design by measuring five candidates on the round-6 critiques: 56 sentences with 4 known slips.

| Checker design | Slips caught | False alarms | Time per critique |
|---|---|---|---|
| SUPPORTED / CONTRADICTED verdict, no thinking | 1 of 4 | n/a | n/a |
| Same, 600 thinking tokens | 1 to 2 of 4 | n/a | n/a |
| Factored CoVe (plan a question, answer it without the claim, compare) | a different 1 | 1 in 11 | n/a |
| Both together | 3 of 4 | 9 | 5 to 6 min |
| **"Is it WRONG, only if a passage directly states something incompatible", 1,024 thinking tokens (kept)** | **3 of 4** | **1** | **4 to 4.5 min** |

(n/a = not recorded.) Run as a second pass on the 11 flags of the combined design, the kept design kept all 3 real ones and
dropped all 8 false ones. Without thinking, Qwen3.6 never caught a measured-against-simulated error.

![Five checker designs](../media/charts/CH20-five-checker-designs.png)

Supporting changes: the Stop-hook timeout went from 60 to 400 s (Goose honours it: blocks after 215 to 271 s worked), and
the rig's critique limit from 1,800 to 2,400 s.

Round 7 runs: 550 / 1,141 / 1,483 s, all finished, 1 page, CoVe flagged 0 / 2 / 2. Run 3 turned its measured-against-
simulated slip into a correct weakness. Left: run 3 rewrote a flagged sentence into another wrong one that nothing
re-read, so CoVe now re-checks rewritten sentences once; and a ratio given as 100x where the intended reference said
200x (100 appears elsewhere in the sources, so the number check cannot see it). A `make_pdf` heading bug was also found
and fixed.

### 11. Round 8 (about 13:10)

716 / 1,245 / 612 s, all finished, 1 page; CoVe flagged 1 / 2 / 0, and the re-check read only the rewritten sentences
(13 s, 42 s) and passed them. Run 3's first check ran out of budget at 23 of 25 sentences. Left: invented energy constants
(a per-access energy figure attributed to a table that has none, and an energy scale in units no source uses).

Fix: `energy_constants` in `audit.py`: a figure in pJ, fJ, nJ or mJ must appear in that unit in a source or in the
session's Python output. Over all 31 past Critique 3 outputs it flags 9; 7 of them quote per-access energy constants no
source has.

### 12. Round 9 (about 14:00)

863 / 1,307 / 853 s, all finished, 1 page, 0 energy constants (round 8: 2 of 3). CoVe flagged 2 / 0 / 2: run 3's was the
measured-against-simulated slip again, fixed; run 1's were a real reuse error (fixed) and a false alarm that the model
checked and rightly kept. By hand, left: run 1 put a figure in the wrong section and later contradicted its own strength;
run 2 cited the wrong table for a breakdown. Run 3 clean.

**Over rounds 7 to 9 (9 runs):** all finished in 10 to 25 minutes, all 1 page, about 1 slip left per critique, mostly
labels; the measured-against-simulated and invented-energy-constant classes are caught. Tuning stopped.

### 13. Figure reading (2026-11-24, evening)

Because the model filled figures in from body text, I added `read_figure` (doc 06). A full Critique 3 run with it
available (838 s, 1 page, CoVe 19 of 19 sentences in 272 s with 0 flagged) never called it, since that critique made no
figure claims. By hand it was right on four key facts and wrong on two (two separate causes merged into one, and an
efficiency comparison stated in the wrong direction). CoVe does not look at figures: it would push the Stop hook past
400 s.

### 14. Blind grading by rubric (2026-11-24, night)

Hand scores are mine and not blind, so I set up blind grading:

- **Graders:** blind model graders (Claude), one fresh grader per grade, seeing only the task prompt, the source papers
  and the critique, with files under neutral names so the grader cannot tell which model wrote it. (A scripted grader
  failed because the bundled CLI login had expired, so graders ran as Claude Code subagents.)
- **Grader instructions:** grade strictly by the task's fixed section-by-section rubric with one line per section, check
  every factual claim against the paper, list each error with the paper's own words and location, and list up to three
  changes.
- **Noise floor:** fresh blind re-grades of the same two critiques gave 54 (first 51) and 65 (first 63), with the same
  top errors. So I treat about **plus or minus 3 points** as noise, and later used two graders per critique.

First results: the Goose Critique 3 run graded **63/100** (the graders found the two slips I had seen by hand plus 3 I
had missed); the Goose Critique 1 run graded **51/100** (comparison errors and a table column misread). The earlier hand
estimate was too generous. Numbers, labels and quotes were now mostly right; grades were lost on comparison errors and on
a weak choice of weaknesses.

![The grader's noise floor](../media/charts/CH10-grader-noise-floor.png)

### 15. The "verification-contract-v3" rewrite and its rollback (2026-11-24, night)

During the Critique 1 run, a Codex agent thread working in the same project rewrote finish-check: `finish_check.py` at
21:52 and a new `verification.py` ("verification-contract-v3") until 22:37, in the installed copy too. The new hook:

- required a hand-made `verification-manifest.json` per task;
- loaded the saved state of an unrelated task folder, and Goose rewrote that folder's manifest at 22:42;
- blocked 8 times; the run took 3,024 s, and CoVe never ran on it.

Codex's own write-up says its controls passed 20 automated regression tests and three focused live-model probes, but the
end-to-end critique did not pass and was recorded UNVERIFIED; the saved PDF was 2 pages with older text than the latest
draft, and the resumed run was stopped after about 21 minutes. It never passed a run and blocked every document.

I restored the audit + CoVe finish-check (`MAX_BLOCKS` 5) from the backup taken before the rewrite (the install every run
that day had used), into both the project copy and the installed plugin copy. The contract-v3 files are kept in a
separate backup. The audit and CoVe self-tests and the hook end to end pass, and a turn with no document passes
untouched. Two ideas worth trying later from v3: block UNSUPPORTED claims (not only CONTRADICTED), and require the
checker's quotes to exist verbatim in the source.

On 2026-11-28 I confirmed the launcher pair that came with v3 (`prepare_verified_task.py` registers sources by SHA-256;
`run_verified.py` runs Goose and exits 0 only with a hash-matching receipt) is retired: `run_verified.py` imports
`verification`, which now exists only in the v3 backup (`ModuleNotFoundError` when tried), and nothing calls either
script.

### 16. The same checks used to compare models (2026-11-26 to 27)

`desktop_ab.py` runs Critique 1 and Critique 3 through the Goose CLI with the desktop config, and each PDF is graded blind
by two model graders. Two fixes came out of this: `audit.py` only accepted Roman-numeral table labels and "Fig." style, so
Arabic-numeral styles such as "Table 2" / "Figure 3" were wrongly flagged 3 times in one model's run (it now accepts both, in the project and the
installed copy, which is a separate copy and not a link); and `cove.py` and `read_figure` follow `COVE_URL` /
`COVE_MODEL`, later the router's `active` model, so the checker is the model under test. A separate review task without a
task-prompt document used a different rubric, so those grades are not on the critiques' scale.

### 17. Checking the checker (2026-11-27)

On a long-document quiz, one model's answer was marked wrong twice and described as containing numbers "not in the
document". The numbers were in another source file that had not been searched. Corrected, that model scored 10 of 10 and
30 of 30. The rule I took from it: before calling a model's answer made up, search every source file it was given.

### 18. Tooling around the runs

- **`progress.py`**, a standard-library live progress page on `localhost:8899`. It reads only the rig's own files (the
  results JSONL, the current run folder, and the rig's Goose session database, read-only) and shows a progress bar,
  "N of M runs done", minutes left and finish time, the last 12 tool steps, and every finished run with its self-check
  (red on MADE UP, missing, DID NOT or no summary). Time left uses the measured average of finished runs of the same task,
  else a guess (H1 200 s, H2 60 s, critique 900 s; 5,400 s for the 27B model), times 1.5 for the stock model until it has
  its own runs. The batch is described in a small JSON plan file, with a session-name prefix so my own chats in the same
  database are left out.
- **`score_runs.py`**, rerun on 2026-11-28 with that day's `audit.py` (so the flags reflect today's checks, not what the
  hook saw at the time):

| Runs | Folders | 0 invented | With copied sentences | With layout flags |
|---|---|---|---|---|
| H1 summaries | 14 | 7 | 0 | 0 |
| Critique 3 runs | 34 | 13 | 9 (all copied from the task prompt) | 4 |

The last three desktop Critique 3 runs had 0, 0 and 1 invented numbers.

## Results

Tuning rounds on the Critique 3 prompt, 2026-11-24 (heretic model, one row per round; times are per run):

| Round | Change | Run times | Auditor / CoVe flags | Left in the file (hand check) |
|---|---|---|---|---|
| Baseline | prompt rules only | 553 s (stock 898 s) | n/a | hand score about 75 (stock about 69) |
| 1 | finish-check hook, section labels, top-of-mind | 848, 1,112 s | n/a | hand score about 81, 82; prompt examples reused |
| 1, budget 4,096 | thinking 4,096 | 500, 1,567 s | n/a | about 76, about 68 (2 pages); reverted |
| 2 | auditor in the hook, table OCR | 771 s; 1 timed out (30 min) | H1 0 invented | overlapping lines; text off the page; Word hangs |
| 3 | `make_pdf`, layout check, Word guard | 872 s; 1 timed out; 1,333 s | 0 / 2 / 0 | misquote; simulated called measured |
| 4 | misquote check | 677 / 169 / 257 s | 0 / 0 / 0 | wrong unit; general-knowledge numbers |
| 5 | unit check | 1,125 / 1,427 s; 1 timed out at 1,800 s | 0 / 0 / 1 | 39-call length loop |
| 6 | `make_pdf` says how much to cut | 401 / 563 / 982 s | 0 / 0 / 0 | comprehension slips only |
| 7 | CoVe | 550 / 1,141 / 1,483 s | CoVe 0 / 2 / 2 | a rewritten sentence wrong; one wrong ratio |
| 8 | CoVe re-checks rewrites; heading fix | 716 / 1,245 / 612 s | CoVe 1 / 2 / 0 | invented energy constants |
| 9 | energy-constant check | 863 / 1,307 / 853 s | CoVe 2 / 0 / 2 (1 false alarm, kept) | 2 wrong labels; 1 run clean |

Auditor checks and how each was validated:

| Check (`audit.py`) | Measured on | Result |
|---|---|---|
| Unsourced numbers and bad citations | 12 hand-checked flags | 8 real, 4 false alarms (multi-cite case then fixed) |
| Copying a source's wording | 7 copy flags | 5 were the task prompt's own examples |
| Misquotes | 5 past critiques; 9 pre-tuning runs | flagged 1 of 5; 5 of 9 had attributed the prompt's wording to the paper |
| Unit swaps | 16 past critiques | 1 hit, real |
| Strict number-with-unit (dropped) | 19 past critiques | too noisy |
| Energy constants | 31 past critiques | 9 flags, 7 real |
| Layout | round-2 PDFs, a title-line case, `make_pdf` output | flags the bad ones, passes the good ones |

Blind grades out of 100 (two graders per run unless noted; the full model comparison is in
[03-model-evaluation.md](03-model-evaluation.md)):

| Date | Model and engine | Critique 1 | Critique 3 |
|---|---|---|---|
| 2026-11-24 | Qwen3.6 Heretic Q4_K_M, llama.cpp (one grader, then a re-grade) | 51 (re-grade 54) | 63 (re-grade 65) |
| 2026-11-26 | Qwen3.8-27B Heretic, llama.cpp | 71, 70 | 56, 59 (2 pages at the 2.5 h limit) |
| 2026-11-26 | Qwen3.6 Heretic Q4_K_M, PolyStrata | 63, 61 | 65, 68 |
| 2026-11-26 | Inkling 2 Mini, stock, PolyStrata | refused | not started |
| 2026-11-27 | Inkling 2 Mini uncensored, PolyStrata | 67, 62 | 59, 60 (timed out) |
| 2026-11-27 | Qwen3.6 Heretic APEX I-Compact, PolyStrata (default since 2026-11-27) | 67, 65 | 62, 66 |
| 2026-11-27 | Ornith 1.5 uncensored Q4_K_M, PolyStrata | 64, 64 | 71, 66 |
| 2026-11-27 | Gemma 4 26B-A4B uncensored | 47, 50, 58, 57 across the two critiques | |

What the blind graders found, summarized from 32 critique grader reports (16 critiques: 8 models, two tasks, two graders
each), counted per critique when at least one grader raised the point:

- Most critiques reused the task prompt's own example strength in reworded form (11 of 16).
- Almost all restated the task prompt's guiding questions as weaknesses or questions (15 of 16).
- Factual slips (a misread table, an overstated result, a claim tied to the wrong part of the paper) were model-specific
  and less common: 1 to 4 of 8 critiques per error class.
- A simulated result treated as measured was charged against only one critique; most reports said the labels were right,
  and the usual complaint was that the critique never used the distinction as a weakness.

Method: keyword search over each report for each error class, then every hit read in context; a mention that the
critique got something right was not counted. These two shared habits, across every model, match the A/B verdict from
step 2: the remaining problems are harness- and prompt-shaped, not model-shaped.

## What I rejected, and why

- **Self-review by the model:** research and my runs agreed that checks the model cannot argue with beat self-review;
  the model "verified" from page-only search results and mislabelled sections.
- **Thinking budget 4,096:** no gain, more variance (about 76 and 68 against about 81 and 82); reverted to 1,024.
- **The strict number-with-unit check:** flagged hypotheticals and computed values on 19 past critiques.
- **CoVe designs that caught fewer slips or raised more false alarms** (table in step 10).
- **CoVe on figures:** would push the Stop hook past its 400 s limit.
- **verification-contract-v3:** needed a hand-made manifest per task, loaded another task's state, blocked 8 times and
  never passed an end-to-end run.
- **The stock model:** no better than Heretic on facts, slower, and repeated a unit mistake.
- **Qwen3.8-27B for documents:** the bar I set beforehand was "both critiques 70+"; it got 71/70 and 56/59, and took 74
  and 142 minutes to a first PDF against about 13. I kept Qwen3.6.
- **Goose driving Pi as its agent (`pi-acp`) for documents:** gets none of the hooks or rules, and invented more.

## Problems and fixes

| Problem | Fix |
|---|---|
| Model wrote about PDFs it never read | `read_document`, "never write from memory" hint, refusal fallback |
| Citations "corrected" from page-only search results | Section labels in `search_document` |
| Copy check flagged labels copied from the paper | Copy checks look only at the task prompt and other files |
| Model-drawn PDFs overlapped or ran off the page | `make_pdf` plus `layout_problems` |
| Word automation hung about 300 s per call | PreToolUse guard blocks it and points to `make_pdf` |
| Correct computed numbers flagged as invented | Numbers printed by the session's Python count as sourced |
| Task prompt's paraphrase quoted as the paper | `misquotes` check |
| Right number, wrong unit | `unit_swaps` check; unit regex fix |
| 39-call page-length loop and a timeout | `make_pdf` reports exact words to cut |
| Wrong meaning (measured against simulated, misnamed concepts) | `cove.py` with thinking |
| A fix of a flagged sentence introduced a new error | CoVe re-checks rewritten sentences once |
| Invented energy constants | `energy_constants` check |
| Hook timed out at 60 s | Stop-hook timeout 400 s |
| Arabic-numeral "Table 2" / "Figure 3" label styles flagged | `audit.py` accepts both styles (both copies) |
| Hook rewritten mid-run by another agent | Restored from backup; if the hook misbehaves, check the installed plugin for a stray `verification.py` |
| Scripted grader failed on an expired login | Blind model graders run as subagents instead |
| A correct answer marked as invented by the grader | Search every source file before calling an answer made up |

## Limits and what is still open

- About one slip per critique is left, mostly wrong labels, which neither the auditor nor CoVe fully catches.
- The biggest grade losses (restating the task prompt) are content choices, not factual errors; no check targets them.
- CoVe does not check figure claims.
- The blind grader is itself a model: plus or minus 3 points of noise, and it once marked a correct answer as invented.
- Round results are 1 to 3 runs each; the "about 1 slip per critique" figure rests on 9 runs.
- The finish-check plugin exists in two copies (project and installed) that must be kept in sync by hand.

## Reproduce it

- [`../scripts/finish-check/`](../scripts/finish-check/): the Goose plugin. `scripts/audit.py` and `scripts/cove.py` each
  have a self-test; install the plugin into Goose's plugins folder and put Git's `bin` on PATH on Windows. Set
  `COVE_URL` / `COVE_MODEL` to your model endpoint (default: the router at `http://localhost:8081/v1/chat/completions`
  with model `active`).
- [`../scripts/assistant_tools.py`](../scripts/assistant_tools.py): `read_document`, `search_document`, `read_figure`,
  `make_pdf`.
- The rigs (`app_rig.py`, `desktop_ab.py`, `score_runs.py`, `progress.py`) and the benchmark's papers and task prompt are
  not in this repo.
- Data: [`../data/verification_rounds.csv`](../data/verification_rounds.csv), one row per tuning round, checker design and
  auditor-check validation, with times, slips caught, false alarms and source.
