# 16. Sources: the public links behind the third-party numbers

Every number in docs 01 to 15 that I did not measure on this PC comes from someone else: a Reddit post, a model card,
an engine's own docs, a leaderboard, a GitHub issue. This page lists those links, grouped by topic, each with the
number or claim it supports and the doc that uses it.

How to read it:

- **These are other people's numbers.** The docs mark them as third-party, and this page keeps the tags from my
  2026-11-25 research report: **[others]** (someone else's measurement), **[claim]** (a vendor's or uploader's own
  number), **[estimate]** (a derived or commenter's figure). Numbers I measured myself are in the docs and in
  [`../data/`](../data/), not here.
- **Reddit threads were read through a search index** (post text and top comments only, doc
  [15](15-lessons-learned.md) lesson 26), so a Reddit link supports what that excerpt said, not the whole thread.
- **Dates** are the post or release dates as recorded at collection time (2026-11-22 to 2026-11-27). I did not
  re-open every link for this page; pull-request and issue states may have changed since.
- Only public pages are listed. Links that pointed to individuals' social-media accounts or private community posts
  were removed.

## Quick index: third-party numbers quoted in the docs

| Doc | Number or claim | Link |
|---|---|---|
| 01 | Strata on an RTX 5070 with 64 GB RAM: Qwen3.8-Flash-Next Q2_0 94 tok/s short, 76 at 128K; IQ3_S 53 and 46 [claim] | https://github.com/Niko1221/Strata/blob/main/docs/MODELS.md |
| 02, 03 | The heretic Q4_K_M: 10 refusals in 100 against 83 for the original [claim, uploader] | https://huggingface.co/llmfan46/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-GGUF |
| 02 | RTX 5070 on Linux with `--fit`: 64 tok/s [others] | https://www.reddit.com/r/Qwen_AI/comments/1t6adlv/rtx5070_qwen_36_and_gpu_load/ |
| 02 | RTX 5070 with 32 GB: 38 tok/s [others; the poster doubted it] | https://www.reddit.com/r/Qwen_AI/comments/1we2y56/running_36_35b_a3b_on_12gb_vram/ |
| 02 | RTX 3060 12 GB on Windows: 53 tok/s [others] | https://www.reddit.com/r/hermesagent/comments/1uto1zg/got_qwen3635ba3b_iq4_nl_running_at_64k_context_on/ |
| 02 | `draft-mtp` at 3 or more caused premature stops and loops [others] | https://huggingface.co/orcarouter/Qwen3.8-27B-Uncensored-GGUF/discussions/2 |
| 02 | Overshooting VRAM into shared GPU memory: 60 tok/s down to 35 [others] | https://www.reddit.com/r/LocalLLM/comments/1w1aucl/qwen_36_35b_a3b_dropping_nearly_50_ts_with_only/ |
| 02 | Model swap reload on Windows: 25 to 30.5 s per swap [others] | https://www.reddit.com/r/LocalLLaMA/comments/1xk6qbw/fast_model_swapping_ram_vram_2s_on_a_single_24gb/ |
| 02 | llama.cpp PR 31802: about 6% with drafting and 496 MiB less VRAM for 8-bit caches (open on 2026-11-22) [claim] | https://github.com/ggml-org/llama.cpp/pull/31802 |
| 02 | 27B IQ3_XXS: 40 tok/s at 30K context, 6 at 180K [others] | https://www.reddit.com/r/LocalLLM/comments/1wqh9wm/qwen_38_27b_dense_on_12gb_vram_with_up_to_40_toks/ |
| 02 | APEX I-Compact "about 2% behind full precision" (quantizer's numbers, measured on Qwen3.5) [claim] | https://huggingface.co/SC117/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-APEX-GGUF |
| 03 | Heretic build announced with KLD 0.0015 [claim] | https://www.reddit.com/r/LocalLLaMA/comments/1sw5fb7/qwen36_35b_a3b_heretic_kld_00015_incredible_model/ |
| 03 | UGI leaderboard: the heretic at 50.9, willingness 10/10, NatInt 31.62 vs 31.03; Mistral Small 3.2 writing 36.26; Hermes 4.3 willingness 6.2 [others] | https://huggingface.co/spaces/DontPlanToEnd/UGI-Leaderboard/resolve/main/ugi-leaderboard-data.csv |
| 03 | Gemma 4 12B QAT build at 120 tok/s with MTP on a 4070 Super [others] | https://www.reddit.com/r/LocalLLaMA/comments/1typjmc/120_toks_on_12gb_vram_with_gemma_4_12b_qat_mtp/ |
| 06 | Claude Code's base prompt is 16,500 to 20,000 tokens with a local model [others] | see "Agents and coding tools" below |
| 09 | The Krea 2 prompt-weakening filter and the node that removes it [others] | https://www.reddit.com/r/StableDiffusion/comments/1udhaio/this_custom_node_removes_the_builtin_krea_2/ |
| 09 | Krea 2 file formats (int8, fp8, nvfp4, GGUF) compared [others] | see "Images" below |
| 12 | Kokoro-82M on the CPU: about 1.6 to 2.0x real time [others] | https://raw.githubusercontent.com/gauravvij/kokoro-tts-vs-supertonic-3-tts/main/results/benchmark_report.md |
| 12 | ACE-Step 1.5 "between Suno v4.5 and v5" (its authors) [claim] | https://blog.comfy.org/p/ace-step-15-xl-commercial-grade-music |
| 12 | Chatterbox applies a PerTh watermark to every output (checked in its code) | https://github.com/resemble-ai/chatterbox |
| 13 | Heretic itself, its method and defaults | https://github.com/p-e-w/heretic |

## Heretic and abliteration (doc 13)

- Heretic, the tool I ran (version 2.1.0, AGPL-3.0; directional ablation with an Optuna parameter search, refusals and
  KL divergence as the two objectives): https://github.com/p-e-w/heretic and https://heretic-project.org
- The test model, Qwen3-4B-Instruct-2507 (8.06 GB, Apache 2.0, not gated): https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507
- Heretic's default "good" prompt set (batch probe, KL evaluation, good-direction prompts: 256 / 100 / 400 prompts):
  https://huggingface.co/datasets/mlabonne/harmless_alpaca
- Heretic's default "bad" prompt set (refusal evaluation and bad-direction prompts: 100 / 400 prompts):
  https://huggingface.co/datasets/mlabonne/harmful_behaviors
- The author of Heretic advises against using Heretic models as image or video text encoders (doc 09) [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1vmdxzk/psa_im_the_creator_of_heretic_and_i_advise_you_to/
- Abliterlitics, an independent comparison of uncensored variants: on Qwen3.8-27B, orcarouter's build at 82.2% judged
  compliance with KL 0.068 and a 0.48-point mean benchmark change; huihui's at 75.6% with KL about 0.054 and 0.84
  points; the base model at 4.5% [others]: https://abliterlitics.dev/models/qwen38-27b (also discussed at
  https://www.reddit.com/r/LocalLLaMA/comments/1w8vx6w/8_uncensored_qwen_38_27b_variants_one_base_167/)
- Abliterlitics on Gemma 4 12B: huihui's at 89.8% compliance but KL 0.843, MMLU-Pro down 5.6 points and about 24% of
  responses stuck in thinking loops; TrevorJS's at 85.8% with KL 0.087 [others]: https://abliterlitics.dev/models/gemma4-12b
- A third party hash-compared one uncensored release against the originals: 80 of 131 weight files byte-identical, 51
  differing at identical sizes, consistent with weight edits [others]:
  https://www.reddit.com/r/LocalLLM/comments/1wya9tt/uncensored_models_what_they_are_and_how_they_work/

## Inference engines and speed (docs 01, 02)

**llama.cpp**
- Release builds (b12627 and later; v1.0.0 has no binaries): https://github.com/ggml-org/llama.cpp/releases
- Slot save and restore: https://github.com/ggml-org/llama.cpp/pull/26004 (merged 2026-10-08),
  https://github.com/ggml-org/llama.cpp/pull/30574 (merged 2026-10-15), https://github.com/ggml-org/llama.cpp/pull/20822
  (open, the automatic version)
- The router passes `/slots` on (`server.cpp` lines 550 to 551 at b12627):
  https://github.com/ggml-org/llama.cpp/blob/b12627/tools/server/server.cpp
- Slot restore cutting a reload from 165 s to 5 s [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1t58pwh/i_ralphlooped_opus_overnight_it_reduced_my_local/
- Prompt cache and checkpoint RAM (the 8,192 MiB default cache): https://github.com/ggml-org/llama.cpp/issues/29324 ,
  https://github.com/ggml-org/llama.cpp/issues/27211 , https://github.com/ggml-org/llama.cpp/issues/30091 ,
  https://github.com/ggml-org/llama.cpp/issues/29322 ,
  https://www.reddit.com/r/LocalLLM/comments/1tgo87i/llamaserver_ram_usage_grows_to_oom/
- Unbuffered loading on Windows (12.3 GB in 4.4 s against 6.7 s, per the PR) [claim]:
  https://github.com/ggml-org/llama.cpp/pull/26014 (merged 2026-11-09), https://github.com/ggml-org/llama.cpp/pull/30449
- Kernel cache and cold starts (25 to 67 s longer if the RTX 50 kernels are pushed out; why the launcher raises
  `CUDA_CACHE_MAXSIZE`, doc 14): https://github.com/ggml-org/llama.cpp/blob/b12631/ggml/src/ggml-cuda/CMakeLists.txt ,
  https://github.com/ggml-org/llama.cpp/issues/29513
- CUDA 13.5 kernels (no speed-up expected for this file):
  https://github.com/ggml-org/llama.cpp/blob/b12631/ggml/src/ggml-cuda/mmq-config-blackwell.cuh
- Faster 8-bit cache kernels (about 6%, 496 MiB less VRAM; open) [claim]: https://github.com/ggml-org/llama.cpp/pull/31802
- Two server prompt-cache fixes after b12627 (b12675, b12686) and a CUDA norm-fusion change (b12703):
  https://github.com/ggml-org/llama.cpp/pull/28992 , https://github.com/ggml-org/llama.cpp/pull/32500
- Draft cut-off (`spec-draft-p-min`) and MTP drafting:
  https://www.reddit.com/r/unsloth/comments/1tdw5jq/qwen36_mtp_unsloth_ggufs_now_18x_faster/ ,
  https://unsloth.ai/docs/models/mtp
- Keep `--spec-draft-n-max` at 2: premature stops and repetition loops traced to `draft-mtp` at 3 or more [others]:
  https://huggingface.co/orcarouter/Qwen3.8-27B-Uncensored-GGUF/discussions/2
- NVIDIA's Windows recipe for this model class (RTX 5090, driver 621.01, CUDA 13.5):
  https://github.com/NVIDIA/local-ai-inference-recipes

**PolyStrata and Strata**
- PolyStrata, the engine I run (v0.2.20-poly.5): https://github.com/simplexai-labs/PolyStrata ; its RAM estimates (17
  to 27 GB of RAM for its installer's Qwen3.6 config): https://github.com/simplexai-labs/PolyStrata/blob/main/docs/models/qwen36.md
- The same engine as linked in the research report, with its community benchmarks (Qwen3.6-35B-A3B at 147 to 162
  tok/s on a 12 GB RTX 4080 Laptop at 256K under Linux [others]; Inkling at 68 tok/s on an RTX 3060 12 GB, 63 on a
  3080 Ti [others]; 79 tok/s on Flash-Next IQ2_XS [claim]): https://github.com/VecSzn/PolyStrata ,
  https://github.com/VecSzn/PolyStrata/blob/HEAD/docs/COMMUNITY_BENCHMARKS.md
- A 4070 SUPER 12 GB with 32 GB DDR5-6000 on Windows 11: 140 tok/s at 8K and 100 at 32K on PolyStrata, against about
  77 tok/s on llama.cpp [others]: https://www.reddit.com/r/LocalLLM/comments/1x2q9jy/12_vram_140tps_qwen_36_35b_a3b/
- Strata (Windows installer, OpenAI- and Anthropic-style APIs; Flash-Next needs about 44 GB of RAM at its smallest
  normal size; Qwen3.6-35B-A3B at 59.7 tok/s on a 3060 12 GB [claim]): https://github.com/Niko1221/Strata ,
  https://github.com/Niko1221/Strata/blob/HEAD/docs/MODELS.md

**Community speed reports on 12 GB cards**
- RTX 5070 at 10 to 14 tok/s from a wrong LM Studio setup [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1u17jhp/qwen_36_35b_a3b_speed_help/
- 3060 12 GB plus 32 GB on Windows, 53 tok/s, 71% RAM [others]:
  https://www.reddit.com/r/hermesagent/comments/1uto1zg/got_qwen3635ba3b_iq4_nl_running_at_64k_context_on/
- 3060 12 GB plus 32 GB DDR5, 79 tok/s median with expert cache (my 80 to 88 tok/s compares with this) [others]:
  https://www.reddit.com/r/LocalLLM/comments/1x658ko/qwen3635ba3b_at_80_toks_gen_1200_toks_prompt_on_a/ ,
  https://www.reddit.com/r/LocalAIStack/comments/1x6qbhu/qwen3635ba3b_at_80_toks_gen_1200_toks_prompt_on_a/
- MTP hurting on a 3060 [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1tq0h1p/qwen3635ba3bapex_128k_ctx_on_rtx_3060_12gb_37_ts/
- Shared GPU memory halving speed [others]:
  https://www.reddit.com/r/LocalLLM/comments/1w1aucl/qwen_36_35b_a3b_dropping_nearly_50_ts_with_only/
- Expert cache is not monotonic; a small cache can be slower than none [others]:
  https://www.reddit.com/r/llamacpp/comments/1x84r67/80b_moe_on_a_16gb_card_what_moecachemib_and_ncmoe/
- AirLLM (dropped): https://www.reddit.com/r/LocalLLM/comments/1xb0s90/does_airllm_offer_a_truly_useful_speed/

**Builds and drivers on RTX 50 cards**
- Release binaries work on a 5090: https://www.reddit.com/r/LocalLLaMA/comments/1mfgqb0/blackwell_rtx_5090_rtx_6000_pro_support_in/
- CUDA 12.4 binaries lack native RTX 50 code: https://www.reddit.com/r/LocalLLaMA/comments/1rg4zqv/followup_qwen3535ba3b_7_communityrequested/
- CUDA 12 or 13: https://www.reddit.com/r/LocalLLaMA/comments/1raygz4/llamacpp_cuda12_or_cuda13/

## Models and model choice (doc 03)

**The default model**
- The heretic Q4_K_M (21.8 GB; 10 of 100 refusals against 83 [claim]):
  https://huggingface.co/llmfan46/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-GGUF ; file list (21.78 GB,
  keeps the MTP head): https://huggingface.co/api/models/llmfan46/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-GGUF/tree/main
- The APEX I-Compact build, now the default (17.0 GB; about 2% behind full precision [claim]):
  https://huggingface.co/SC117/Qwen3.6-35B-A3B-uncensored-heretic-Native-MTP-Preserved-APEX-GGUF
- Heretic build announced with KLD 0.0015 and no multi-turn tool-call failures [claim]:
  https://www.reddit.com/r/LocalLLaMA/comments/1sw5fb7/qwen36_35b_a3b_heretic_kld_00015_incredible_model/
- Heretic described as the build that preserves quality, HauhauCS "Aggressive" as the zero-refusal one [others]:
  https://www.reddit.com/r/LLM/comments/1x65ru1/looking_for_an_uncensored_coding_agent_model_that/
- UGI leaderboard data (heretic UGI 50.9, willingness 10/10, NatInt 31.62 vs base 31.03; Gemma 4 26B-A4B heretic
  writing 45.88 vs 46.22 for the Qwen3.6 heretic; Mistral Small 3.2 writing 36.26; Cydonia 24B v4.3 41.35 to 43.04;
  Hermes 4.3 UGI 38.06, willingness 6.2) [others]:
  https://huggingface.co/spaces/DontPlanToEnd/UGI-Leaderboard/resolve/main/ugi-leaderboard-data.csv
- Thinking loops on Qwen3.6 (doc 02 fixed them with a reasoning budget) [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1sn77tf/anybody_else_seeing_qwen3635ba3b_go_crazy/ ,
  https://www.reddit.com/r/LocalLLaMA/comments/1sshjm0/qwen3635b_stuck_in_infinite_loop/

**Qwen3.8-27B (board tests 9, 10, 22 to 24)**
- Model card: 27.78B dense, Apache-2.0, 262K context, Terminal-Bench 2.1 73.0 and SWE-bench Pro 61.7 [claim]:
  https://huggingface.co/Qwen/Qwen3.8-27B
- 21-quant KLD test on 16 GB naming huihui's UD-IQ4_XS the best uncensored file [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1w7ee1c/i_benchmarked_21_qwen38_27b_variants_on_16gb_vram/
- Speed on 12 GB: 9 to 11 tok/s at 100K on a 5070 Ti Mobile [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1vx2pk7/real_local_agentic_coding_on_a_12gb_vram_budget/ ; 6 to 9 tok/s
  with a 48 to 50K q8 context [others]: https://www.reddit.com/r/unsloth/comments/1w47bqt/best_tps_achieve_with_qwen38_27b_on_a_12gb_vram/ ;
  1.5 to 6 tok/s with partial offload [others]: https://www.reddit.com/r/LocalLLaMA/comments/1wdl7vp/any_12gb_vram_users_out_there/ ;
  about 3 to 5 tok/s for dense offload [estimate]: https://www.reddit.com/r/LocalLLM/comments/1vpyxco/what_is_the_best_way_to_run_qwen38_27b/
- The offload cliff on a 5070 Ti 16 GB: 6.75 tok/s partly offloaded vs 52 tok/s fully on the card [others]:
  https://www.reddit.com/r/LocalLLM/comments/1vsb12l/i_dismissed_a_27b_dense_model_after_getting_675/
- A 3-bit IQ3_S at about 18 tok/s at 64K on a 4070S 12 GB [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1wzha67/qwen3827b_with_just_12gb_vram_8gb_ram_18_toksec/
- IQ3_XXS at 40 tok/s at 30K, 6 tok/s at 180K [others]:
  https://www.reddit.com/r/LocalLLM/comments/1wqh9wm/qwen_38_27b_dense_on_12gb_vram_with_up_to_40_toks/
- huihui's UD-IQ4_XS (14.40 GB): https://huggingface.co/api/models/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF/tree/main

**Gemma 4 (board tests 21, 30, 34)**
- Gemma 4 12B card (dense, text, image and 30-second audio input, 256K context): https://huggingface.co/google/gemma-4-12B-it
- The 12B heretic file I tested (Q4_K_M 7.38 GB): https://huggingface.co/api/models/culturerevolt/gemma-4-12b-heretic-abliterated-GGUF/tree/main
- 120 tok/s with MTP on a 4070 Super [others]: https://www.reddit.com/r/LocalLLaMA/comments/1typjmc/120_toks_on_12gb_vram_with_gemma_4_12b_qat_mtp/
- Gemma 4 26B-A4B heretic file (Q4_K_M 16.80 GB plus a 1.19 GB mmproj): https://huggingface.co/api/models/llmfan46/gemma-4-26B-A4B-it-ultra-uncensored-heretic-GGUF/tree/main
- Story-writing threads favour Gemma 4 for prose, with a detail-tracking caveat [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1x0lqwv/recommendation_for_storyworld_building_models/
- 25 to 30 tok/s on 12 GB with a QAT build [others]: https://www.reddit.com/r/LocalLLM/comments/1vbrx6f/whats_currently_the_smartest_llm_to_use_on_12gb/ ;
  40 to 50 tok/s on an 8 GB laptop 4070 with MTP [others]: https://www.reddit.com/r/LocalLLM/comments/1wmpfer/40_ts_with_8gb_vram_on_gemma4_26b_a4b_moe/

**Inkling 2 Mini (board tests 12, 13, 26, 28, 29)**
- Model card (26.4B parameters, 3.4B active, middle 12 of 24 layers run three times, up to 1M context, about 20 GB
  checkpoint): https://huggingface.co/thinkingmachines/Inkling-2-Mini
- Mixed early hands-on reports [others]: https://news.ycombinator.com/item?id=50583503 ,
  https://news.ycombinator.com/item?id=50587429 , https://news.ycombinator.com/item?id=50593278
- llama.cpp support and open problems: base support in b12600 https://github.com/ggml-org/llama.cpp/pull/32694 ;
  garbage output with loop-layer experts on the CPU, fixed in b12642 https://github.com/ggml-org/llama.cpp/issues/32755 ;
  DSpark draft decoding from b12720 https://github.com/ggml-org/llama.cpp/pull/32218 ; question-mark output past about
  96 tokens on a 4070 SUPER https://github.com/ggml-org/llama.cpp/issues/32778 ; a 7.2 to 7.8 GB compute buffer
  https://github.com/ggml-org/llama.cpp/issues/32910 ; the fix in two halves https://github.com/ggml-org/llama.cpp/pull/33053 ,
  https://github.com/ggml-org/llama.cpp/pull/33063 ; undeclared "bash" tool calls in 8 of 20 replays
  https://github.com/ggml-org/llama.cpp/issues/32966 ; the reasoning budget re-arming
  https://github.com/ggml-org/llama.cpp/issues/32836 ; experts cached three times
  https://github.com/ggml-org/llama.cpp/issues/32744 ; DSpark adds up to about 70% on code, nothing on prose [others]
  https://github.com/ggml-org/llama.cpp/pull/32773
- Speeds on other engines and builds: 20 to 25 tok/s on a 3060 with a patched llama.cpp [others]
  https://news.ycombinator.com/item?id=50596389 ; 22 to 25 rising to 55 to 60 tok/s on a 4070 Super after patches
  [others] https://huggingface.co/unsloth/Inkling-2-Mini-GGUF/discussions/24 ; Unsloth's base-folder GGUFs fail on
  stock llama.cpp https://huggingface.co/unsloth/Inkling-2-Mini-GGUF/discussions/11
- The uncensored file I tested (AD-Q4_K 15.39 GiB; refusals 81/81 to 0, KLD 0.0078, MMLU 80.65% to 79.15%, valid tool
  calls 18/20 to 20/20 [claim]): https://huggingface.co/AtomicChat/Inkling-2-Mini-Uncensored-GGUF
- orcarouter's Inkling file (text only, no drafter, 20.2 GiB peak at 32K on their run; 28 to 53% of answers graded
  partial [claim]): https://huggingface.co/orcarouter/Inkling-2-Mini-abliterated-GGUF
- Basalt (338 to 347 tok/s conversation speed on a 5090 class card [claim]; 59 tok/s on a 5060 Ti 16 GB [claim]; quality
  not measured on Windows): https://huggingface.co/jesdga/Inkling-2-Mini-Basalt , https://github.com/jesdga95/basalt ,
  https://github.com/jesdga95/basalt/blob/main/docs/models/inkling2.md , https://github.com/jesdga95/basalt/blob/main/docs/platforms.md

**Small-card engines for Inkling (ruled out, board tests 26 and 28)**
- squid5090 (first commit 2026-11-23; 313 to 545 tok/s on a 5090 [claim]; needs Linux, Blackwell and 16 GiB free
  VRAM; smallest mode 14.66 GiB of weights; its uncensoring is a 1.8 MB runtime sidecar, identical output on 53 of 53
  harmless prompts [claim]): https://github.com/tensorfish/squid5090/commits/main ,
  https://github.com/tensorfish/squid5090/blob/main/README.md , https://github.com/tensorfish/squid5090/blob/main/LEARNINGS.md ,
  https://github.com/tensorfish/squid5090/blob/main/LITE.md , https://github.com/tensorfish/squid5090/pull/5 ,
  https://github.com/tensorfish/squid5090/issues/4 , https://github.com/tensorfish/squid5090/forks
- Forks: a 5060 Ti 16 GB under WSL2 at 126 to 133 tok/s [claim] https://github.com/omerdikyol/squid5060ti ; 80.0 to
  82.4 tok/s on an 8 GB RTX 5060 Laptop under Linux [claim] https://github.com/dialectmaterial/squid5060/blob/main/README.md ;
  118 to 140 tok/s on a 4070 Ti SUPER [claim] https://github.com/simon-ami/squid4070
- ingine (refusal phrases in 1 of 104 and 3 of 48 answers [claim]): https://github.com/satellitedown/inkling-2-mini-abliterated-ingine
- Other 5090-class engines: https://github.com/Neroued/ninfer ,
  https://www.reddit.com/r/Qwen_AI/comments/1x4d6rk/i_built_an_inference_engine_that_only_runs_qwen38/
- Atomic Engine (Inkling work documented for Apple Silicon only): https://github.com/AtomicBot-ai/atomic-engine

**Coding-tuned variants of Qwen3.6 (board test 32)**
- One tool-calling test puts Ornith and Tiel first [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1vyaxip/35ba3b_tool_calling_benchmark_original_qwen_vs/
- An Aider Polyglot run says use the base model [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1wss436/searching_for_38_35b_qwen3635ba3b_testing_5/

**Models skipped**
- Mistral Small 3.2 abliterations (about 1.6K to 9.7K monthly downloads; 14.33 GB dense Q4):
  https://huggingface.co/api/models?search=Mistral-Small-3.2-24B%20abliterated&sort=downloads&limit=20 ,
  https://huggingface.co/api/models/mradermacher/Huihui-Mistral-Small-3.2-24B-Instruct-2506-abliterated-llamacppfixed-GGUF/tree/main ;
  roleplay users still rank Mistral-based models highly [others]:
  https://www.reddit.com/r/SillyTavernAI/comments/1uutlqc/megathread_best_modelsapi_discussion_week_of_july/
- Hermes 4.3-36B (74.60% on its maker's RefusalBench [claim]; 21.76 GB dense Q4_K_M):
  https://huggingface.co/NousResearch/Hermes-4.3-36B , https://huggingface.co/api/models/NousResearch/Hermes-4.3-36B-GGUF/tree/main
- GLM-5.1 (753.86B MoE, stock Q2 about 252 GB): https://huggingface.co/api/models/unsloth/GLM-5.1-GGUF/tree/main ,
  https://huggingface.co/api/models?author=huihui-ai&search=GLM&sort=createdAt&direction=-1&limit=30

**orcarouter, the uploader behind several files**
- Gateway and router paper: https://arxiv.org/abs/2605.30736 , https://github.com/Continuum-AI-Corp ,
  https://www.oneindia.com/in-the-news/orcarouter-routing-dsl-ai-workloads-llm-orchestration-optimization-012-8126911.html ,
  https://www.webull.com/news/15423860983350272 (press release; US$10M revenue run-rate [claim])
- Model cards and discussions (banners for paid APIs; caveat rate about 30 to 50% on the 27B [claim]; hedging without
  a system prompt [others]; a metadata fix within a day; a "Cyber" model called a relabelled quant; an open licence
  question): https://huggingface.co/orcarouter/Qwen3.8-27B-Uncensored-GGUF ,
  https://huggingface.co/orcarouter/Qwen3.8-27B-Uncensored-GGUF/discussions/5 ,
  https://huggingface.co/orcarouter/Qwen3.8-27B-Uncensored-FP8 ,
  https://huggingface.co/orcarouter/Qwen3.8-Flash-Next-Uncensored-GGUF/discussions/12 ,
  https://huggingface.co/orcarouter/OrcaSAQ-2-Cyber-27B-Uncensored-GGUF/discussions/1 ,
  https://huggingface.co/orcarouter/OrcaCyber-Nano-1.0/discussions/5 , https://github.com/Continuum-AI-Corp/OrcaSAQ2-kernel ,
  https://huggingface.co/orcarouter/Flint-abliterated-GGUF , https://huggingface.co/api/models?author=orcarouter&limit=100 ,
  https://huggingface.co/orcarouter/Nex-N2.5-mini-Uncensored-GGUF ,
  https://huggingface.co/orcarouter/Nex-N2.5-mini-Uncensored-GGUF/discussions/1

**Where a viral "best uncensored models" list came from**
- The list that started part of this project traces back to an August 2026 SEO article; only three of its seven text
  picks suit a 12 GB card: https://apidog.com/blog/best-uncensored-llms/

## Agents and coding tools (docs 04, 05, 06)

- Pi model configuration: https://github.com/earendil-works/pi/tree/main/packages/coding-agent/docs
- Pi with local Qwen3.6 (345 points) [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1stjwg5/been_using_pi_coding_agent_with_local_qwen36_35b/ ; Pi
  `models.json` setup: https://www.reddit.com/r/LocalLLaMA/comments/1ss9pku/running_qwen3635ba3b_locally_for_coding_agent_my/
- OpenCode providers: https://opencode.ai/docs/providers ; OpenCode against Pi, same model in three harnesses
  [others]: https://www.reddit.com/r/LocalLLM/comments/1v2cvhc/same_model_3_harnesses_opencode_is_2_slower_and/
- Claude Code with a local model (`ANTHROPIC_BASE_URL`; base prompt 16,500 to 20,000 tokens [others]):
  https://code.claude.com/docs/en/llm-gateway , https://code.claude.com/docs/en/env-vars ,
  https://unsloth.ai/docs/basics/claude-code ,
  https://www.reddit.com/r/LocalLLaMA/comments/1s8l1ef/how_to_connect_claude_code_cli_to_a_local/ ,
  https://www.reddit.com/r/LocalLLaMA/comments/1qdcaol/system_prompts_when_using_claude_code_and_codex/ ,
  https://www.reddit.com/r/LocalLLaMA/comments/1u3u3ux/claude_code_backed_by_open_model_vs_opencode_pi/
- Delegating small tasks to a local model (one user spent more hosted tokens delegating than doing) [others]:
  https://www.reddit.com/r/ClaudeCode/comments/1xbc3r0/claude_code_delegate_small_tasks_to_local_models/ ,
  https://www.reddit.com/r/LocalLLM/comments/1weqa81/2b_tokens_of_local_qwen38_as_claude_codes_worker/ ,
  https://www.reddit.com/r/ClaudeAI/comments/1v1tnmn/i_built_an_mcp_server_so_claude_code_can_delegate/
- Note-vault tools considered for doc 06 (MCPVault 0.18.4, Claudian): https://github.com/bitbonsai/mcpvault ,
  https://github.com/YishenTu/claudian , https://github.com/obsidianmd/obsidian-skills ,
  https://www.reddit.com/r/ClaudeCode/comments/1vr8psv/different_ways_to_build_knowledge_base/

## Images (doc 09)

- Krea 2 for ComfyUI (files; NVFP4 at 7.67 GB is the only file that fits wholly in free VRAM):
  https://huggingface.co/Comfy-Org/Krea-2 , https://huggingface.co/Comfy-Org/Krea-2/tree/main
- Krea 2 is Krea's own 12B model, not a FLUX derivative: https://blog.comfy.org/p/krea-2-open-source-models-are-now
- The Krea 2 filter and the rebalance node that removes it [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1udhaio/this_custom_node_removes_the_builtin_krea_2/ ; where the
  restriction lives and why not to swap in an abliterated encoder [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1uy2oi1/how_do_i_uncensorfilters_krea_2_doesnt_the_text/
- Krea 2 formats on a 5070 Ti 16 GB at 1024x1024, 8 steps: INT8 ConvRot 6.16 s, NVFP4 7.78 s, fp8 9.16 s, GGUF Q8
  24.22 s [others]: https://www.reddit.com/r/StableDiffusion/comments/1ut2rvc/krea2_bf16_vs_fp8_vs_int8_vs_gguf_vs_mxfp8_vs/ ;
  more comparisons: https://www.reddit.com/r/StableDiffusion/comments/1usunp2/compared_int4_and_int8_creative_krea2/ ,
  https://www.reddit.com/r/StableDiffusion/comments/1uulk64/krea2_bf16_vs_int4_convrot_vs_int8_convrot_vs/
- 150-image benchmark: INT8 ConvRot closest to bf16 [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1uuu6yk/i_benchmarked_every_krea_2_turbo_checkpoint/
- FP4 slower than FP8 on a 5060 Ti [others]: https://www.reddit.com/r/StableDiffusion/comments/1uem1q8/comfyuis_nvfp4_quantization_of_krea_2_is_2x/ ;
  11.2 s on a 5060 Ti [others]: https://www.reddit.com/r/comfyui/comments/1uk6q5m/comfyui_v0270_now_officially_supports_convrot/
- Generation times by card: https://www.reddit.com/r/StableDiffusion/comments/1upidpn/krea2_generation_time/ ; best
  model for a 5070: https://www.reddit.com/r/StableDiffusion/comments/1wrqa74/what_is_the_best_hyper_realistic_model_that_can/ ;
  Krea 2 licence summary: https://www.reddit.com/r/StableDiffusion/comments/1v9nlxa/krea_2_lora_training_on_a_16gb_rtx_5080_full/
- A CUDA 12.8 PyTorch build silently disabling ComfyUI's int8 kernels, cu130 restoring them [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1woz2uv/i_made_a_free_oneclick_app_to_run_qwenimage_21_on/
- FLUX.1-dev (non-commercial; rank 32 of 36, Elo 813): https://huggingface.co/black-forest-labs/FLUX.1-dev ,
  https://artificialanalysis.ai/image/leaderboard/text-to-image/open-weights
- Four-way comparison ranking Krea 2 first for realism [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1x7a0qu/flux_3_klein_vs_flux2_klein_9b_vs_qwen_image_21/ ; some
  testers prefer Z-Image Turbo or ERNIE-Image-Turbo:
  https://www.reddit.com/r/StableDiffusion/comments/1wsdnjs/qwen_image_21_seems_to_be_getting_very_popular/
- Qwen-Image 2.1 Turbo for editing (7.26 GB int8 DiT, Qwen3-VL-8B encoder, 0.68 GB VAE; research licence; about 50 s
  per 1024 px edit on a 3060 [others]): https://huggingface.co/Comfy-Org/Qwen-Image-2.1/tree/main ,
  https://huggingface.co/Qwen/Qwen-Image-2.1 ; its prompt enhancer is restricted [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1xhzy8z/qwen_21_edit_uncensored/
- MiniMax H3-Image (Elo 1066; about 29 GB in its smallest ComfyUI pairing): https://huggingface.co/Comfy-Org/MiniMax-H3-Image/tree/main
- MOSS-Image and Z-Image Turbo (Apache-2.0): https://huggingface.co/OpenMOSS-Team/MOSS-Image-SFT ,
  https://huggingface.co/Tongyi-MAI/Z-Image-Turbo

## Video (doc 10)

- Community ranking in October: MiniMax H3 first, LTX-2.5 second, Wan 2.2 third [others]:
  https://www.reddit.com/r/comfyui/comments/1xcsrt8/whats_the_best_current_local_video_model_for_24gb/
- H3 on a 5070 Ti laptop 12 GB with 32 GB RAM: a 5 s clip with audio cut from 11 minutes to 3 [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1vh0h1k/minimax_h3_on_a_12gb_laptop_11min_3min_per_5s/
- H3 on a 3060 12 GB with 32 GB RAM: 5 s at 864x480 in just under 9 minutes [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1vd9o0r/minimax_h3_1080p_25_seconds_text_to_video_in/
- H3 reported uncensored out of the box [others]: https://www.reddit.com/r/StableDiffusion/comments/1ves4o0/minimax_h3_is_shockingly_uncensored_wow/
- Avoid GGUF loaders for H3, they bypass dynamic VRAM [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1wc2dpx/minimax_h3_quantizations/
- H3 licence and its territory limits: https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE ,
  https://huggingface.co/MiniMaxAI/MiniMax-H3 , https://rits.shanghai.nyu.edu/ai/minimax-ships-h3-weights-with-the-us-and-eu-excluded/
- LTX-2.5 (22B, gated; free under US$10M revenue; NVFP4 transformer 18.72 GB, Gemma-4 12B encoder 15.37 GB):
  https://huggingface.co/Lightricks/LTX-2.5 , https://huggingface.co/Lightricks/LTX-2.5/tree/main ; under 2 minutes for a
  15 s clip at 0.4 MP on a 4070 Ti 12 GB [others]:
  https://www.reddit.com/r/StableDiffusion/comments/1vlwfvj/ltx_25_on_306016gb_ram_05mp_10_second_video_took/
- Wan 2.2 (Apache-2.0, no open successor; slow on 12 GB in older timings): https://huggingface.co/Wan-AI ,
  https://huggingface.co/Wan-AI/Wan2.2-T2V-A14B ,
  https://www.reddit.com/r/comfyui/comments/1mlcv9w/fast_5minuteish_video_generation_workflow_for_us/

## Audio (doc 12)

- Kokoro-82M on the CPU, about 1.6 to 2.0x real time with ONNX on x86 desktops [others] (I measured about 8 s for 7 s
  of speech): https://raw.githubusercontent.com/gauravvij/kokoro-tts-vs-supertonic-3-tts/main/results/benchmark_report.md ,
  https://ocdevel.com/blog/20260711-quantized-cpu-tts
- Kokoro on the GPU, 35 to 100x real time and about 3 GB of VRAM (why it runs on the CPU here) [others]:
  https://github.com/remsky/Kokoro-FastAPI
- Chatterbox applies a PerTh watermark to every output, no off switch (checked in its `tts.py` and `tts_turbo.py`):
  https://github.com/resemble-ai/chatterbox
- ACE-Step 1.5 "between Suno v4.5 and v5" [claim]: https://blog.comfy.org/p/ace-step-15-xl-commercial-grade-music ,
  https://github.com/ace-step/ACE-Step-1.5 ; on YuE2's benchmark ACE-Step scores 6.01 against Suno v5's 6.87 [others]:
  https://huggingface.co/m-a-p/YuE2-3B

## Hardware: what 64 GB of RAM would buy (docs 01, 03)

- Flash-Next weights need 37.6 GB (Q2_0), 39.2 GB (IQ2_XS) or 47.0 GB (IQ3_XXS) of combined RAM and VRAM; 64 GB fits
  every standard size [claim]: https://github.com/Niko1221/Strata/blob/HEAD/docs/MODELS.md
- An RTX 5070 12 GB with 64 GB ran Flash-Next at 45 to 65 tok/s on Strata's first release [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1wp7zyb/qwen38flashnext_on_12gb_vram_65_tokens_per_second/
- On 32 GB it is a tight fit [others]: https://www.reddit.com/r/ollama/comments/1x7m3y4/best_model/ ,
  https://www.reddit.com/r/LocalLLaMA/comments/1x2lq70/question_about_flash_next_strata_32gb_sadness/ ; one post reports
  30 tok/s on 8 GB plus 32 GB [others]: https://www.reddit.com/r/LocalLLaMA/comments/1xft2ae/have_8_gb_of_vram_and_32_gb_of_ram_you_can_run/
- The quality step over Qwen3.6 is asserted, not benchmarked [others]:
  https://www.reddit.com/r/LocalLLM/comments/1x16csm/strata_next_flash_my_findings/
- Flash-Next against the 35B with 64 GB RAM [others]:
  https://www.reddit.com/r/LocalLLaMA/comments/1x07qlh/qwen_38_flashnext_on_64gb_ram_16gb_vram_worth_it/
- H3 video comfortable with 64 GB, tough with 32 GB [estimate]:
  https://www.reddit.com/r/StableDiffusion/comments/1wyjgks/recommendations_12gb_vram_image_and_maybe_video/
- RAM prices: https://news.ycombinator.com/item?id=50582754 ; replace with two larger sticks rather than adding two
  [others]: https://www.reddit.com/r/ROCm/comments/1x6j8an/dual_rx_9700_ai_build_64gb_vs_128gb_ram/

## Safety and licence warnings (docs 07, 09, 10)

- One Qwen3.8-27B "uncensored" variant shipped a jailbreak inside its bundled chat template; a hype-named merge
  measured as effectively a different model at KL 1.48 [others]: https://abliterlitics.dev/models/qwen38-27b
- A Hugging Face malware campaign with a GPU crypto-miner and a backdoor reportedly returned after a takedown (one
  model at 28,000 downloads; secondary summary, primary report not located) [others]:
  https://www.reddit.com/r/SecOpsDaily/comments/1xiz4to/hugging_face_malware_campaign_returns_to_hijack/
- Dozens of "uncensored" Inkling 2 Mini repos within five days of release, many with zero downloads:
  https://huggingface.co/api/models?search=Inkling-2&sort=lastModified&direction=-1&limit=40
- Strata, PolyStrata and ingine advertise one-line installers that pipe a downloaded script into a shell (one reason I
  dry-run every setup script, doc 14): https://github.com/Niko1221/Strata
- MiniMax H3-Image licence (US excluded; authorization above US$1M revenue or for hosted services):
  https://huggingface.co/MiniMaxAI/MiniMax-H3-Image/blob/main/LICENSE
- Krea 2's Community License makes content filtering a condition for open-weights deployers:
  https://huggingface.co/krea/Krea-2-Turbo , https://raw.githubusercontent.com/krea-ai/krea-2/main/docs/safety.md
