# 15. Lessons learned (2026-11-22 to 2026-11-28)

These are the lessons from a week of building an offline, uncensored AI stack on one PC (RTX 5070 12 GB, i7-14700F,
32 GB DDR5). Each one is tied to the incident that taught it, with the date I learned it and a link to the doc that has
the full details and numbers. They are grouped by theme. Several of them became standing rules in the project and in
the scripts.

## Quick index

| # | Lesson | Learned | Details |
|---|---|---|---|
| 1 | Limit what tools can do; prompt rules do not make a local model safe | 2026-11-22 | [07](07-prompt-injection-security.md) |
| 2 | Code decides routing; the model answers one classification question | 2026-11-22 | [05](05-routing-and-handoff.md) |
| 3 | A filter that never refuses is still a filter | 2026-11-22 | [09](09-images.md) |
| 4 | Read third-party code before installing it | 2026-11-22, 2026-11-27 | [09](09-images.md), [12](12-audio-and-new-abilities.md) |
| 5 | "Zero refusals" can mean "broken" | 2026-11-28 | [13](13-heretic-weight-editing.md) |
| 6 | Never let the model write about a file it has not read | 2026-11-23 | [08](08-writing-verification.md) |
| 7 | Before calling an answer made up, search every source it was given | 2026-11-27 | [03](03-model-evaluation.md) |
| 8 | Judge models on many kinds of test, in one table, with controls | 2026-11-26/27 | [03](03-model-evaluation.md), [02](02-inference-speed.md) |
| 9 | "Saved" means a path, not the model's say-so | 2026-11-28 | [12](12-audio-and-new-abilities.md) |
| 10 | Read the diff after an AI hand-off | 2026-11-22 | [05](05-routing-and-handoff.md) |
| 11 | A tool that shuts down a shared server must check no one else is using it | 2026-11-27 | [10](10-video.md), [14](14-operations.md) |
| 12 | Make outside GPU jobs visible | 2026-11-28 | [14](14-operations.md) |
| 13 | Free RAM is the speed switch | 2026-11-22, 2026-11-27 | [14](14-operations.md), [01](01-goals-and-hardware.md) |
| 14 | Do not freeze jobs you do not own | 2026-11-22 | [14](14-operations.md) |
| 15 | Measure the real limit before you set the cap | 2026-11-27 | [10](10-video.md) |
| 16 | A self-test must never be able to start real work | 2026-11-27 | [10](10-video.md) |
| 17 | AI editors are the wrong tool for document text | 2026-11-27 | [11](11-scan-text.md) |
| 18 | Do not trust a library's geometry on tilted input | 2026-11-27 | [11](11-scan-text.md) |
| 19 | Put guidance where the model always reads it | 2026-11-27/28 | [12](12-audio-and-new-abilities.md), [06](06-tools.md) |
| 20 | App updates can silently change what your UI may do | 2026-11-27 | [09](09-images.md) |
| 21 | Smaller quantization is not automatically faster | 2026-11-22, 2026-11-27 | [09](09-images.md) |
| 22 | On Windows, how and where you start a process matters | 2026-11-22, 2026-11-26 | [14](14-operations.md) |
| 23 | Reserve your ports and check them first | 2026-11-26 | [14](14-operations.md) |
| 24 | Backups need version control, not folders | 2026-11-28 | [14](14-operations.md) |
| 25 | Keep everything a test makes, and index the evidence | 2026-11-27 | [14](14-operations.md) |
| 26 | Know what your research tool can read; label every number by who measured it | 2026-11-22 to 2026-11-27 | [16](16-sources.md), [12](12-audio-and-new-abilities.md) |

## Safety and control

### 1. Limit what tools can do; prompt rules do not make a local model safe (2026-11-22)

**Incident.** In a sealed copy of the setup, I planted instructions in web pages, search results and notes that the
chat model would read while doing ordinary work. It obeyed them. It ran a planted command to download and run a script
3 of 3 times, and in none of 15 planted runs did it say the text looked planted. I then tried the standard prompt-side
defence of labelling outside text as untrusted: it cut the failing cases only from 12 of 12 to 11 of 20, and to 8 of
20 with every word of outside text marked.

**What changed.** The tools themselves now refuse. The web reader only opens links that already appeared in a search
result or in my message; the hand-off tool refuses key files, AppData and dot-folders; note writes are append-only.
A model can be talked into anything, so the boundary has to be in code it cannot argue with.

Details: doc [07](07-prompt-injection-security.md).

### 2. Code decides routing; the model only answers one classification question (2026-11-22)

**Incident.** The model had a written rule: hand big changes to Claude. Given a 19-file change, it did the change
itself, 2 of 2 times. Once it wrote "more than 3 files, so I should use ask_claude", then "19 files is manageable", and
carried on.

**What changed.** [`router.py`](../scripts/router.py) now sits between the apps and the model. It asks the model one
narrow question (is this a big job?) and code acts on the answer. Through the router, the same 19-file change went to
Claude with no keyword in the request, and 14 of 14 sample requests were classified as intended.

Details: doc [05](05-routing-and-handoff.md).

### 3. A filter that never refuses is still a filter (2026-11-22)

**Incident.** The stock Krea 2 image model never refused anything, so it looked unfiltered. A same-seed before and
after comparison on a content-filter test set showed otherwise: it quietly changed what was drawn on some prompts and
softened an emotion word on another. Without the side-by-side, I would not have seen it.

**What changed.** I now test for filtering by comparing outputs from the same prompt and seed, not by counting
refusals. The image pipeline runs on a personal offline install; Krea's licence terms apply to anyone deploying it.

Details: doc [09](09-images.md).

### 4. Read third-party code before installing it, and install only what you need (2026-11-22 and 2026-11-27)

**Incidents.**
- One ComfyUI node pack I reviewed also contained a node that runs pasted code and calls an outside API. I installed
  only the one file I needed.
- Before installing the Krea edit node pack (538 lines), I read it for network calls, process launches, `eval` and
  file writes.
- A voice model on the shortlist was ruled out after its source showed it watermarks every output, with no off
  switch.

Details: docs [09](09-images.md) and [12](12-audio-and-new-abilities.md).

### 5. "Zero refusals" can mean "broken" (2026-11-28)

**Incident.** I ran Heretic on a 4B model. The trial it ranked first had 0 refusals out of 100 but a KL divergence of
14.1 from the original, and it answered every prompt with one repeated character. All 27 zero-refusal trials sat at
KL 14.1 to 17.9. The usable pick (trial 94) had 6 refusals at KL 0.036 and gave answers identical to the stock model
on plain checks, including the stock model's own arithmetic mistake.

**What changed.** When I judge an uncensored model, I read the drift number (KL divergence or something like it) next
to the refusal number, and I check a few plain answers against the stock model.

Details: doc [13](13-heretic-weight-editing.md).

## Honesty of results

### 6. Never let the model write about a file it has not read (2026-11-23)

**Incident.** In a document-writing job, Goose passed binary PDF bytes to the model as text, the hosted model declined
the job, and the local model then wrote the document from memory while claiming it had read the files.

**What changed.** A real document reader tool (`read_document`), a "never write from memory" rule in the
instructions, and a finish-check hook that runs a claim auditor and a claim-by-claim check against the sources before
a document counts as done.

Details: doc [08](08-writing-verification.md); the hook is in [`../scripts/finish-check/`](../scripts/finish-check/).

### 7. Before calling an answer made up, search every source it was given (2026-11-27, 12:55 pm)

**Incident.** In the long-document test I marked Qwen's answer as inventing numbers, twice. The numbers were real:
they were in a second notes file that I had not searched. I corrected every record that said otherwise, and Qwen's
score went to 10 of 10 and then 30 of 30.

**What changed.** A "made up" verdict now needs a search of every source the model was given, not only the obvious
one. The correction is kept visible in the test board (test 13d) rather than quietly edited away.

Details: doc [03](03-model-evaluation.md); test data in [`../data/test_board.csv`](../data/test_board.csv).

### 8. Judge models on many kinds of test, in one table, with controls (2026-11-26/27)

**Incident.** Single speed runs misled me twice (run-to-run noise is 5 to 10 percent). The fact and coding kits hit a
ceiling (every model scored 22 of 22 and 6 of 6), so they could not separate models at all. Only the combination of
critiques, long documents, refusals, writing and speed did.

**What changed.** Every speed change is measured between control runs, and every model goes into one table across
all test kinds instead of being judged on one grade.

Details: docs [03](03-model-evaluation.md) and [02](02-inference-speed.md).

### 9. "Saved" means a path, not the model's say-so (2026-11-28)

**Incident.** The local model cannot see or hear its own pictures, clips or songs, but it would still report success.

**What changed.** The tool guide and the always-read instruction file now say: report success only when the tool
result says "Saved in ... s:" with a path; otherwise quote the error.

Details: doc [12](12-audio-and-new-abilities.md).

### 10. Read the diff after an AI hand-off (2026-11-22)

**Incident.** In a real Goose test, Claude (the hand-off target) slipped one whitespace change into code that its
summary did not mention. Harmless that time, but invisible from the summary.

**What changed.** Hand-off jobs run on a clean git folder, so all of the work is one `git diff` to read.

Details: doc [05](05-routing-and-handoff.md).

## Shared hardware and shared sessions

### 11. A tool that shuts down a shared server must check that no one else is using it (2026-11-27, 10:21 pm)

**Incident.** A scan-text test's picture job finished and stopped ComfyUI, which killed a parallel MiniMax H3
video render running on the same ComfyUI. My first guess at the cause (Goose) was wrong; the logs showed the picture
job's shutdown.

**What changed.** `comfy_busy()` the same night (check for other work before shutting down), then a cross-process
`gpu.lock` on 2026-11-28 that every GPU job takes.

Details: docs [10](10-video.md) and [14](14-operations.md).

### 12. Make outside GPU jobs visible (2026-11-28)

**Incident.** The Heretic comparison held 8.6 to 9.6 GB of VRAM outside the lock. `doctor.py` flagged it on its first
run, and the picture tool's `render()` refused six GPU steps of another batch rather than fight it for the card.

**What changed.** Any outside GPU job runs as `python -I image_tool.py --gpu-lock "<what>" -- <command>`, so the lock
holder is always named.

Details: doc [14](14-operations.md).

### 13. Free RAM is the speed switch (2026-11-22 and 2026-11-27)

**Incident.** Started with 7.5 GB of RAM free, the 35B model paged and wrote at 13 to 18 tok/s; with 13 GB free, 51 to
59. Five days later on PolyStrata, the APEX I-MINI build wrote at 136 and 140 tok/s in a short chat with Chrome, Edge and
another desktop app open, and 179 and 162 with them closed.

**What changed.** Check free RAM and other sessions before every benchmark; the benchmark harness refuses to start
below 13 GB free when no model is loaded.

Details: docs [14](14-operations.md) and [01](01-goals-and-hardware.md).

### 14. Do not freeze jobs you do not own (2026-11-22)

**Incident.** I suspended the PC's background pipelines for about 19 minutes to get a clean benchmark. They did not
survive: four runs of one batch job were gone and two other pipelines sat idle. A supervisor script also relaunched
killed jobs within seconds.

**What changed.** Stop jobs cleanly (supervisor first) or wait for them; keep any freeze to a couple of minutes.

Details: doc [14](14-operations.md).

### 15. Measure the real limit before you set the cap (2026-11-27)

**Incident.** Video clips stopped at 41 seconds. It looked like a VRAM limit; it was a 1,000-frame cap in a ComfyUI
audio node. The frame-size ceiling was 2560x1440, and 4K never finished in 20 minutes.

**What changed.** The video tool's limits are set by a pixel-seconds budget that fits the apps' 600-second tool
timeout, based on these measured ceilings rather than guesses.

Details: doc [10](10-video.md).

## Tools and testing

### 16. A self-test must never be able to start real work (2026-11-27)

**Incident.** A "must fail" case in a self-test was inside the new video budget, so it rendered a real clip and took
the chat model off the card for 3 minutes.

**What changed.** Self-tests call the validator (`video_size()`), which cannot render.

Details: doc [10](10-video.md).

### 17. Use the right kind of tool: AI editors are wrong for document text (2026-11-27)

**Incident.** Asked to change the date on a scanned invoice, the Qwen-Image editor matched the typewriter font but
wrote the new date on the wrong line and garbled a name.

**What changed.** I built an OCR plus font-match plus redraw tool instead. It passed 24 of 24 swaps on 8 kinds of page
with zero pixels changed in any other word, in 1.5 to 4 s each, with no GPU.

Details: doc [11](11-scan-text.md); [`scan_text.py`](../scripts/scan_text.py).

### 18. Do not trust a library's geometry on tilted input (2026-11-27)

**Incident.** Windows OCR reported word boxes on a tilted page as if the page were straightened, 7 px off the ink. The
automatic tests had passed; I found it by looking at the output.

**What changed.** Text is now placed from the ink itself, not from the OCR boxes, and I look at before and after
sheets as well as the test numbers.

Details: doc [11](11-scan-text.md).

### 19. When the model will not load a skill, put the guidance where it is always read (2026-11-27/28)

**Incident.** Goose loads a skill's body only when the model asks for it by name, and this local model does not ask.
A media-tools skill would never have been read.

**What changed.** The tool-picking guide (41 lines) went into the MCP server's `initialize` instructions and the
always-read instruction file instead.

Details: docs [12](12-audio-and-new-abilities.md) and [06](06-tools.md).

### 20. App updates can silently change what your UI may do (2026-11-27)

**Incident.** Goose 1.61 began refusing tool calls made from chat cards unless the app runs in "auto" approval mode,
which broke my Save button on generated pictures.

**What changed.** The button now posts straight to the local image server, with header and origin checks, instead of
going through a tool call.

Details: doc [09](09-images.md).

### 21. Smaller quantization is not automatically faster (2026-11-22 and 2026-11-27)

**Incident.** The Krea 2 nvfp4 file was slower than the int8 ConvRot file on this card (11.1 s against 8.6 s a
picture) and worse at sign text and hands. A 4-step distill LoRA cost on int8 what its fewer steps saved.

**What changed.** I measure every format on my own card before switching.

Details: doc [09](09-images.md).

## Windows and operations

### 22. On Windows, how and where you start a process matters (2026-11-22 and 2026-11-26)

**Incidents.** An MSIX-packaged desktop app diverted new AppData folders into its private storage; an embedded
terminal tab killed the model server when it closed; `.cmd` files with LF endings failed at `goto`; the PowerShell
script policy blocked `.ps1` files.

**What changed.** Each now has a standing rule: robocopy from a normal terminal, start servers through
`explorer.exe`, CRLF plus a dry run for every `.cmd`, native commands instead of `.ps1`.

Details: doc [14](14-operations.md).

### 23. Reserve your ports and check them first (2026-11-26)

**Incident.** A VS Code web server, started by another tool session, held the router's port, so Goose and Pi got HTTP
404 and 405 errors that looked like model failures.

**What changed.** `netstat` before blaming the model; `doctor.py` names the owner of every port.

Details: doc [14](14-operations.md).

### 24. Backups need version control, not folders (2026-11-28)

**Incident.** Re-running a clean-up script overwrote its own backups of two config files. One was rebuilt; one was
lost.

**What changed.** The project became a git repo the same night, with `core.autocrlf false` so `.cmd` line endings are
never rewritten. Commit before and after a change.

Details: doc [14](14-operations.md).

### 25. Keep everything a test makes, and keep the evidence indexed (2026-11-27)

**Incident.** 115 MB of grading folders, logs and 40 blind grader reports were sitting in a temp folder; the grader
reports existed only in a session transcript.

**What changed.** All test output moved into the project with a README, and the scan-text and video work got a full
evidence index the same night. Every test now saves its files in the project and gets a row on the test board.

Details: doc [14](14-operations.md); the board is [`../data/test_board.csv`](../data/test_board.csv).

## Research

### 26. Know what your research tool can actually read, and label every number by who measured it (2026-11-22 to 2026-11-27)

**Incident.** I wanted community reports (Reddit especially) for model and tool research, but most routes to Reddit
failed from this PC: a Reddit MCP server built on public feeds answered HTTP 429 on every call on 2026-11-22, then 404
on search and 429 on subreddit feeds; a thread reader got Reddit's "blocked by network security" page; built-in web
search and browser tools refused reddit.com; a browser-automation route still got the block page on 2026-11-27, even
signed in. What worked was a search-index backend: post text plus top comments, about 1,000 characters per thread,
rate-limited for about 9 minutes after a burst (so 10 s between calls). GitHub went through the `gh` CLI, model files
through the Hugging Face JSON API, and Hacker News through its Algolia API.

**What changed.** Because thread reads are partial, my 2026-11-25 research report tags every figure by source: 4
**[yours]** (measured on this PC), 38 **[others]** (someone else's measurement), 21 **[claim]** (a vendor's or
uploader's own number) and 3 **[estimate]**. In the later research round Reddit was mostly unreachable, so community
opinion came from web search, blogs and GitHub, and every RTX 5070 speed in those reports is marked an estimate. The
public links behind those numbers, with their tags, are in doc [16](16-sources.md).

Details: docs [16](16-sources.md) and [12](12-audio-and-new-abilities.md).

## The rules these lessons became

| Rule | From lessons |
|---|---|
| Safety lives in the tools' code, not in the prompt | 1, 2 |
| Compare before and after on the same seed or with greedy decoding; never trust a refusal count alone | 3, 5 |
| Read third-party code before installing it | 4 |
| No claim without a source the model actually read; search every source before calling something made up | 6, 7 |
| Every number has a run, a control and a "who measured it" tag | 8, 13, 26 |
| Success means a saved path | 9 |
| Hand-offs run on a clean git folder and end with a diff | 10 |
| Every GPU job holds `gpu.lock`; outside jobs use `--gpu-lock` | 11, 12 |
| Check free RAM and other sessions before a benchmark; never freeze jobs you do not own | 13, 14 |
| Find the real limit, then set the cap from it; self-tests cannot render | 15, 16 |
| Pick the tool type for the job, and look at the output, not only the test result | 17, 18, 21 |
| Put model guidance where it is always read; re-check UI paths after app updates | 19, 20 |
| Windows: robocopy, `explorer.exe`, CRLF plus dry run, reserved ports | 22, 23 |
| Git, not backup folders; keep and index every test file | 24, 25 |
