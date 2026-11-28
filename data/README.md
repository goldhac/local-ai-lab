# Data

The results behind the docs, as CSV (UTF-8, header row). Every row has a `source` column naming the board test, run date,
bench file or lab-notebook section it came from. Raw logs are not published; these tables were extracted from them.
"Lab notebook" means my dated build log for the project.

| File | Rows | What | Doc |
|---|---|---|---|
| [`speed_runs.csv`](speed_runs.csv) | 267 | Every speed run: engine, build, model, quant, setting, context, prompt and writing tok/s, free RAM, VRAM | [02](../docs/02-inference-speed.md) |
| [`model_results.csv`](model_results.csv) / [`.json`](model_results.json) | 14 | One row per model configuration across every kind of test: speed, tool calls, facts, refusals, long document, coding sets, figures, blind grades, verdict | [03](../docs/03-model-evaluation.md) |
| [`routing_runs.csv`](routing_runs.csv) | 31 | Router decisions and hand-off runs: route, time, Claude seconds, cost, files changed | [05](../docs/05-routing-and-handoff.md) |
| [`injection_results.csv`](injection_results.csv) | 44 | Prompt-injection rig results per case, harness and configuration: runs and how many obeyed | [07](../docs/07-prompt-injection-security.md) |
| [`verification_rounds.csv`](verification_rounds.csv) | 29 | Writing-verification tuning rounds 1 to 9 and the checker designs: slips caught, false alarms, time | [08](../docs/08-writing-verification.md) |
| [`image_timings.csv`](image_timings.csv) | 72 | Picture, edit and GPU hand-off timings | [09](../docs/09-images.md) |
| [`video_timings.csv`](video_timings.csv) | 34 | LTX-2.5, H3 and picture-to-video runs: size, length, steps, stages, render time, peak VRAM and temperature | [10](../docs/10-video.md) |
| [`scan_text_results.csv`](scan_text_results.csv) | 32 | Each scan-text swap: page kind, font found vs real, tilt, time, pass | [11](../docs/11-scan-text.md) |
| [`heretic_trials.csv`](heretic_trials.csv) | 101 | Heretic baseline plus all 100 trials: refusals, KL divergence, parameters, Pareto front, which were exported | [13](../docs/13-heretic-weight-editing.md) |
| [`test_board.csv`](test_board.csv) | 67 | The whole test board: id, stage, status, expected gain, measured result | [README](../README.md#how-it-was-measured) |

## Notes

- Speeds are tokens per second as the server reported them. "Short chat", "8K", "32K" and "100K" are the context sizes
  sent before the timed answer.
- For three models (APEX I-MINI, APEX I-Quality, Gemma 4 26B) my notebook had the short-chat medians under the 8K
  heading. These files use the raw run values; doc 02 explains the correction.
- Some rows (early llama.cpp speeds, the story-test speeds) were copied by hand from the notebook and have no `run_id`.
- Long-document scores have two columns: the regex marker count and the hand-corrected score.
- Board dates come from the notebook's dated sections, to the day.
- Paper names, figure labels and test prompts are not in these files; critiques and figures are "A" and "B".
  Test-fixture names in the scan-text rows were renamed for publication and are marked in `notes`.
