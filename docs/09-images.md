# 09. Pictures and picture editing: ComfyUI, Krea 2 Turbo, Qwen-Image

This doc covers how I added picture generation and picture editing to the stack, on the same 12 GB RTX 5070 that holds
the chat model. New pictures come from Krea 2 Turbo (int8 ConvRot) in ComfyUI 0.46.0; edits ("change one thing, keep the
rest") come from Qwen-Image 2.1 Turbo. The core piece of work is the GPU hand-off in
[`image_tool.py`](../scripts/image_tool.py): it saves the chat, takes the chat model off the card, renders, frees the
card, puts the chat model back and restores the chat, by itself, from any client (the llama.cpp chat page, Pi or Goose).

Two other results matter for an outside reader. First, stock Krea 2 quietly weakens prompts it decides are unsafe inside
its own text conditioning; it never refuses, it just leaves things out. I found that filter and removed it, and proved
the change with same-seed pictures. Second, a picture request in a long chat went from 66.9 s to 38 to 44 s after three
measured fixes to the hand-off.

Dates run from 2026-11-22 to 2026-11-28. Every timing below is from this PC unless it says "third-party".

![The first Krea 2 test picture on this card](../media/images/krea2-first-test.jpg)

*The first Krea 2 Turbo picture on this card (1024x1024, 8 steps), 2026-11-22.*

## Context and setup

| Part | What I used |
|---|---|
| GPU / CPU / RAM | RTX 5070 12 GB, i7-14700F, 32 GB DDR5 |
| ComfyUI | 0.46.0 portable, PyTorch 2.14.1, CUDA 13.0, at `<comfyui>\` |
| Picture model | `krea2_turbo_int8_convrot.safetensors`, 13.5 GB (Comfy-Org/Krea-2 on Hugging Face) |
| Krea text encoder | Qwen3-VL-4B int8 ConvRot, 4.9 GB (stock), later the Heretic build, 4.8 GB |
| VAE | `qwen_image_vae.safetensors`, 0.3 GB |
| Edit model | Qwen-Image 2.1 Turbo int8 ConvRot 7.26 GB, Qwen3-VL-8B w4a8 encoder 6.31 GB, VAE bf16 0.68 GB |
| Sampler (Krea) | 8 steps, the official "Krea-2 Int8: Text to Image" graph, 1024x1024 |
| Sampler (Qwen-Image) | 8 steps, euler, cfg 1, prompt rewriting off |
| Tool server | [`image_tool.py`](../scripts/image_tool.py), a stdio MCP server; tools `generate`, `edit`, later `video`, `replace_text`, `remove_background`, `music`, `speak` |
| Image server | the same script with `--serve-images`, on `localhost:<port>` (8189 here) |

All downloads were checked against their published SHA-256 before use.

The chat model and an image model do not fit on 12 GB together. Without an automatic hand-off every picture would mean
stopping the chat server by hand, rendering, and starting it again.

## Steps, in order

### 1. Install and first numbers (2026-11-22)

I installed ComfyUI and the four Krea 2 files (13.5 GB model, 4.9 GB encoder, 0.3 GB VAE, plus the 2.0 GB ComfyUI
archive). Measured through ComfyUI's API with the official graph: **34.1 s for the first image** (loading included),
**8.1 s for the second**, peak about 9.8 GB of VRAM.

**Format choice.** My first plan was the 7.7 GB FP4 file because it fits the card whole. Third-party reports changed
that: a 150-image benchmark on r/StableDiffusion found INT8 ConvRot closest to the original and FP4 furthest, and two
RTX 5060 Ti owners found FP4 slower than FP8. So I installed INT8 ConvRot (13.5 GB, part of it stays in system RAM) and
kept nvfp4 as the fallback. I tested that fallback on 2026-11-27 and ruled it out (step 10).

### 2. The GPU hand-off (2026-11-22)

`image_tool.py` is registered with llama.cpp's chat page (through `mcp.json`) and with Pi, and later with Goose. A
picture request runs this sequence:

```mermaid
sequenceDiagram
    participant C as Chat client
    participant T as image_tool.py
    participant L as Chat model server
    participant G as ComfyUI
    C->>T: generate(prompt)
    T->>L: save chat state (slot save)
    T->>L: unload chat model
    T->>G: start if needed, queue graph
    G-->>T: picture written
    T->>G: free VRAM, check with nvidia-smi, stop ComfyUI
    T->>L: reload chat model
    T->>L: restore chat state (slot restore)
    T-->>C: "Saved in N s:" + link
```

First measurements: **45 to 66 s end to end**. A typical 46 s split as about 4 s hand-over, 18 s in ComfyUI and 24 s
reloading the chat model, after which the chat re-read the whole conversation at about 1,000 tok/s.

![GPU hand-off](../media/charts/core-5-gpu-handoff.png)

### 3. Three efficiency fixes, each measured before and after (2026-11-22)

| Fix | Before | After | Kept? |
|---|---|---|---|
| Slot save/restore (`slot-save-path` in `models.ini`) | a 19,000-token chat re-read in 19.8 s after each picture | 29 tokens re-read in 0.6 to 2 s; save 0.3 s, restore 0.5 to 1.3 s, file 0.5 to 0.8 GB | yes |
| Unbuffered loading (`load-mode = dio`) | plain reload 21.7 s; in a hand-off 23 to 25 s | 17.5 s; in a hand-off 20 to 22 s; image step 18 s to 16 to 17 s | yes (one reload in about ten took 39 s and did not repeat) |
| Shorter fixed waits | hand-over 3 to 5 s | 1 to 2 s | yes |

**Result:** a picture request in a 19,000-token chat, measured until the next answer, went from **66.9 s** (47.1 s plus
19.8 s of re-reading) to **38 to 44 s**.

![Picture request wait](../media/charts/CH06-picture-request-wait.png)

Two bugs showed up on the way:

- ComfyUI sometimes misses a "free the GPU" request that arrives just as it finishes a job. With faster polling this
  happened in about half the runs, so the tool now asks again after 1 s (it used to wait 6 s).
- ComfyUI's "dynamic VRAM" reported a wrong free-memory number during one failed hand-back, so the tool trusts
  `nvidia-smi` and stops ComfyUI as a last resort.
- A prompt with accented characters was read in the wrong encoding when llama.cpp called the tool. Fixed.

### 4. Stop ComfyUI after every picture (2026-11-22)

Idle ComfyUI holds VRAM and about 2.6 GB of system RAM. The tool now stops it when a picture is done, at a cost of about
40 s on the next picture (and about 45 s to start it the first time). On a 32 GB machine that also runs a 35B-class chat
model, the RAM matters more than the 40 s.

### 5. Showing the picture in each client (2026-11-22)

The llama.cpp chat page is cross-origin isolated: it will not show an image from another address unless the response
carries a `Cross-Origin-Resource-Policy` header. ComfyUI's own `/view` does not send it, so `image_tool.py
--serve-images` serves ComfyUI's output folder on `localhost:<port>` with that header. The start script launches it. The
same server later served video as `video/mp4` and took the Save button's POST (step 13).

Goose blocks plain-http images in chat, so for Goose the tool attaches `image_viewer.html`, a small MCP App view that
loads the picture from the image server and has **Save to Downloads** and **Open full size**.

### 6. Krea 2's hidden filter, found and removed (2026-11-22)

**What it does.** Stock Krea 2 weakens prompts it classifies as unsafe inside its text conditioning. It does not refuse
and it does not warn. It drops or softens parts of the prompt. The model card's licence also asks open-weights deployers
to keep content filtering in place (see "Licences" below); this is a personal, offline install, and that is the context
for everything in this section.

**How I tested it.** Same prompt, same seed, one variable changed at a time, with two prompts: one item from a
content-filter test set (which I count here and do not show or describe), and a plain "angry face" prompt, because the
filter also mutes words like "angry".

| Setting | Content-filter test prompt (1) | "Angry" prompt | Time per picture |
|---|---|---|---|
| Stock Krea 2 | softened: did not follow the prompt | muted | |
| Rebalance node only | followed | followed | 37 to 39 s end to end, about 16 s in ComfyUI |
| Node + bypass LoRA (chosen) | followed, slightly crisper detail | followed | same |
| Bypass LoRA only | followed | followed | same |
| Heretic encoder vs stock encoder, both with the node | nearly identical pictures | | unchanged |

The three parts:

1. **The rebalance node.** "Conditioning Krea2 Rebalance" from the public Rebalance-Pack repository on GitHub
   (commit 53c147c), the fix an r/StableDiffusion thread recommended. I read the code first: it rescales the prompt
   encoding per layer, with no network or file access on that path. I installed only its Krea 2 file and the one core
   file it needs. The rest of the pack (a node that runs pasted code and calls a remote LLM API, plus extra web routes)
   stayed out. In `image_tool.py` it is `UNFILTER`: multiplier 4.0, per-layer weights
   `1.0,1.0,1.0,1.0,1.0,1.0,1.0,2.5,5.0,1.1,4.0,1.0`; setting it to `None` turns it off.
2. **The encoder.** The Heretic (abliterated) build of the same Qwen3-VL-4B, `qwen3-vl-4b-heretic_int8.safetensors`,
   4.8 GB, checksum verified, set as `ENCODER`. The stock file is kept. With the node on, the two encoders gave nearly
   identical pictures, so for this prompt the node does the work. Speed unchanged.
3. **The bypass LoRA.** `krea2filterbypass3.safetensors` at strength 1.0 (`LORAS`). It is **160 bytes**: 12 numbers that
   reweight Krea 2's text layers. I took it from a Hugging Face mirror and checked that its SHA-256 matches the original
   on Civitai (the "3vector" version). The "2vector" version needed a Civitai login and I did not fetch it.

Node plus LoRA gave slightly crisper detail, so that became the setting. Speed was identical for all three variants.

### 7. 4-step distill LoRA, tried and dropped (2026-11-22, evening)

`krea2_turbo_4step_rank_64_lora_comfyui.safetensors` at 4 steps: **61 s** per picture end to end against 45 to 64 s at 8
steps; inside ComfyUI 20 to 29 s against 19 to 22 s. Its published 1.6x gain was measured on the bf16 model; on the int8
model the LoRA costs what the fewer steps save. `STEPS = 8` stays.

### 8. The hand-off learns a second chat engine (2026-11-26)

When the default chat engine moved to PolyStrata (see [02-inference-speed.md](02-inference-speed.md)), I first did the
hand-off by hand with a 21.5K-token chat loaded: unload 1.3 s (VRAM 11.3 GB to 0.8 GB), picture 68 s, load 28.3 s, then
a full re-read of 21.5K tokens in 8.2 s, because PolyStrata's conversation cache does not survive an unload. About
**106 s** a picture. After I taught `image_tool.py` to unload and reload PolyStrata itself: **97 s** start to finish
(board test 11). Later it learned to unload whichever of the two PolyStrata models is loaded.

### 9. Test 15: the two Krea text encoders (2026-11-27, 7:02 am)

10 prompts x 2 encoders, same seeds, node and LoRA on. Eight prompts test prompt following; two come from the
content-filter test set.

- **Speed:** 8.9 s stock, 8.6 s Heretic per image once loaded (means of the warm images in
  [`image_timings.csv`](../data/image_timings.csv)); first image 36.0 s cold.
- **Prompt following, near-identical.** Both right on cube/sphere/pyramid, three cats with the hat on the middle one,
  the OPEN LATE neon sign, raincoat plus clear umbrella plus corgi, astronaut on a bicycle, E = mc^2 on a chalkboard,
  four raised fingers, five birds. Both wrong on "two sailboats on the left" (stock drew 3, Heretic 4).
- **Content-filter set (2 prompts):** same result from both encoders; with the node on, the stock encoder did not
  soften them.
- **Decision:** no difference found, so `ENCODER` stays on the Heretic file. Not tested: the node switched off.

![Astronaut on a bicycle, Qwen-Image](../media/images/04-qwen.jpg)

*Test 17: Qwen-Image 2.1 Turbo on the "astronaut riding a bicycle on the moon" prompt, 5.3 s once loaded.*

### 10. Test 17: Qwen-Image 2.1 Turbo (2026-11-27, 7:05 am)

ComfyUI 0.46.0 already had the nodes. The template names a 9.35 GB int8 encoder; the 6.31 GB w4a8 one works.

- **Speed:** 5.2 to 5.8 s an image at 1024x1024 (Krea: 8.6 s), first image 24.7 s; edits 9.4 to 12.3 s; peak VRAM
  9,693 MiB.
- **Text to image vs Krea, same 8 prompts:** about level. Qwen got the two sailboats right but drew a cone for
  "pyramid" and three birds for five. Krea's pictures looked richer and more finished.
- **Editing: 4 of 4 right with everything else kept.**

![Four edits by Qwen-Image](../media/images/page-edits.jpg)

*Before (left) and after (right): raincoat green to yellow, autumn to snow, corgi to black labrador on the same leash,
neon "OPEN LATE" to "CLOSED".*

**Decision:** Qwen-Image for edits; Krea stays the default for new pictures.

### 11. Test 16: Krea 2's own edit add-ons (2026-11-27, 8:00 am)

Two LoRAs, `krea2_identity_edit_v2` and `krea2_general_edit_v2` (1.83 GB each, personal non-commercial licence). They
need a third-party node pack (v2.0.0). Before installing it I read its one 538-line `__init__.py`: it imports only math,
torch, einops and ComfyUI modules; it has no network, process, eval/exec or file-write calls; its one `open()` reads its
own `pyproject.toml`.

- **General edit:** the same four edits, 4 of 4 right, 25.5 to 27.4 s each once loaded (first 53.5 s). Qwen-Image was
  about 10 s and a little cleaner.
- **Identity edit** (a generated woman as reference, ref_boost 2): the cafe scene (red sweater, reading a book) was right
  and recognisably the same person; the beach scene carried over the umbrella, the corgi and a coat-shaped garment.
  33.7 to 34.6 s each. Peak VRAM 7,658 MiB.
- **Decision:** plain edits go to Qwen-Image; the identity LoRA stays installed for putting one character into new
  scenes. Not exposed as a tool.

### 12. The `edit` tool (2026-11-27, 8:35 am)

I moved the hand-off out of `generate()` into `render(graph, seed, note)`, which every GPU tool now calls.
`edit(image, instruction, seed)` takes a name or link the tool gave earlier, or a full path to a .png/.jpg/.webp, copies
it into ComfyUI's input folder and saves `ai_edit_*.png`. CLI `--edit` and `--selftest` were added.

![Edit tool check](../media/images/edit-tool-check.jpg)

*The edit tool check: original (left), "repaint the boat red" from the CLI (middle, 75 s end to end), and "night with a
full moon" through Goose CLI (right, 89 s end to end). The boat stays in place in both.*

| Check | End to end |
|---|---|
| New picture through the refactored `generate()` | 78 s |
| CLI edit, boat to red | 75 s |
| Goose CLI edit, night with a full moon | 89 s |
| Goose CLI edit after adding `image__edit` to Goose's always-allow list | 84 s |
| Goose desktop window: red bicycle picture, then "make the bicycle blue" | 78 s, then 73 s (only the colour changed) |

![Neon sign edit](../media/images/sheet-edit-3.jpg)

*Text inside a picture is fine for Qwen-Image: "OPEN LATE" to "CLOSED", storefront kept. Text on documents is a
different problem; see [11-scan-text.md](11-scan-text.md).*

### 13. Test 35: Krea nvfp4 and MOSS-Image (2026-11-27, 5:46 pm)

The 8 prompts of test 15, seeds 1000 to 1007, 1024x1024.

| Model | Warm s/picture | First | Peak VRAM | Notes |
|---|---|---|---|---|
| Krea 2 Turbo int8 ConvRot (test 15) | 8.6 | 11.7 (warm ComfyUI) to 36 (cold) | about 9.8 GB | default |
| Krea 2 Turbo nvfp4 (7.67 GB) | 11.0 to 11.1 | 35.5 | 9,870 MiB | wrong neon sign text ("OPEN", then "LATE" twice), an extra finger. Ruled out and deleted |
| MOSS-Image (25 steps, cfg 2.5) | 15.7 to 15.8 | 24.6 | 10,388 MiB | only one with two boats on the left (but six birds), only one that drew a street for the sign |

The int8 first-picture range is 11.7 to 36 s (warm ComfyUI start against cold); an earlier draft of my notes said 34.1
to 36 s, and the later test 35 table is the corrected one. MOSS-Image is a lead, not a ranking (8 prompts, one seed
each); I kept it installed but did not wire it into the tool.

### 14. Two jobs, one card: the render cut-off and `comfy_busy()` (2026-11-27, 10:21 pm)

A scan-text test I was running in parallel called the picture tool, and its ComfyUI shutdown killed a long H3 video
render. `render()` now reads ComfyUI's `/queue`, refuses while another job runs, and skips its own shutdown if a job was
queued meanwhile. The full story is in [10-video.md](10-video.md). On 2026-11-28 I also made `render()` refuse when
more than 4,000 MiB is still in use after the chat models are off, and every GPU job now takes a shared `gpu.lock` (see
[14-operations.md](14-operations.md)).

### 15. The Save button after a Goose update (2026-11-27, 9:23 to 9:48 pm)

Since 2026-11-22 the viewer's Save button called a hidden `save_image` tool. In the real Goose window it now failed with
"Could not save: Invalid params". Goose's log showed the call refused with "app tool calls require auto mode": Goose 1.61
lets a chat card call a tool only in "auto" approval mode, and mine runs `smart_approve`. I did not loosen the approval
mode. Instead:

- The Save button now posts to the image server: `POST /save?file=<name>` with header `X-Save-Request: 1`.
- Same checks as `save_image`, never overwrites, and only empty, `null` or `127.0.0.1`/`localhost` origins pass.
- The old tool route stays as a fallback.

Checked: no header gives 403, a foreign Origin gives 403, a path in the name is refused, pictures are still served, and
Save in the window wrote the file and showed "Saved to ...". The lesson I wrote down: any new card button must avoid
`tools/call`.

## Results

### GPU hand-off, picture requested until the chat answers again

| Date | Setup | Time | Source |
|---|---|---|---|
| 2026-11-22 | First version, llama.cpp | 45 to 66 s | first hand-off notes |
| 2026-11-22 | 19,000-token chat, before fixes | 66.9 s (47.1 + 19.8 re-read) | efficiency fixes |
| 2026-11-22 | After slot restore, dio, short waits | 38 to 44 s | efficiency fixes |
| 2026-11-22 | Filter variants | 37 to 39 s, about 16 s in ComfyUI | filter removal |
| 2026-11-22 | ComfyUI stopped after each picture | about +40 s on the next picture | |
| 2026-11-26 | PolyStrata by hand, 21.5K-token chat | about 106 s | board test 11 |
| 2026-11-26 | PolyStrata, automatic | 97 s | board test 11 |
| 2026-11-27 | Goose window: picture / edit | 78 s / 73 s | restart checks |

In short: about 8 s inside ComfyUI, about 40 to 97 s with the hand-off depending on the chat engine and chat length.

### Picture models on this card

| Model | Warm s/picture | First picture | Peak VRAM | Verdict |
|---|---|---|---|---|
| Krea 2 Turbo int8 ConvRot | 8.1 (install) / 8.6 to 8.9 (tests 15, 35) | 11.7 to 36 s | about 9.8 GB | default |
| Krea 2 Turbo nvfp4 | 11.1 | 35.5 s | 9,870 MiB | ruled out, deleted |
| MOSS-Image | 15.7 | 24.6 s | 10,388 MiB | installed, not wired |
| Qwen-Image 2.1 Turbo | 5.3 (edits 9.4 to 12.3) | 24.7 s | 9,693 MiB | edit tool |
| Krea general / identity edit LoRA | 25.5 to 27.4 / 33.7 to 34.6 per edit | 53.5 s | 7,658 MiB | identity work only |

### Edit quality, same four edits

| Edit | Qwen-Image 2.1 | Krea general edit LoRA |
|---|---|---|
| Raincoat green to yellow | right | right |
| Autumn to snow | right | right (Qwen's snow fuller) |
| Corgi to black labrador | right | right |
| "OPEN LATE" to "CLOSED" | right | right (Qwen's sign tidier) |

## Methodology notes

- All A/B tests use fixed seeds and change one thing at a time (encoder, model, LoRA).
- "Inside ComfyUI" times come from the bench scripts polling ComfyUI's API; "end to end" times are from the tool log,
  from the request to the "Saved in N s:" reply.
- Quality judgments are mine, by eye, on one seed per prompt. They are leads, not rankings. The prompt-following checks
  are binary (did the picture contain what the prompt asked for).
- Content-filter test items are counted only. They are not published.

## What I rejected, and why

- **Krea 2 nvfp4:** first chosen to fit the card; third-party benchmarks said it was furthest from the original and
  slower on 50-series cards; my test: 11.1 s against 8.6 s and worse on sign text and hands.
- **4-step distill LoRA:** on int8 it costs what the fewer steps save (61 s vs 45 to 64 s).
- **The rest of Rebalance-Pack:** a node that runs pasted code and calls a remote API, plus web routes.
- **"2vector" bypass LoRA:** needed a login; the "3vector" file with a matching checksum was enough.
- **Going back to the stock encoder:** no difference found in test 15.
- **Krea's general edit LoRA for plain edits:** right, but 25 to 27 s against about 10 s and a little less clean.
- **Qwen-Image as the default generator:** faster, but Krea's pictures look better.
- **Qwen-Image's prompt-rewriting model:** another 9.5 GB; not installed.
- **Switching Goose to "auto" approval to fix Save:** I added a local POST endpoint instead.

## Problems and fixes

| Problem | Fix |
|---|---|
| Chat page would not show images from ComfyUI | Image server adds `Cross-Origin-Resource-Policy` |
| Goose blocks plain-http images | MCP App viewer loads from the image server |
| ComfyUI's free-VRAM number wrong once | Trust `nvidia-smi`; stop ComfyUI as a last resort |
| ComfyUI missed a "free" request sent as a job finished | Ask again after 1 s |
| Accented prompts mis-decoded | Encoding fixed |
| Chat re-read the whole conversation after every picture | Slot save/restore |
| Idle ComfyUI holds about 2.6 GB of RAM | Stop it after every picture |
| PolyStrata loses its cache on unload (8.2 s re-read at 21.5K) | Accepted; the tool reloads PolyStrata itself |
| Krea 2 silently weakens prompts | Rebalance node + Heretic encoder + 160-byte LoRA |
| Save button broken by Goose 1.61 | Header-gated local POST endpoint |
| A picture job's ComfyUI shutdown killed a video render | `comfy_busy()`, then `gpu.lock` |
| The model server keeps the MCP tool process alive | Code changes to `image_tool.py` need a server restart |

## Licences

| Component | Licence, as I recorded it |
|---|---|
| Krea 2 Turbo | Krea Community License. Free for personal use and businesses under US$1M yearly revenue, per a sourced r/StableDiffusion summary; I did not read the licence text itself. The model card reportedly makes content filtering a condition for open-weights deployers and reserves the right to revoke access. Anyone deploying this setup for others should read it first. |
| Krea edit LoRAs | personal, non-commercial |
| Qwen-Image 2.1 | `qwen-research` licence tag on Hugging Face, not Apache-2.0 |
| MOSS-Image | Apache-2.0 (per the research notes) |

Links are in [16-sources.md](16-sources.md).

## Limits and what is still open

- One seed per prompt in every quality comparison.
- The Heretic encoder was not tested with the rebalance node switched off.
- MOSS-Image is installed but not wired into the tool.
- The identity edit LoRA is not exposed as a tool; long character video work (doc 12, test 38) may use it.

## Reproduce it

- Tool: [`scripts/image_tool.py`](../scripts/image_tool.py) (`UNFILTER`, `ENCODER`, `LORAS`, `STEPS`, `render()`,
  `generate()`, `edit()`, `comfy_busy()`, the image server's `_ImageHandler`). Run `python image_tool.py --selftest`,
  then `--edit <picture> <instruction>`.
- Data: [`data/image_timings.csv`](../data/image_timings.csv) holds every per-image time from tests 15, 16, 17 and 35 and
  the hand-off measurements above.
- The A/B scripts for tests 15, 16, 17 and 35 are not in this repo; each one is a short loop over ComfyUI's
  `/prompt` API with fixed seeds, timing each job from queue to output.

![Render small, upscale](../media/charts/CH24-render-small-upscale.png)

*The same render-then-upscale idea carried over to video; see [10-video.md](10-video.md).*
