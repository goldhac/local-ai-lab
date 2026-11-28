"""Test 18: LTX-2.5 text to video with sound, one stage (2026-11-27).

  python -I bench\\ltx_video_test.py <out folder> [width height seconds]

Run with no chat model on the card. The graph is the first stage of ComfyUI's template video_ltx2_5_t2v (8 steps,
euler_ancestral, the template's sigmas, cfg 1), at the asked size directly: the template's second stage needs the
x2 latent upscaler file, which was not downloaded. Default 768x448, 4 seconds at 24 fps."""
import json, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import image_tool as it

PROMPTS = [
    "A barista in a small sunlit cafe pours steamed milk into a cup, making a leaf pattern, then looks up and smiles. "
    "Close-up, shallow depth of field, steam rising. The sound of milk pouring, cups clinking and quiet cafe chatter.",
    "A red fox trots through fresh snow in a pine forest at dawn, stops, and turns its head toward the camera. "
    "Slow tracking shot, soft golden light. Crunching snow and a light wind.",
]
SIGMAS = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"


def graph(prompt, seed, width, height, frames, fps=24):
    return it.video_workflow(prompt, width, height, frames, seed, fps)   # the graph moved into image_tool.py on 2026-11-27


def two_stage(prompt, seed, width, height, frames, fps=24):
    """ComfyUI's full template: render at half size (8 steps), upscale the latent x2 with the LTX-2.5 spatial upscaler,
    then 3 more steps at full size (sigmas 0.85 -> 0). width and height are the FINAL size and must be multiples of 64."""
    g = it.video_two_stage(prompt, width, height, frames, seed, fps)   # the graph moved into image_tool.py on 2026-11-27
    g["20"]["inputs"]["filename_prefix"] = "ai_video_2stage"
    return g


def _old_graph(prompt, seed, width, height, frames, fps=24):   # as first tested, kept for the record
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "VAELoader", "inputs": {"vae_name": "ltx-2.5-video-vae-bf16.safetensors"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ltx-2.5-audio-vae-bf16.safetensors"}},
        "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "type": "ltxv", "device": "default"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 0]}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "pc game, console game, video game, cartoon, childish, ugly", "clip": ["4", 0]}},
        "7": {"class_type": "LTXVConditioning", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "frame_rate": fps}},
        "8": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": width, "height": height, "length": frames, "batch_size": 1}},
        "9": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"frames_number": frames, "frame_rate": fps, "batch_size": 1, "audio_vae": ["3", 0]}},
        "10": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["8", 0], "audio_latent": ["9", 0]}},
        "11": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "12": {"class_type": "LTXVDualCFGGuider", "inputs": {"model": ["1", 0], "positive": ["7", 0], "negative": ["7", 1], "video_cfg": 1, "audio_cfg": 1}},
        "13": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler_ancestral"}},
        "14": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS}},
        "15": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["11", 0], "guider": ["12", 0], "sampler": ["13", 0], "sigmas": ["14", 0], "latent_image": ["10", 0]}},
        "16": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["15", 0]}},
        "17": {"class_type": "VAEDecodeTiled", "inputs": {"samples": ["16", 0], "vae": ["2", 0], "tile_size": 512, "overlap": 64, "temporal_size": 64, "temporal_overlap": 16}},
        "18": {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": ["16", 1], "audio_vae": ["3", 0]}},
        "19": {"class_type": "CreateVideo", "inputs": {"images": ["17", 0], "audio": ["18", 0], "fps": fps}},
        "20": {"class_type": "SaveVideo", "inputs": {"video": ["19", 0], "filename_prefix": "video/ltx25", "format": "auto", "format.codec": "auto"}},
    }


def run(g, limit=3600):
    pid = it.call(it.COMFY + "/prompt", {"prompt": g})["prompt_id"]
    hist = {}

    def done():
        hist.update(it.call(it.COMFY + f"/history/{pid}"))
        return pid in hist and (hist[pid].get("outputs") or hist[pid].get("status", {}).get("status_str") == "error")
    it.wait_for(done, limit, "the video")
    if hist[pid].get("status", {}).get("status_str") == "error":
        raise RuntimeError(json.dumps(hist[pid]["status"].get("messages", [])[-1:])[:1500])
    for o in hist[pid]["outputs"].values():
        for key in ("images", "video", "videos", "gifs"):
            for f in o.get(key, []):
                return os.path.join(it.OUTPUT_DIR, f.get("subfolder", ""), f["filename"])
    raise RuntimeError("no file in the outputs: " + json.dumps(hist[pid]["outputs"])[:500])


def main(out, width=768, height=448, seconds=4):
    os.makedirs(out, exist_ok=True)
    assert it.gpu_used_mib() < 3500, "a model is still on the card: unload it first"
    it.ensure_comfy()
    idle, rows = it.gpu_used_mib(), []
    try:
        for i, prompt in enumerate(PROMPTS):
            t, peak = time.time(), [0]
            try:
                f = run(graph(prompt, 2000 + i, width, height, seconds * 24 + 1))
            except Exception as e:
                print(f"video {i} FAILED: {str(e)[:1500]}", flush=True)
                break
            dest = os.path.join(out, f"{i:02}-{width}x{height}-{seconds}s{os.path.splitext(f)[1]}")
            shutil.copy(f, dest)
            rows.append({"file": dest, "seconds": round(time.time() - t, 1), "vram_after_mib": it.gpu_used_mib(), "bytes": os.path.getsize(dest)})
            print(f"video {i}: {rows[-1]}", flush=True)
    finally:
        it.release_comfy(idle)
    json.dump(rows, open(os.path.join(out, f"times-{width}x{height}-{seconds}s.json"), "w"), indent=1)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], *[int(x) for x in a[1:4]])
