<h1 align="center">Local AI Lab</h1>

<p align="center">
<b>An offline, uncensored AI stack on one gaming PC: chat, coding agents, pictures, video, music, speech and document tools,<br>
measured test by test on a 12 GB RTX 5070.</b>
</p>

<p align="center">
<img alt="GPU" src="https://img.shields.io/badge/GPU-RTX%205070%2012%20GB-2b6cb0">
<img alt="RAM" src="https://img.shields.io/badge/RAM-32%20GB%20DDR5-4a5568">
<img alt="OS" src="https://img.shields.io/badge/OS-Windows%2011-4a5568">
<img alt="Tests" src="https://img.shields.io/badge/test%20board-67%20rows-b7791f">
<img alt="Licence" src="https://img.shields.io/badge/code-MIT-2f855a">
</p>

I built this between 2026-11-22 and 2026-11-28 with one goal: a private AI setup that is **uncensored and under my full
control**. Open weights on my own disk, no cloud filter, no account, no telemetry. When the local model is out of its
depth, code (not the model) hands the job to Claude, on purpose and visibly. Every claim below comes from a run I logged;
each doc names the run.

Short version for visitors from my posts: the portfolio summary is at
**[gold-portfolio-xi.vercel.app/#ai-lab](https://gold-portfolio-xi.vercel.app/#ai-lab)**. This repo is the long version.

---

## Key numbers

| | Result | Where |
|---|---|---|
| **Writing speed, same card** | 63.6 to **158-173 tok/s** at 8K context; 50 to **123-124 tok/s** at 100K | [02](docs/02-inference-speed.md) |
| **Models compared** | **13** chat models (14 configurations), one table, blind rubric grading by two graders | [03](docs/03-model-evaluation.md) |
| **Routing** | **14 of 14** requests routed as intended; a **45-file** edit done through the hand-off in **146 s** for about **$0.75** | [05](docs/05-routing-and-handoff.md) |
| **Prompt injection** | Prompt rules alone: planted text obeyed **12 of 12**. After limiting the tools: **0 of 5** data sent out | [07](docs/07-prompt-injection-security.md) |
| **Tools** | **23** MCP tools across two servers I wrote | [06](docs/06-tools.md) |
| **Picture hand-off** | Chat model off the card, picture, chat model back: about 67 s down to about **40 s** | [09](docs/09-images.md) |
| **Video** | LTX-2.5 with sound; longest clip **41 s** (a node limit, traced); largest frame **2560x1440**; two stages **15-28% faster** | [10](docs/10-video.md) |
| **Scan text** | Change a word in a scanned page with no AI drawing: **24 of 24** swaps passed, **no GPU** | [11](docs/11-scan-text.md) |
| **Weight editing** | Heretic on a 4B model: refusals **100 of 100** to **6 of 100** at KL divergence **0.036** (trial 94) | [13](docs/13-heretic-weight-editing.md) |

<p align="center">
<img src="media/charts/core-1-speed-same-card.png" alt="Writing speed on the same 12 GB card: llama.cpp 63.6 tok/s at 8K, PolyStrata 135-137, APEX build 158-173; at 100K 50, 88-90 and 123-124" width="820">
</p>

## How it fits together

```mermaid
flowchart LR
    subgraph Apps["Front ends"]
        G["Goose (desktop)"]
        P["Pi (terminal coding agent)"]
        W["llama.cpp chat page"]
    end
    subgraph PC["One PC, everything on 127.0.0.1"]
        R["router.py<br/>code decides local or Claude"]
        S1["PolyStrata<br/>Qwen3.6-35B-A3B heretic (APEX)"]
        S2["PolyStrata<br/>Inkling 2 Mini uncensored"]
        L["llama.cpp llama-server"]
        T["assistant_tools.py (15 tools)<br/>web, notes, documents, figures, PDF, hand-offs"]
        I["image_tool.py (8 tools)<br/>pictures, edits, scan text, video, music, speech, cut-outs"]
        C["ComfyUI<br/>Krea 2, Qwen-Image, LTX-2.5, H3, ACE-Step, BiRefNet"]
        K["Kokoro on the CPU"]
        LOCK[("gpu.lock<br/>one GPU job at a time")]
    end
    CL["Claude Code (read-only by default)<br/>Codex as fallback"]

    G --> R
    P --> R
    W --> L
    R --> S1
    R --> S2
    R -. "big change or whole-repo question" .-> CL
    G --> T
    G --> I
    P --> T
    T -. ask_claude / delegate .-> CL
    I --> C
    I --> K
    I --- LOCK
    I -. "unload chat model, render, reload" .-> S1
```

Two facts drive almost every design choice ([01](docs/01-goals-and-hardware.md)): the 12 GB card holds **one big model at
a time**, so pictures and video take the chat model off the card and put it back; and **free system RAM is the speed
switch** (the same file ran at 136 or 179 tok/s depending on which apps were open).

## What it can do

| Ability | How | Runs on | Doc |
|---|---|---|---|
| Chat, uncensored | Qwen3.6-35B-A3B heretic (APEX I-Compact) on PolyStrata; Inkling 2 Mini as a switchable second model | GPU + RAM (MoE experts in RAM) | [02](docs/02-inference-speed.md), [03](docs/03-model-evaluation.md) |
| Coding agents | Goose (desktop) and Pi (terminal) on the local model | GPU | [04](docs/04-agent-apps.md) |
| Hand big jobs to Claude | `router.py` asks the model one narrow question, then fixed limits in code decide | local + Claude Code | [05](docs/05-routing-and-handoff.md) |
| Web, notes, documents | Search, read seen links only, ask before opening new ones; Markdown notes as memory; PDF/Word reading, table OCR, figure reading, clean PDF output | CPU | [06](docs/06-tools.md) |
| Write and self-check documents | Stop hook + claim auditor + claim-by-claim check (CoVe) before the model may finish | GPU | [08](docs/08-writing-verification.md) |
| Pictures and edits | Krea 2 Turbo for new pictures, Qwen-Image 2.1 for edits, automatic GPU hand-off | GPU | [09](docs/09-images.md) |
| Video with sound | LTX-2.5 (one or two stages), picture-to-video, MiniMax H3-Tiny as a slower "high quality" mode | GPU | [10](docs/10-video.md) |
| Change text in scans | Windows OCR, font and tilt fitted from the page's pixels, redraw in place | CPU only | [11](docs/11-scan-text.md) |
| Music, speech, cut-outs | ACE-Step 1.5, Kokoro-82M (CPU), BiRefNet | GPU / CPU | [12](docs/12-audio-and-new-abilities.md) |
| Make my own uncensored model | Heretic abliteration (weight editing, no training) on a 4B test model | GPU | [13](docs/13-heretic-weight-editing.md) |
| Stay up | Launchers, a shared GPU lock, `doctor.py` health check | | [14](docs/14-operations.md) |

<p align="center">
<img src="media/clips/ltx-fox-preview.gif" alt="LTX-2.5 clip: a fox trotting through snow" width="400">
<img src="media/images/moved_words.png" alt="Four word swaps in synthetic scanned pages, before and after" width="400">
</p>
<p align="center"><sub>Left: LTX-2.5, 1280x704, 5 s, made on the 5070 (<a href="media/clips/ltx-fox-1280x704-5s.mp4">MP4</a>). Right: scan text swaps, no AI drawing.</sub></p>

## How it was measured

- **A test board.** 67 rows across 7 stages: each test has an expected gain, a cost, a status and the measured result.
  On 2026-11-28: 52 done, 9 ruled out, 5 not started, 1 later. Export: [data/test_board.csv](data/test_board.csv).
- **Controls on both sides.** A speed change counts only against control runs taken the same hour, before and after,
  with the same apps open. Single runs lie: background jobs alone cost about a fifth of the speed ([02](docs/02-inference-speed.md)).
- **One table, many kinds of test.** Each model ran speed, tool calls, facts from long PDFs, refusals, a 97K-token
  document quiz, two coding sets, figure reading, a paper-critique benchmark, a review and a story test ([03](docs/03-model-evaluation.md)).
- **Blind grading.** Written outputs were saved as plain text under a letter and graded by two blind model graders
  against a fixed rubric. The same critique graded twice moved by about 3 points, so smaller gaps are noise.
- **Marking by pattern, then by hand.** Fact and refusal kits mark answers by regex first; every miss was read by hand.
- **Sealed rigs for security.** Injection tests ran in a copy of the setup with planted text and logged tool calls.
- The scripts are in [scripts/bench](scripts/bench/), the results in [data/](data/).

## Contents

| # | Doc | What it covers |
|---|---|---|
| 01 | [Goals and hardware](docs/01-goals-and-hardware.md) | The goal, the PC, the one-model-on-12-GB limit, RAM as the speed switch, the 64 GB case |
| 02 | [Inference speed](docs/02-inference-speed.md) | llama.cpp tuning step by step, PolyStrata (about 2x), the APEX build, the measurement method |
| 03 | [Model evaluation](docs/03-model-evaluation.md) | 13 models, every test kit, the results table, blind grading, verdicts |
| 04 | [Agent apps](docs/04-agent-apps.md) | Pi and Goose on real repos, hints, skills trimming, model switching |
| 05 | [Routing and hand-off](docs/05-routing-and-handoff.md) | Why prompt rules failed, `router.py`, background jobs, measured runs and costs |
| 06 | [Tools](docs/06-tools.md) | Every MCP tool, its safety limit, and the failure that caused it |
| 07 | [Prompt-injection security](docs/07-prompt-injection-security.md) | The planted-instruction rigs, results, hardening, what is open |
| 08 | [Writing verification](docs/08-writing-verification.md) | Finish-check hook, claim auditor, CoVe, nine tuning rounds, blind grading |
| 09 | [Images](docs/09-images.md) | ComfyUI + Krea 2, the GPU hand-off, a filter that never refuses, Qwen-Image edits |
| 10 | [Video](docs/10-video.md) | LTX-2.5, the 41 s wall, two stages, picture-to-video, H3 vs LTX |
| 11 | [Scan text](docs/11-scan-text.md) | Why AI editing failed on scans, OCR + font match + redraw, 24 of 24 |
| 12 | [Audio and new abilities](docs/12-audio-and-new-abilities.md) | Ranking new abilities by control, cut-outs, music, speech |
| 13 | [Heretic weight editing](docs/13-heretic-weight-editing.md) | Abliteration on a 4B model: refusals vs drift, trial 94 |
| 14 | [Operations](docs/14-operations.md) | Launchers, ports, Windows traps, the GPU lock, `doctor.py` |
| 15 | [Lessons learned](docs/15-lessons-learned.md) | Each lesson with the incident behind it |
| 16 | [Sources](docs/16-sources.md) | The public links behind third-party numbers |

Also: [scripts/](scripts/) (code, with a README per folder), [data/](data/) (results as CSV/JSON),
[media/](media/) (charts, pictures, clips), [SECURITY.md](SECURITY.md), [THIRD-PARTY.md](THIRD-PARTY.md).

## Run it yourself

This is a record of one machine, not an installer. The scripts are cleaned copies of what I run: paths and ports come from
[`scripts/config.example.env`](scripts/config.example.env), each folder's README says what a script reads, writes,
deletes and calls, and every script has a self-test. Nothing installs anything or downloads a model for you.
**No model weights are included**; see [THIRD-PARTY.md](THIRD-PARTY.md) for what each model's licence allows.

## Built with

llama.cpp, PolyStrata, ComfyUI, Goose, Pi, Krea 2, Qwen-Image, LTX-2.5, MiniMax H3, ACE-Step, Kokoro, BiRefNet, Heretic,
Python, PowerShell, and Claude Code as the hand-off target for jobs too big for the local model.

## Licence

My code, text, data and charts: [MIT](LICENSE). Third-party tools and models keep their own licences ([THIRD-PARTY.md](THIRD-PARTY.md)).
