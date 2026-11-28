# 01. Goals and hardware

I built this stack with one goal: a private AI setup that is **uncensored and under my full control**, running on one
Windows PC, offline, with open weights I keep on disk, no cloud filter, no account and no telemetry. When the local
model is not good enough for a job, it hands the job to Claude or Codex, on purpose and visibly (see
[05-routing-and-handoff.md](05-routing-and-handoff.md)).

The machine is a mid-range desktop: an RTX 5070 with 12 GB, an i7-14700F and 32 GB of DDR5. This doc records what I
measured on it between 2026-11-22 and 2026-11-27, the four limits that shaped every later choice, the case for a 64 GB
RAM upgrade, and the plan to move my background automation to a second machine.

The four limits, each measured below:

1. The 12 GB card holds **one big model at a time**.
2. The desktop itself takes **1.5 to 3 GB** of that card, because the CPU has no integrated graphics.
3. **Free system RAM** decides the chat speed more than any engine flag.
4. My own **background pipelines** cost about a fifth of the chat speed.

![Where the 12 GB goes](../media/charts/CH35-where-12gb-goes.png)

## Why the hardware story matters

- A 12 GB card cannot hold the 35B-parameter mixture-of-experts model the stack uses, so part of the model always lives
  in system RAM. That makes RAM, and not the GPU, the thing that decides how fast it runs.
- The goal ruled out the easy answers. A cloud model, or a stock local model, refuses or softens some requests. The
  whole stack, pictures included, had to be uncensored and owned.
- My first draft of the plan (version 2) was sized for a different machine: a Linux box with all 12 GB of VRAM free. I
  scored it 6 out of 10 myself because it ignored these limits. It assumed all experts in RAM with a 7.5 GB VRAM cache,
  a llama.cpp release that ships no binaries, a model whose smallest normal file needs about 44 GB of RAM, an engine
  whose 17 to 27 GB RAM need was never costed, and a 32K context that is too small for a coding agent. The fix was to
  measure the real PC first. The rule that came out of it: **size the plan to the full machine, then say what to
  close**, instead of planning around whatever happened to be open during the check.

## The machine (measured 2026-11-22)

| Part | Measured |
|---|---|
| GPU | NVIDIA RTX 5070, 12.2 GB VRAM |
| VRAM taken by the desktop | 1.5 to 3 GB (3.0 GB with Chrome open, 2.4 GB with it closed, board test 2) |
| VRAM left for models | roughly 9 to 10.5 GB |
| CPU | Intel i7-14700F, 20 cores / 28 threads, no integrated graphics |
| RAM | 32 GB DDR5-6000, 2 x 16 GB |
| Board | Gigabyte B760M C V3 (Windows reports 4 slots and 128 GB max; slot count not physically confirmed) |
| Driver | NVIDIA 616.92, reports CUDA 13.4 |
| Disk | about 538 GB free on the NVMe drive |
| OS | Windows 11 Home |

Because the CPU has no integrated graphics, the display always draws from the same card the model needs. Every VRAM
budget in these docs starts from 9 to 10.5 GB, not 12.

## Steps, in order

### 1. 2026-11-22: one engine, one model

Version 2 of the plan had five stages and three engines. I cut it to one engine (llama.cpp) and one model (the heretic,
uncensored, Qwen3.6-35B-A3B at 4 bits), measured, and only then added pieces. The engine and model story is in
[02-inference-speed.md](02-inference-speed.md) and [03-model-evaluation.md](03-model-evaluation.md).

### 2. 2026-11-22: the first speed runs showed that free RAM is the switch

I ran the 4-bit heretic Qwen3.6-35B-A3B (21.8 GB file) on llama.cpp b12627 with the automatic GPU/RAM split
(`--fit on`, which reads free VRAM at launch and decides the split itself).

| Free RAM at model start | Writing (decode) | Prompt reading (prefill) |
|---|---|---|
| 7.5 GB (pipelines running) | 13 to 18 tok/s | 65 tok/s |
| 13 GB | 51 to 59 tok/s | 1,250 tok/s |

Same file, same flags. With 7.5 GB free, Windows paged the part of the model that lives in RAM and speed fell by a
factor of about four. Loaded, the model held about 14 GB of RAM and 10 GB of VRAM at a 64K context.

Decided: close Chrome before starting the model, because it needs about 13 to 14 GB of free RAM. The benchmark
harness I wrote later ([../scripts/bench/stage1.py](../scripts/bench/stage1.py)) refuses to start a private server
below 13 GB free (`MIN_FREE_RAM_GB = 13`). One limit of that guard, found in a later review: it is skipped whenever
more than 6,000 MiB of VRAM is already in use (that is, when a model is already loaded), so it never protects runs
against an engine that is already up. The pilot run of 2026-11-25 ran with 0.6 GB free for that reason (see
[02-inference-speed.md](02-inference-speed.md)).

![Free RAM decided my chat speed](../media/charts/CH02-free-ram-chat-speed.png)

### 3. 2026-11-22: what my background pipelines cost

This PC normally runs my own background automation: several Node pipelines, a dedicated automation Chrome profile and an
Android emulator with UI automation. Together they used about 6 CPU cores.

| Condition (llama.cpp, same model) | Writing speed |
|---|---|
| 13 GB free, pipelines running | 51 to 59 tok/s |
| Pipelines paused | 67 tok/s |
| Final launcher settings of 2026-11-22, PC quiet | 80 to 88 tok/s |
| Same settings, pipelines and emulator resumed | 62 to 68 tok/s |

So the background load costs roughly 20% of chat speed on tuned settings (80 to 88 against 62 to 68).

Problem found: I first quieted the PC by freezing the pipeline processes. A freeze of about 19 minutes killed some of
them (all four of one batch job's runs were gone after resuming), because network-bound jobs do not survive a long
suspend. Killing the Node processes outright was not enough either: a bash supervisor relaunched them within seconds
until I stopped the supervisor first.

Decided: before any benchmark, check for these pipelines and either stop them cleanly or wait. Never treat a long
freeze as harmless; keep any freeze to a couple of minutes.

### 4. 2026-11-22: cutting the stack's own RAM use

Measured before and after on the same PC:

| Measure | Before | After |
|---|---|---|
| RAM free with the model loaded | 5.7 GB | about 4 to 6 GB (with more loaded) |
| Server RAM while asleep | 4.2 GB | 0.5 GB |
| Prompt cache growth | filled its 8 GB default | +0.85 GB after seven unrelated 12,400-token chats, then flat |

The change was one line in the llama.cpp preset, `cache-ram = 2048` (cap the prompt cache at 2,048 MiB). With the model
loaded, the server reserved about 26 GB of commit (on Windows the GPU's memory counts toward that) and kept about 15 GB
in RAM; the PC had 44 GB of commit headroom. Other loading and caching changes are in
[02-inference-speed.md](02-inference-speed.md).

### 5. 2026-11-22, evening: startup apps off

I switched off the startup entries of game launchers, chat apps, a music app, two Teams installs, a screen recorder,
NVIDIA Broadcast and the browser pre-launchers, the same way Task Manager does it, with a script and an undo script.
Kept: cloud-drive sync, the VPN, Windows Security and my own scheduled tasks.

Measured: free RAM with everything loaded stays around 1 to 7 GB, depending on what the pipelines and other sessions are
doing.

Not checked: whether cloud-drive sync lowers chat speed. Seen once: 75.7 tok/s on the benchmark that gave 84.1 with the
PC quiet, while the sync client sat at about 85% of one core over a folder holding 14 `.git` and 77 `node_modules`
folders. I later moved code projects out of the synced folder.

### 6. 2026-11-22: the one upgrade that would matter, 64 GB of RAM

Third-party numbers only (Strata's own measurements on an RTX 5070 with 64 GB of RAM, running Qwen3.8-Flash-Next; I
did not measure these):

| Quant | Short chat | At 128K |
|---|---|---|
| Q2_0 | 94 tok/s | 76 tok/s |
| IQ3_S | 53 tok/s | 46 tok/s |

![What 64 GB of RAM would buy (vendor numbers)](../media/charts/CH36-64gb-vendor-numbers.png)

Measured here: llama.cpp's expert-cache mode failed to start or ran at half speed with RAM full (details in
[02-inference-speed.md](02-inference-speed.md)). My notebook's reading at the time: "It needs 64 GB."

Buying note (advice, not tested): if the board really has four slots, adding two sticks is cheapest, but four DDR5
sticks often will not hold 6000 MHz; two 32 GB sticks is the safe route.

Decided at the time: drop Strata with Flash-Next on 32 GB, and drop PolyStrata, until a RAM upgrade. PolyStrata was
tested anyway on 2026-11-26 and became the engine ([02-inference-speed.md](02-inference-speed.md)), because its RAM need
on the 35B model turned out to be far smaller than feared.

### 7. 2026-11-22 to 23: the second-machine plan

I am converting a 2021 HP Omen laptop (RTX 3070 laptop GPU with 8 GB, 16 GB RAM) into an Ubuntu server for the background
pipelines, so they stop competing with the chat model.

Plan recorded: Ubuntu Server 24.04, the NVIDIA driver from `ubuntu-drivers`, Tailscale for remote access, one systemd
service per pipeline, Chrome under Xvfb instead of headless (sign-ins redone on the laptop), at most about 6 to 8 Chrome
workers, a battery charge cap and the lid switch set to ignore. Possibly ComfyUI and the image model move there too, so
image jobs stop unloading the chat model; whether the int8 image model fits in 8 GB is not checked.

What it would buy on the main PC: about 20 tok/s back (board test 37, from the pipeline measurement in step 3).

Status: planned, not started.

### 8. 2026-11-25 to 26: test plan Stage 1, board test 2: close the heavy apps

| Measure | Chrome open | Chrome closed |
|---|---|---|
| Free RAM | 4.4 GB | 13.8 GB |
| Desktop VRAM | 3.0 GB | 2.4 GB |

(Board test 2.) The Android emulator was still running during the first 11 runs of Stage 1, so those are slower in
absolute terms; the method in [02-inference-speed.md](02-inference-speed.md) compares each change against controls run
under the same conditions, which is why that did not spoil the comparisons.

Also measured: at a 128K context the loaded llama.cpp model holds about 18 GB of RAM in either the default or the
expert-cache mode. That is later and larger than the 14 GB of step 2, which was at a 64K context.

### 9. 2026-11-26: a different engine cut the RAM bill

PolyStrata, on the same Q4_K_M file, held **7.3 GB** of process RAM against about 18 GB for llama.cpp, with 4,366 of
10,496 experts placed in VRAM (7.8 GiB). It also ran about twice as fast ([02-inference-speed.md](02-inference-speed.md)).

### 10. 2026-11-27: standing approval to close apps, and the RAM lesson repeated on PolyStrata

At about 1:30 am I gave myself a standing rule: when a test needs the memory, Chrome, Edge and the Codex desktop app may be
closed. The pipelines and the automation browser profile are not in that rule.

The same day, the APEX I-MINI build of the uncensored Qwen ran first with Chrome, Edge and the Codex app open and two
downloads running. PolyStrata's log said "6.7 GiB of RAM free for 4.0 GiB of experts outside VRAM: they do not fit".
With those apps closed and no downloads (20 GB free, 7,724 of 10,496 experts in VRAM), the same file was much faster.

| APEX I-MINI on PolyStrata, two runs each | Short chat | Writing at 8K | Writing at ~100K |
|---|---|---|---|
| Apps open, downloads running (RAM short) | 136.3, 140.3 | 106.7, 141.7 | 83.2, 50.2 |
| Apps closed, 20 GB free | 179.3, 162.4 | 169.3, 135.2 | 118.4, 125.1 |

Correction: my lab notebook and the board label the 136/140 and 179/162 pairs as "writing at 8K". The
raw run lines in `speed_runs.csv` (runs `1423`, `1425`, `1743`, `1744`) show they are the **short-chat** medians; the
8K figures are the middle column. The conclusion holds and is clearest at 100K, where the RAM-short runs fell to 83 and
50 tok/s against 118 and 125.

![Same file, three apps closed](../media/charts/CH03-three-apps-closed.png)

Decided: before quoting any speed, read the engine log for the line "RAM free ... they do not fit".

### 11. 2026-11-27: the RAM ceiling ruled out the biggest model

Board test 27, Qwen3.8-Flash-Next on 32 GB, was marked "not possible on this PC": the smallest uncensored file is 67 GB
and PolyStrata wants 48 GB of RAM for it. Board test 37 (64 GB RAM, pipelines to the laptop, a larger page file,
dual-boot Linux) stays "later", triggered by failures of the chat-plus-image tests or a need for weekly video.

One counter-example on the video side: the full MiniMax H3 video transformer (34 GB) ran on this PC despite being larger
than the 32 GB of RAM, because ComfyUI streamed its weights ([10-video.md](10-video.md)).

### 12. Ongoing: one big model on the card at a time

This is the one hard constraint. Every picture, video or song job saves the chat, unloads the chat model, runs ComfyUI,
stops ComfyUI and reloads the chat model. The image model and the chat model do not fit together. Hand-off timings are
in [02-inference-speed.md](02-inference-speed.md) and [09-images.md](09-images.md).

## Results summary

Free RAM against writing speed:

| Setup | Writing speed | Source |
|---|---|---|
| llama.cpp, 7.5 GB RAM free at start, pipelines running | 13 to 18 tok/s | run 2026-11-22 |
| llama.cpp, 13 GB RAM free at start | 51 to 59 tok/s | run 2026-11-22 |
| llama.cpp, pipelines paused | 67 tok/s | run 2026-11-22 |
| llama.cpp, final 2026-11-22 settings, PC quiet | 80 to 88 tok/s | run 2026-11-22 |
| Same, pipelines and emulator resumed | 62 to 68 tok/s | run 2026-11-22 |
| PolyStrata APEX I-MINI, apps open, downloads running (short chat) | 136.3, 140.3 tok/s | board test 14, two runs |
| Same file, apps closed, 20 GB free (short chat) | 179.3, 162.4 tok/s | board test 14 close-out, two runs |

RAM held by the chat model:

| When | RAM | Source |
|---|---|---|
| llama.cpp, 2026-11-22, 64K context | about 14 GB (plus about 10 GB VRAM) | run 2026-11-22 |
| llama.cpp, 2026-11-26, 128K context | about 18 GB | Stage 1 notes |
| llama.cpp asleep, before / after the cache cap | 4.2 GB / 0.5 GB | run 2026-11-22 |
| PolyStrata, same Q4_K_M file | 7.3 GB | board test 11 |

## What I rejected, and why

| Rejected | Why |
|---|---|
| Version 2 of the plan | Sized for a Linux box with all 12 GB free; a release with no binaries; a model needing about 44 GB RAM; RAM need of the alternative engine not costed; 32K context too small; best-case speeds only |
| Strata + Flash-Next on 32 GB | Does not fit. The one Strata pack that fits (a 58.5 GB download needing 27.6 GB of RAM and VRAM together) is lower quality |
| AirLLM | Dropped in the first research pass; no measured reason recorded |
| Flash-Next on 32 GB (board test 27) | Smallest uncensored file 67 GB; PolyStrata wants 48 GB of RAM |
| Long process freezes to quiet the PC | A 19-minute freeze killed pipeline runs |
| Four RAM sticks | Often will not hold 6000 MHz; two 32 GB sticks is the safe route (advice, not tested) |

## Problems and fixes

- **Paging at low free RAM.** Started with 7.5 GB free, Windows paged and speed fell about four times. Fix: close
  Chrome first; the harness refuses to start a server below 13 GB free.
- **Prompt cache growth.** The llama.cpp prompt cache filled its 8 GB default and stayed in RAM while the model slept.
  Fix: `cache-ram = 2048`; asleep the server now holds 0.5 GB.
- **Pipelines restarting themselves.** A supervisor script relaunched killed pipelines within seconds. Fix: stop the
  supervisor first.
- **Pipelines dying after a freeze.** Network-bound jobs did not survive a 19-minute suspend. Fix: stop cleanly or wait.
- **Misleading readings from a RAM-short engine.** I-MINI read 136 to 140 tok/s short chat with apps open and 162 to 179
  clean. Fix: check the engine log for "they do not fit" before trusting a number.

## Limits and open items

- The 64 GB figures are the vendor's, not mine. I have not bought or tested the upgrade.
- The board's slot count is from Windows, not from opening the case.
- The second-machine move is planned, not started, so all speeds in these docs were measured with the background
  automation either paused or accounted for.
- Whether cloud-drive sync costs chat speed is not measured.
- The free-RAM guard does not cover runs against an engine that is already loaded.

## Reproduce it

- Measure your own card's free VRAM with nothing loaded (`nvidia-smi --query-gpu=memory.used --format=csv`) and your
  free RAM before loading a model; on a GPU without integrated graphics, expect the desktop to take 1.5 to 3 GB.
- Run [../scripts/bench/stage1.py](../scripts/bench/stage1.py) `check`, then `run` with controls on both sides (method
  in [02-inference-speed.md](02-inference-speed.md)). The 13 GB guard is the constant `MIN_FREE_RAM_GB`; set it to your
  model's RAM footprint.
- For an engine that is already running, use `stage1.py ext <port> <model id> <label> [context]` and read the engine's
  own log for a RAM shortfall line before quoting the number.
- [../scripts/doctor.py](../scripts/doctor.py) checks free RAM, VRAM holders and the services this stack expects
  ([14-operations.md](14-operations.md)).
- Data: [../data/speed_runs.csv](../data/speed_runs.csv) holds every speed run with free RAM and VRAM at the time of
  the run (columns `ram_free_gb`, `vram_mib`).
