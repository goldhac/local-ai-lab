# Media

Everything here was made on my PC (RTX 5070 12 GB) or is a chart I drew from the numbers in the docs. People in the
pictures and clips are generated, not real.

## charts/

Rebuilt by [`scripts/charts`](../scripts/charts/). A footer that says "chunk NN" points to `docs/NN-*.md`.

- `core-1` to `core-6`: the six headline charts (speed, quality vs speed, prompt injection, refusals vs drift, GPU hand-off, RAM held).
- `CH01` to `CH37`: one chart per post topic. CH22, CH23 and CH38 are not published (their labels describe third-party papers).

## clips/

Re-encoded for the repo: H.264, 640 px wide, 24 fps (from 1280x704 or 1920x1088 originals). GIFs are 4-second previews
for inline display; the MP4 next to each one is the full clip.

| File | What | Original |
|---|---|---|
| `ltx-fox-1280x704-5s.mp4` + `ltx-fox-preview.gif` | LTX-2.5, one stage, fox in snow | 1280x704, 5 s |
| `ltx-barista-1280x704-5s.mp4` + `ltx-barista-preview.gif` | LTX-2.5, one stage, cafe barista | 1280x704, 5 s |
| `ltx-2stage-barista-1920x1088-5s.mp4` | LTX-2.5, two stages (render half size, upscale x2) | 1920x1088, 5 s |
| `ltx-tool-musician-15s-2stage.mp4` | Made through the chat tool, two stages, with sound | 1280x704, 15 s |
| `h3tiny-fox-1280x704-5s-turbo.mp4` + `h3tiny-fox-preview.gif` | MiniMax H3-Tiny, 8-step turbo, same fox prompt | 1280x704, 5 s |
| `picture-to-video-explorer-5s.mp4` + `picture-to-video-preview.gif` | Picture to video with sound, from a generated character | 5 s |

## images/

| File | What |
|---|---|
| `krea2-first-test.jpg` | First Krea 2 Turbo picture on this card |
| `04-qwen.jpg` | Qwen-Image 2.1 Turbo picture |
| `page-edits.jpg`, `sheet-edit-3.jpg` | Qwen-Image edits: before and after |
| `edit-tool-check.jpg` | The edit tool's check: original, recoloured, turned to night |
| `cutout_compare.png` | Background removal, BiRefNet vs Lucida, on flat magenta |
| `picture_to_video.jpg` | Source character and frames from the picture-to-video clip |
| `cmp-01-1280x704.jpg`, `cmp-fox-ltx-tiny-full.jpg` | Video frame comparisons (one vs two stages; LTX vs H3-Tiny vs H3) |
| `moved_words.png`, `text_swaps_1_of_3.png` | Scan-text swaps on synthetic test pages (fictional names) |
