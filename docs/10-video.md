# 10. Video with sound: LTX-2.5, its limits, and MiniMax H3

On 2026-11-27 I added video with sound to the stack. LTX-2.5 (22B, distilled, int8) worked on the first run and went
into the same MCP tool server that already made pictures ([09-images.md](09-images.md)), so any chat client can ask for
a clip the same way it asks for a picture. The same evening I measured the card's limits (longest clip **41 s**, set by a
ComfyUI node and not by VRAM; largest frame **2560x1440**), tested and adopted LTX's own two-stage route (**15 to 28
percent faster** at the same measured sharpness), added picture-to-video, and compared MiniMax H3 and H3-Tiny against
LTX. H3 followed the prompts better and took about four times as long. On 2026-11-28 I wired H3-Tiny in as an opt-in
"high" quality.

Everything ran on one RTX 5070 12 GB, i7-14700F, 32 GB DDR5, shared with the chat model.

![LTX-2.5 fox, 1280x704, 5 s](../media/clips/ltx-fox-preview.gif)

[LTX-2.5 fox clip, 1280x704, 5 s, with sound (MP4)](../media/clips/ltx-fox-1280x704-5s.mp4)

## Context and setup

| Part | Detail |
|---|---|
| Video model | LTX-2.5 distilled, `ltx-2.5-22b-distilled-transformer-comfy-int8-convrot`, 21.50 GB |
| Text encoder | Gemma-4 12B with projection, int8 ConvRot, 15.37 GB |
| VAEs | video 1.47 GB, audio 0.36 GB (38.7 GB for the four files) |
| Upscaler (added later) | `ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors`, 995,778,752 bytes |
| Graph | first stage of ComfyUI's `video_ltx2_5_t2v` template: 8 steps, euler_ancestral, cfg 1, 24 fps, with sound |
| Second model | MiniMax H3: template `video_minimax_h3_t2v`, pruned "Tiny" transformer int8 20.97 GB, full transformer int8 34.04 GB, Qwen3-VL 32B encoder nvfp4 15.69 GB, 8-step turbo LoRA 1.96 GB, video VAE int8 2.81 GB, audio VAE 0.61 GB |
| ComfyUI | 0.46.0 portable, PyTorch 2.14.1, CUDA 13.0 |
| Tool | [`image_tool.py`](../scripts/image_tool.py): `video(prompt, seconds=5, width=1280, height=704, seed=None, image=None, quality=...)` |
| Client limit | Goose, Pi and the llama.cpp chat page give a tool call 600 s in total |

Every file was checked against its published SHA-256 before use. The LTX repository is gated; I accepted the gate after
reading its data-sharing terms (your Hugging Face email and username go to Lightricks, with a stated marketing use and an
opt-out). The H3 files on Comfy-Org's repository are not gated, but the H3 licence is restrictive (see "Licences").

Two test prompts were used for every model comparison:

- **Barista:** a barista in a sunlit cafe pours steamed milk into a cup making a leaf pattern, looks up and smiles;
  close-up, steam; sound of milk pouring, cups and quiet chatter.
- **Fox:** a red fox trots through fresh snow in a pine forest at dawn, stops and turns its head toward the camera.

## Steps, in order

### 1. Download (2026-11-27, 1:45 to 2:30 pm)

Four LTX files, 38.7 GB (my estimate beforehand was "about 37"). A small script checked each file's SHA-256 against the
values from the Hugging Face API and moved it into ComfyUI. A script-triggered batch of browser downloads was blocked
after the first file; one navigation per file worked. Not fetched then: the 1.0 GB latent upscaler (fetched in step 7)
and the Gemma prompt enhancer (never fetched).

### 2. Test 18: one stage (6:02 to 6:08 pm)

[`scripts/bench/ltx_video_test.py`](../scripts/bench/ltx_video_test.py) runs the template's first stage. It worked on
the first run.

| Size | Length | Barista (first clip) | Fox | VRAM after |
|---|---|---|---|---|
| 768x448 | 4 s (97 frames) | 63.8 s | 36.0 s | 6.5 to 6.7 GB |
| 1280x704 | 5 s (121 frames) | 102.9 s | 83.4 s | 5.1 to 5.3 GB |

Output is h264 video plus aac audio. The first clip of each batch includes model loading.

- **Fox:** followed at both sizes: trots, stops, turns to camera.
- **Barista:** pours milk, looks up and smiles; but no leaf pattern, the shot changes mid-clip, and "barista" came out
  as a man at a table.
- **Sound** (ffmpeg volumedetect): barista mean -37 dB, peak -3 dB; fox -52 to -61 dB, nearly silent. Nobody listened at
  this stage; quality was judged from four frames per clip.

![LTX-2.5 barista, 1280x704, 5 s](../media/clips/ltx-barista-preview.gif)

[LTX-2.5 barista clip, 1280x704, 5 s, with sound (MP4)](../media/clips/ltx-barista-1280x704-5s.mp4)

### 3. Video in the tool (6:22 to 6:30 pm)

`image_tool.py` got `video_workflow()`, `video()`, a third MCP tool `video` (Goose, Pi and the chat page all see it from
the same server) and CLI `--video`. It reuses `render()`, so the chat model leaves the card and comes back exactly as it
does for a picture. First caps: 448 to 1280 a side, at most 1280x704 pixels, 1 to 5 s. The Goose viewer shows an .mp4 as
a player.

Tested through the MCP path as client "goose": one 1280x704 5 s clip in **155 s end to end** (chat model unloaded
6:25:30, clip done 6:27:25, chat model back 6:27:54), served as `video/mp4` with the cross-origin header. A save with a
path in the file name was refused, as designed.

### 4. Longer clips (6:32 to 6:49 pm)

| Size | Length | Render | VRAM after |
|---|---|---|---|
| 1280x704 | 10 s (241 frames) | 206.1 s (barista), 178.2 s (fox) | 5.1 GB |
| 768x448 | 20 s (481 frames) | 147.8 s (barista), 124.6 s (fox) | 6.2 GB |
| 800x480 | 20 s, through the tool | 196 s end to end | |

Six sampled frames per clip: subject, place and light stay the same from first to last frame; the 20-second barista
clip repeats the pour several times. I raised the cap to 20 s with width x height x seconds at most 1280 x 704 x 10, and
moved the check into `video_size()`.

**Mistake.** My first self-test called `video()` with (20 s, 800x480) as a "must fail" case. That was inside the new
budget, so it rendered a real clip and moved the chat model off the card for 3 minutes. The self-test now calls
`video_size()`, which validates and cannot render. Lesson: "must fail" cases should call the validator, never the real
function.

### 5. The length ceiling (7:03 to 7:45 pm)

A ceiling script ran the barista prompt, one stage, 24 fps, sampling VRAM and GPU temperature every 5 s, with a
20-minute limit per clip and a stop at 87 C.

| Size | Length | Result | Render | Peak VRAM | Peak temp |
|---|---|---|---|---|---|
| 768x448 | 40 s | ok | 325 s | 11,736 MiB | 71 C |
| 768x448 | **41 s** | ok | 323 s | 11,460 MiB | 71 C |
| 768x448 | 60 s | refused by ComfyUI, HTTP 400, before rendering | | | |
| 1280x704 | 20 s | ok | 488 s | 11,463 MiB | 73 C |
| 1280x704 | 30 s | ok | 918 s | 11,742 MiB | 73 C |
| 1536x864 | 5 s | ok | 141 s | 11,409 MiB | 72 C |
| 1920x1088 | 5 s | ok | 219 s | 11,452 MiB | 73 C |

**Why 41 s.** `LTXVEmptyLatentAudio.frames_number` has `max=1000` in ComfyUI's `comfy_extras/nodes_lt_audio.py`.
24 x 41 + 1 = 985 frames passes; 60 s (1,441 frames) is rejected. It is a ComfyUI node limit, not a card limit.

![The 41-second wall](../media/charts/CH27-41-second-wall.png)

Other observations: VRAM was full (11.4 to 11.7 of 12 GB) on every long or large clip, and time grows faster than
length (1280x704: 5 s about 90 s, 10 s about 190 s, 20 s 488 s, 30 s 918 s). The card never passed 73 C.

**Decision:** `VIDEO_BUDGET = 14_200_000` pixel-seconds. That allows up to 41 s at 768x448, 15 s at 1280x704 and 6 s at
1920x1088, with sides up to 1920. The budget exists because the clients give a tool call 600 s; it keeps a render near
5.5 minutes, leaving room for the chat-model swap. Longer jobs go through the bench scripts.

![Clip length budget](../media/charts/CH26-clip-length-budget.png)

### 6. The frame-size ceiling (7:46 to 8:17 pm)

| Size | Length | Result | Render | Peak VRAM | Peak temp |
|---|---|---|---|---|---|
| 2560x1440 | 5 s | ok, sharp (one frame checked) | 554 s | 11,450 MiB | 73 C |
| 3840x2176 | 5 s | cut off at the 20-minute limit | 1,200 s | 11,805 MiB | 49 C |

At 4K the card stayed full but cool (49 C) and free system RAM fell to 2.1 GB, so it was shuffling memory, not
computing. **Ceiling on this PC:** 41 s length, 2560x1440 size (9 minutes for 5 s). The chat tool stays capped at
1920x1088 because 554 s is too close to the 600 s tool limit.

### 7. Test 18e: two stages (8:20 to 8:58 pm)

I fetched the x2 latent upscaler (995,778,752 bytes, SHA-256 matched) and built `two_stage()` from the template's own
route: render at half size for 8 steps, `LTXVLatentUpsampler` x2, then 3 more steps with sigmas 0.85, 0.725, 0.4219, 0.
The final size must be a multiple of 64.

| Size | Prompt | One stage | Two stages | Saving |
|---|---|---|---|---|
| 1280x704 | barista | 102.9 s | 88 s | 15% |
| 1280x704 | fox | 83.4 s | 70 s | 16% |
| 1920x1088 | barista | 220 s | 159 s | 28% |
| 1920x1088 | fox | 220 s | 158 s | 28% |

Peak VRAM 11.4 to 11.6 GB, 64 to 73 C. The 1280x704 one-stage times are from test 18 (an earlier run); the 1920x1088
pairs ran back to back.

**Sharpness.** Edge variance (Laplacian) over three frames, one stage / two stages: 124/113 and 1485/1481 at 1280x704;
86/84 and 477/540 at 1920x1088. Level within noise. Compositions differ because the first stage starts from a different
latent size, so this is not a pixel-for-pixel comparison.

![Render small, upscale, finish faster](../media/charts/CH24-render-small-upscale.png)

![One stage against two stages, fox, 1280x704](../media/images/cmp-01-1280x704.jpg)

*Fox prompt at 1280x704, one stage and two stages side by side, same seed. The compositions differ because the first
stage starts from a different latent size; measured sharpness was level.*

[Two-stage barista at 1920x1088, 5 s (MP4)](../media/clips/ltx-2stage-barista-1920x1088-5s.mp4)

### 8. The tool switches to two stages (9:00 to 9:17 pm)

`video()` uses `video_two_stage()` when the final size is at least 1280x704 and both sides are multiples of 64. Smaller
clips stay one stage, because 768x448 would mean a 384x224 first pass. Tested as client "goose": 1280x704 for 15 s, the
longest full-size clip the tool allows, **266 s end to end** (unload 9:12:42, clip done 9:16:24, chat model back
9:16:56). The same man throughout; sound mean -29 dB, peak -12 dB.

[Tool output: musician, 1280x704, 15 s, two stages (MP4)](../media/clips/ltx-tool-musician-15s-2stage.mp4)

Then, in the real Goose desktop window: "Make a 5-second video ... candle" ran the video tool without an approval
prompt (always-allow works), two stages, **133 s end to end**. The clip plays inside the chat with Save and Open buttons.

### 9. Picture-to-video (9:55 to 10:30 pm, board V1)

`video(..., image=)`, the MCP `image` argument and CLI `--video-from <picture> <description>`. `with_start_image()`
follows ComfyUI's "LTX-2.5: Image to Video" template: `LTXVPreprocess` compression 18, `LTXVImgToVideoInplace` strength
0.7 in the first pass and 1.0 after the x2 upscale. The picture is scaled and centre-cropped to the clip size.

One clip: a generated explorer character (Krea, 107 s end to end, seed 4242) waving, 704x1280, 5 s, **264 s end to
end**. Face, clothes and bag stayed the same from first to last frame, with birdsong.

![Picture to video](../media/clips/picture-to-video-preview.gif)

[Picture-to-video explorer clip, 704x1280, 5 s (MP4)](../media/clips/picture-to-video-explorer-5s.mp4)

![Character and four frames](../media/images/picture_to_video.jpg)

*The start picture beside frames at 0, 1.7, 3.3 and 5 s.*

### 10. MiniMax H3: licence and download (2026-11-27, 9:53 pm)

Earlier that day I had marked the H3 tests blocked: the licence grant excludes several regions, including the one this PC
is in, and needs an application from there. I applied through MiniMax's licence page and received a licence authorisation by email at 9:53
pm. Then I fetched the five files the template names (42.0 GB) and the full transformer (34.04 GB): 76.1 GB in all. My
written expectation beforehand: the 34 GB full transformer is bigger than the 32 GB of RAM, so it might page or fail.

### 11. Test 20: H3-Tiny, first clip (10:15 to 10:27 pm)

The first start failed at once: the H3 script imports the LTX ceiling script, which read `sys.argv[2]` at import time.
I moved the argv read under `if __name__ == "__main__"` and restarted at 10:14:50.

Barista, 1280x704, 5 s (124 frames), 8-step turbo LoRA: **353 s** (model init 59 s, then about 34 s a step), 11.5 GB,
72 C, free RAM down to 1.9 GB. H3-Tiny drew an actual barista at an espresso machine with a steel pitcher and latte art.
LTX had drawn a man at a cafe table pouring from a glass jug.

The second clip was killed at 10:21:30 pm; see "The render cut-off" below.

### 12. Tests 20 and 19: the rest, as one unattended night run

I gave one shell script the card for about 90 minutes. It chained the rest of test 20 (H3-Tiny fox at 8 steps, then the
barista at the full 20 steps), test 19 (full H3, barista then fox, stopping at the first failure) and a Heretic job (see
[13-heretic-weight-editing.md](13-heretic-weight-editing.md)). Before the first job it unloaded both chat model ports and
waited up to 60 s for VRAM to fall under 2,500 MiB; it stamped time, VRAM and free RAM before each job; at the end it
loaded the default chat model back and printed whether it was loaded.

From the log:

| Time | State before the job | Job | Render | Peak VRAM | Temp |
|---|---|---|---|---|---|
| 22:55:51 | VRAM 946 MiB, 15.7 GB RAM free | H3-Tiny fox, 8 steps | 323 s | 11,429 MiB | 72 C |
| | | H3-Tiny barista, 20 steps, no LoRA | 662 s | 11,597 MiB | 74 C |
| 23:12:32 | 937 MiB, 9.8 GB free | full H3 barista, 8 steps | 350 s | 11,418 MiB | 73 C |
| | | full H3 fox, 8 steps | 340 s | 11,445 MiB | 73 C |
| 23:24:28 | | Heretic job started | | | |
| 00:25:19 | | "done; default model loaded: True" | | 11,287 MiB after | |

![Three experiments overnight](../media/charts/CH32-three-experiments-overnight.png)

**Results (one clip per prompt per model, same seeds as LTX):**

- H3 followed both prompts better. Barista: as in step 11. Fox: H3 gave the side-on tracking shot the prompt asked for,
  with sharper fur; LTX missed the tracking shot but got the dawn light, which H3 did not.
- Full H3 ran even though its 34 GB transformer is larger than system RAM (ComfyUI streamed it), at the same speed as
  Tiny, and with the same seed drew nearly the same frames. No visible gain.
- 20 steps without the LoRA changed the shot instead of improving it, at about twice the time.
- Sound in every clip; H3's was quieter (mean -42 to -50 dB).

![H3-Tiny fox, 1280x704, 5 s](../media/clips/h3tiny-fox-preview.gif)

[H3-Tiny fox clip, 1280x704, 5 s, 8-step turbo (MP4)](../media/clips/h3tiny-fox-1280x704-5s-turbo.mp4)

![LTX, H3-Tiny and full H3 on the fox prompt](../media/images/cmp-fox-ltx-tiny-full.jpg)

*Fox prompt, same seed, two frames each. Columns: LTX-2.5 (left), H3-Tiny (middle), full H3 (right). LTX walks toward
the camera in dawn light; both H3 models give the side-on tracking shot, and Tiny and full are nearly the same picture.*

![Speed against the right barista](../media/charts/CH25-speed-vs-right-barista.png)

**Verdict:** on these two prompts H3-Tiny at 8 steps is the better video model at about four times LTX's time; full H3
adds nothing.

### 13. Clean-up and the "high" option (2026-11-28)

- 12:08 to 12:15 am: I deleted the full H3 transformer (34 GB). H3-Tiny's files stay.
- Before 12:40 am: `video(..., quality="high")` runs `h3_workflow()` (the template's res_multistep sampler, simple
  schedule, no CFG, the 8-step LoRA at strength 1) with `h3_size()` limits: at most 1344x768 and 5 s, no start picture.
  The MCP tool description tells the model to use it when the user asks for the best or highest quality.
- 1:15 am: checked end to end through the MCP path as client "goose": a street-food vendor prompt, 1280x704, 5 s,
  **355 s end to end**, inside the 600 s tool limit, and the clip follows the prompt. (An earlier version of my notes
  said this path had no recorded run; that was stale, and this run is the correction.)

## Results

### LTX-2.5 render times (render only)

| Size | Length | One stage | Two stages | Peak VRAM, temp |
|---|---|---|---|---|
| 768x448 | 4 s | 63.8 s (first, cold), 36.0 s | | 6.5 to 6.7 GB after |
| 1280x704 | 5 s | 102.9 / 83.4 s | 88 / 70 s | 11.6 GB, 67 C (two stages) |
| 1280x704 | 10 s | 206.1 / 178.2 s | | 5.1 GB after |
| 768x448 | 20 s | 147.8 / 124.6 s | | 6.2 GB after |
| 1280x704 | 20 s | 488 s | | 11,463 MiB, 73 C |
| 1280x704 | 30 s | 918 s | | 11,742 MiB, 73 C |
| 768x448 | 40 s / 41 s | 325 / 323 s | | 11,736 / 11,460 MiB, 71 C |
| 768x448 | 60 s | refused (HTTP 400) | | |
| 1536x864 | 5 s | 141 s | | 11,409 MiB, 72 C |
| 1920x1088 | 5 s | 219 to 220 s | 158 to 159 s | 11.4 to 11.5 GB, 73 C |
| 2560x1440 | 5 s | 554 s | | 11,450 MiB, 73 C |
| 3840x2176 | 5 s | not finished at 1,200 s | | 11,805 MiB, 49 C |

"After" means VRAM in use after the job (from the first test script, which did not sample a peak).

### Through the tool, end to end (includes the chat-model swap)

| Clip | Time |
|---|---|
| 1280x704, 5 s, one stage (MCP as Goose) | 155 s |
| 800x480, 20 s | 196 s |
| 1280x704, 15 s, two stages | 266 s |
| Goose window, 5 s candle, two stages | 133 s |
| Picture-to-video, 704x1280, 5 s | 264 s |
| H3-Tiny "high", 1280x704, 5 s | 355 s |

### LTX against H3, 1280x704, 5 s, render only

| Model | Barista | Fox | Peak VRAM, temp |
|---|---|---|---|
| LTX-2.5, two stages | 88 s | 70 s | 11.4 to 11.6 GB, 64 to 67 C |
| H3-Tiny, 8-step LoRA | 353 s | 323 s | 11.4 to 11.5 GB, 72 C |
| H3-Tiny, 20 steps, no LoRA | 662 s | not run | 11,597 MiB, 74 C |
| Full H3, 8-step LoRA | 350 s | 340 s | 11.4 GB, 73 C |

### Tool limits

| Size | Longest clip |
|---|---|
| 768x448 | 41 s |
| 1280x704 (default), 704x1280 | 15 s |
| 1920x1088 | 6 s |
| H3 "high" | 1344x768, 5 s |

Downloads: LTX-2.5 38.7 GB plus the 1.0 GB upscaler; H3 76.1 GB (42.0 GB template set plus 34.04 GB full transformer,
later deleted).

## Methodology notes

- Two fixed prompts and fixed seeds for every model comparison; one clip per prompt per setting. These are
  observations, not statistics.
- Render times come from the bench scripts (queue to output file); end-to-end times come from the tool log and include
  unloading and reloading the chat model.
- VRAM and temperature were sampled every 5 s by `nvidia-smi` in the ceiling, two-stage and H3 scripts.
- Quality was judged by me from sampled frames (four to six per clip) and, for sound, by ffmpeg volumedetect. Sharpness
  used edge variance over three frames.

## Licences

| Model | What I recorded |
|---|---|
| LTX-2.5 | Gated on Hugging Face; LTX-2 Community License. Free for entities under US$10M annual revenue per the model card. Its use policy (Attachment A) bans uses such as minors, non-consensual impersonation and harassment; item 5 requires labelling machine-made content when it is posted; item 19 bans disabling safety features or content filters. No filter or watermark was active in the local graph I ran, and I did not change one. No territorial exclusion is recorded, but I did not read the full licence text. |
| MiniMax H3 | MiniMax Community License. The grant covers a territory defined as worldwide minus the EU, the UK, South Korea and the United States; the README links an application form for those regions. I applied and received authorisation before downloading. The licence text has been revised after release before, so check the current version. This is a reading of the text, not legal advice. |

Links are in [16-sources.md](16-sources.md).

## What I rejected, and why

- **Chaining clips from the last frame to pass 41 s:** not built; later research (doc 12, test 38) advised against it
  because colour and identity drift build up. Fresh opening frames per shot and clean cuts instead.
- **Sizes above 1920x1088 in the chat tool:** 2560x1440 works but takes 554 s, too close to 600 s; 4K did not finish
  in 20 minutes.
- **One stage at 1280x704 and above:** two stages is 15 to 28 percent faster at level sharpness.
- **Two stages below 1280x704:** the first pass would be 384x224.
- **Full H3:** same speed and nearly the same frames as Tiny; deleted.
- **H3 at 20 steps:** twice the time, a different shot, no gain.
- **H3 as the default:** about four times slower than LTX; opt-in "high" only.
- **The Gemma prompt enhancer:** never downloaded or tested.

## Problems and fixes

| Problem | Fix |
|---|---|
| Gated repo; the command line was not signed in | Accepted the gate in the browser after reading its data-sharing terms; one download per navigation; SHA-256 checked |
| Browser blocked a script-triggered batch of downloads | One navigation per file |
| Self-test rendered a real clip (3 minutes off the card) | Self-test calls `video_size()`, which cannot render |
| 60 s clip refused with HTTP 400 | Traced to the audio node's 1,000-frame max; tool capped at 41 s |
| 4K render stalled (49 C, 2.1 GB RAM free) | Accepted as past this PC's usable range |
| H3 script failed at start: an imported script read argv at import | argv read only when run as a script |
| H3-Tiny's second clip killed at 10:21:30 pm | `comfy_busy()`, then `gpu.lock` (below) |

### The render cut-off (2026-11-27, 10:21 pm)

- I had test 20 rendering in ComfyUI from about 10:15 pm. Its first clip had finished; the second was rendering.
- In parallel I was running a scan-text crop test ([11-scan-text.md](11-scan-text.md)) that called
  `image_tool.py --edit`. The tool did not then check whether ComfyUI was busy. ComfyUI took 5 minutes to answer because
  it was busy with H3; the tool log at 22:20:07 shows 11,353 MiB in use, the H3 render still on the card.
- When the edit finished, `release_comfy()` stopped every process under the ComfyUI folder at 22:21:30. That killed the
  H3 render, and also killed the crop test's own script twice, because it ran on ComfyUI's bundled Python (exit 127).
- My first write-up blamed the Goose client. The logs showed it was my own parallel test, and I corrected the record
  and the board.
- **Fix, the same night:** `comfy_busy()` reads ComfyUI's `/queue`; `render()` refuses while another job is running and
  skips its shutdown if another job was queued meanwhile. Checked with fake queue data and `--selftest`, not against a
  real long job at the time. The H3 bench scripts called the start/stop helpers directly and so did not get the check;
  on 2026-11-28 a shared `gpu.lock` taken inside `ensure_comfy()` closed that gap ([14-operations.md](14-operations.md)).

## Limits and what is still open

- One clip per prompt per setting; two prompts in all for the model comparison.
- Sound was measured by level and spot-checked, not rated.
- Picture-to-video was tested on one clip at one size.
- Clips longer than 41 s need either a patched ComfyUI node or shot-by-shot assembly; neither is built.

## Reproduce it

- Tool: [`scripts/image_tool.py`](../scripts/image_tool.py) (`video_workflow()`, `video_two_stage()`,
  `with_start_image()`, `video_size()`, `VIDEO_BUDGET`, `h3_workflow()`, `h3_size()`, `video()`, `comfy_busy()`).
  CLI: `python image_tool.py --video "<prompt>"`, `--video-from <picture> "<prompt>"`.
- Bench: [`scripts/bench/ltx_video_test.py`](../scripts/bench/ltx_video_test.py) (test 18; the ceiling, two-stage and H3
  scripts are variations on its `run()` helper and are not in this repo).
- Data: [`data/video_timings.csv`](../data/video_timings.csv), one row per LTX, H3 and picture-to-video run, with
  render-only and end-to-end times marked.
