# MiniMax H3 Auto Context — long videos in ComfyUI

🇬🇧 English · 🇫🇷 [Français](README.md)

**In one sentence:** this pack adds ComfyUI nodes that make **MiniMax H3**
videos of 20, 30 or 60 seconds while asking you only two things:
**how many seconds** and **how many shots**.

There is no context-window maths to do: the node finds the right settings by
itself, splits the video, and puts the right prompt at the right moment.

---

## 1. The problem it solves

MiniMax H3 is a video + audio model that generates clips of **5 to 15 seconds**.
To go further, ComfyUI uses **context windows**: the video is split into several
clips that slightly overlap, and each clip picks up the end of the previous one
to keep the motion continuous.

In practice that split is controlled by two numbers (`context_length` and
`context_overlap`) that you have to work out by hand so that:

- you land on **exactly** the number of shots you want;
- each window stays small enough for your VRAM;
- you write **a different prompt for each window**.

It is tedious, and a single mistake gives you a broken video or a prompt applied
to the wrong moment.

**This pack does that maths for you.** You pick `20` seconds and `5` sequences;
the node works out that it needs a 5.88 s window with 1.63 s of overlap, applies
the context windows to the model, and maps your 5 prompt blocks onto the 5
windows in order.

---

## 2. What is in the pack

Three nodes, in the `model/patch/minimax` category:

| Node shown in ComfyUI | Purpose |
|---|---|
| **MiniMax H3 Auto Context (durée + séquences)** | The main node: duration + sequence count + prompts → patched model, conditioning, video/audio latent. |
| **MiniMax H3 Auto Context Ref (durée + séquences + références)** | The same, for **full-reference** mode: reference images, a reference video and reference audios on top. |
| **MiniMax H3 Window Prompts** | Manual version: you supply `context_length` / `context_overlap` yourself. Only useful for experimenting; the bundled workflows do not use it. |

The two node names keep the French suffixes `(durée + séquences)` and
`(durée + séquences + références)` — they mean *duration + sequences* and
*duration + sequences + references*.

The main node has four outputs:

| Output | Type | Content |
|---|---|---|
| `model` | MODEL | The model with the context windows already applied. |
| `positive` | CONDITIONING | One conditioning per sequence (the right prompt on the right window). |
| `latent` | LATENT | The empty video + audio latent, at the final duration. |
| `frames` | INT | The real frame count of the video (e.g. `481` for 20 s), to feed anything that needs a frame count. |

---

## 3. Requirements

### 3.1 ComfyUI

A **recent** ComfyUI, one that ships MiniMax H3 support and context windows. The
pack relies on core nodes available since late 2025:

- `MiniMax H3 Context Windows` (`comfy_extras/nodes_context_windows.py`);
- `Model Sparse Attention` (`comfy_extras/nodes_sparse_attention.py`);
- `Resolution Selector`, `Model Attention Backend`.

The pack does **not** bundle these nodes; it depends on them.

If they are missing from your node list, update ComfyUI: the pack will not work
on an older installation.

### 3.2 Companion nodes (KJNodes)

Four nodes come from
**[ComfyUI-KJNodes](https://github.com/kijai/ComfyUI-KJNodes)** and are used in
the bundled workflows:

- `MiniMax H3 Low VRAM Attention` — lowers peak VRAM;
- `MiniMax H3 Chunk FeedForward` — lowers peak VRAM;
- `Skip DiT Blocks KJ` — skips some model blocks (speed-up);
- `Model Preview Override` — larger, more readable live preview.

Install them with **ComfyUI Manager** ("ComfyUI-KJNodes") or:

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/kijai/ComfyUI-KJNodes.git
```

The "Low VRAM" and "Chunk FeedForward" nodes appear in all ten workflows to save
memory, but each one can be **bypassed**. `Skip DiT Blocks KJ` and
`Model Preview Override` are purely optional: delete or bypass them and the
generation still works (slower, and without a preview).

### 3.3 Models

Put the files in the following folders (keep the exact names — the workflows
reference them as-is):

| Kind | Folder | File | Used by |
|---|---|---|---|
| Main FL2VA/T2VA model | `models/diffusion_models/` | `minimax_h3_fl2va_pruned_int8_convrot.safetensors` | workflows without references |
| Main ref2va model | `models/diffusion_models/` | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | full-reference workflows |
| Text encoder | `models/text_encoders/` | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | all (type `minimax` in `CLIPLoader`) |
| Video VAE | `models/vae/` | `minimax_h3_video_vae_int8_convrot.safetensors` | all |
| Audio VAE | `models/vae/` | `minimax_h3_audio_vae_fp32.safetensors` | all |
| 8-step turbo LoRA | `models/loras/MINIMAX H3/` | `minimax_h3_fl2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors` | 8-step workflows |
| 8-step turbo LoRA (ref2va) | `models/loras/MINIMAX H3/` | `minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors` | 8-step reference workflows |
| 2-step LoRA | `models/loras/MINIMAX H3/` | `minimax_pi_h3_2step_fl2va_pruned_rank_64_fp16.safetensors` | 2-step workflows (reference ones too) |
| DMAD 4-step LoRA | `models/loras/MINIMAX H3/` | `minimax_h3_DMAD_4step_full_lora_avg_rank_39_bf16.safetensors` | DMAD workflows (reference ones too) |
| Preview VAE (optional) | `models/vae_approx/` | `taeh3.safetensors` | live preview |

The 20- and 25-step workflows use **no** LoRA at all (the `LoraLoaderModelOnly`
is bypassed): only the main model, the encoder and the VAEs are needed.

> Full-reference mode reuses the 2-step and DMAD LoRAs from FL2VA: there is no
> reference-specific version of those two accelerators.

---

## 4. Installation

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/Verolelb/ComfyUI-ContextWindowsEasy.git
```

Then **restart ComfyUI**. The nodes show up under `model/patch/minimax`
(right-click → Add Node, or double-click the canvas and search
"MiniMax H3 Auto").

No Python dependency to install: the pack only uses what ComfyUI and PyTorch
already provide.

---

## 5. First render, step by step

1. **Open a workflow**: drag
   `workflows/MiniMax_H3_Auto_Duree_Sequences_8steps.json` into ComfyUI (the
   quickest one to try: 8-step turbo LoRA).
2. **Pick a resolution**: in `Resolution Selector`, set the aspect ratio (16:9)
   and the size (0.40 MP ≈ **864 × 480**). The Auto node receives
   `width` / `height` automatically.
3. **Set the duration**: in `MiniMax H3 Auto Context`, `duration_seconds` = `20`.
4. **Set the sequence count**: `sequences` = `5`.
5. **Write the prompts**: in the `prompts` field, paste **5 complete blocks**
   separated by a line containing only `---` (a full example is already
   pre-filled — replace it).
6. **Check the preset**: `sequential_preset` must match the sampler's step count
   (`LoRA 8 steps → 6 séquentiels (équilibré)` for this workflow).
7. **Queue.** The video lands in `output/` through `Save Video`.

The same applies to the other 9 workflows: only the "accelerator" step changes
(see §9).

---

## 6. Words used in this README

- **Sequence**: one shot of the final video. One sequence = one prompt block =
  one context window.
- **Context window**: the clip the model can generate in one pass (a few
  seconds). Windows overlap so the next one continues the previous.
- **Overlap**: how many frames are carried from one window to the next.
- **Step**: one denoising step. More steps = cleaner and slower; the "turbo",
  "2-step" and "DMAD" LoRAs exist to use very few of them.
- **Prompt (block)**: the text describing one sequence. MiniMax H3 expects
  specific fields (`integrated_multimodal_description`, `overall_soundscape`,
  `non_diegetic_music`).
- **T2VA / FL2VA**: text (optionally plus a first/last frame) → video + audio.
- **ref2va / full-reference**: the same inputs, plus reference images, a video
  and audios to keep an identity or a set.

---

## 7. Prompts: one block per sequence

The `prompts` field holds **one complete block per sequence**, separated by a
line containing **only** `---`:

```text
integrated_multimodal_description: [Shot 1] ...
overall_soundscape: ...
non_diegetic_music: ...
---
integrated_multimodal_description: [Shot 1] ...
overall_soundscape: ...
non_diegetic_music: ...
```

Rules:

- the number of blocks must be **exactly** equal to `sequences` (otherwise the
  node stops with a clear message);
- prompts are written in **English** (that is what the model understands);
- no absolute timestamps (`At 10.00`): each block is a separate clip;
- if a cut happens inside one block: `[Shot 1]`, then
  `[Shot 2] At 00:02.000, ...` (time **local** to that block);
- repeat identity, clothing, location and lighting in every block: blocks are
  encoded separately;
- `overall_soundscape` and `non_diegetic_music` are repeated in every block;
- the end of one block carries into the next thanks to the overlap.

The node also tolerates optional headers (`### Window 1`, `Plan 1:`,
`[Fenêtre 2]`) and strips them. A `---` in the middle of a sentence does not
split anything.

### Generating prompts with an LLM

`prompts/SYSTEM_PROMPT_BONSAI_FR.md` is a ready-to-paste system prompt for any
assistant: you describe your idea shot by shot, it returns the blocks in the
right format. Example request (written in French, the prompt system answers in
English blocks):

```text
Je veux une vidéo de 20 secondes avec 5 séquences.
Séquence 1 : une femme en robe noire est allongée sur un canapé crème.
Séquence 2 : elle se lève et marche vers la télévision.
Séquence 3 : elle allume la télé, son visage est éclairé en bleu.
Séquence 4 : elle rit aux éclats.
Séquence 5 : son rire s'arrête, elle s'effondre au sol et reste immobile.
```

The detailed guide (writing, framing, common pitfalls) is in
`prompts/MODE_EMPLOI_FR.md` (French).

---

## 8. Bundled workflows

Ten ready-to-use workflows, all built on the same Auto node:

| File | Model / accelerator | Steps |
|---|---|---|
| `MiniMax_H3_Auto_Duree_Sequences_8steps.json` | 8-step turbo LoRA | 8 |
| `MiniMax_H3_Auto_Duree_Sequences_2steps.json` | 2-step LoRA (`lcm`) | 2 |
| `MiniMax_H3_Auto_Duree_Sequences_DMAD4.json` | DMAD 4-step LoRA (`lcm`) | 4 |
| `MiniMax_H3_Auto_Duree_Sequences_20steps.json` | no LoRA | 20 |
| `MiniMax_H3_Auto_Duree_Sequences_25steps.json` | no LoRA | 25 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_8steps.json` | ref2va 8-step turbo | 8 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_2steps.json` | ref2va 2-step LoRA | 2 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_DMAD4.json` | ref2va DMAD 4-step | 4 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_20steps.json` | ref2va, no LoRA | 20 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_25steps.json` | ref2va, no LoRA | 25 |

Each workflow carries a `Markdown` note (in French) on the canvas that
summarises the settings.

---

## 9. Accelerators: 2, 4, 8, 20 or 25 steps

| Workflow | Sampler | Steps | Shifts | Preset to choose |
|---|---|---:|---|---|
| 2 steps | `lcm` | 2 | 12 / 2 | `LoRA 2 steps → 2 séquentiels` |
| DMAD 4 steps | `lcm` | 4 | 12 / 2 | `LoRA 4 steps → 4 séquentiels` |
| Turbo 8 steps | `res_multistep` / `simple` | 8 | — | `LoRA 8 steps → 6 séquentiels (équilibré)` |
| No LoRA | `res_multistep` / `simple` | 20 | — | `Sans LoRA 20 steps → 10 séquentiels (équilibré)` |
| No LoRA | `res_multistep` / `simple` | 25 | — | `Sans LoRA 25 steps → 12 séquentiels (équilibré)` |

The preset names are the literal widget values, which are in French: *LoRA 2
steps → 2 sequential*, *LoRA 4 steps → 4 sequential*, *LoRA 8 steps → 6
sequential (balanced)*, and so on.

The 2-step and DMAD workflows also pass through the `ModelSamplingMiniMaxH3`
node (id `MiniMaxH3SigmaShift`) for the 12 / 2 shifts.

### The `sequential_steps` preset

`sequential_steps` is how many steps run **window by window**; the remaining
steps run across all windows at once. The higher it is, the more each shot is
consistent with its own prompt — and the slower it is.

| What you use | Preset | `sequential_steps` |
|---|---|---:|
| 2-step LoRA | `LoRA 2 steps → 2 séquentiels` | 2 |
| 4-step LoRA (DMAD) | `LoRA 4 steps → 4 séquentiels` | 4 |
| 8-step LoRA, balanced | `LoRA 8 steps → 6 séquentiels (équilibré)` | 6 |
| 8-step LoRA, max continuity | `LoRA 8 steps → 8 séquentiels (max)` | 8 |
| No LoRA, 20 steps, balanced | `Sans LoRA 20 steps → 10 séquentiels (équilibré)` | 10 |
| No LoRA, 20 steps, max | `Sans LoRA 20 steps → 20 séquentiels (max)` | 20 |
| No LoRA, 25 steps, balanced | `Sans LoRA 25 steps → 12 séquentiels (équilibré)` | 12 |
| No LoRA, 25 steps, max | `Sans LoRA 25 steps → 25 séquentiels (max)` | 25 |
| Free value | `Personnalisé` (*custom*) | the `sequential_steps` widget |

**The preset must match the sampler's total step count.** Going from 8 to 20
steps without changing the preset degrades the result. For fully sequential
sampling, take the `max` preset (or `Personnalisé` with the total step count).

`carry_frames` stays at `5` by default (frames carried from one window to the
next). Raise it to `22` if you see jumps between two shots.

### Skip DiT Blocks + sparse attention

The workflows wire two nodes between the LoRA and the rest of the chain:

- `Skip DiT Blocks KJ` — `double_blocks` = `6-11, 13, 15`, from 0 to 1;
- `Model Sparse Attention` — `sol-attn`, tau 1.3, from 0.2 to 1 (0.0 on 2
  steps), `extra_tokens` 256, `sink_conditioning` = `exact_kv_and_rows`.

These are experimental accelerators. To go back to the untouched model: bypass
both nodes, or clear `double_blocks` in `Skip DiT Blocks KJ`.

---

## 10. First / last frame

The node has two optional inputs:

- `first_frame` → attached to the **first** sequence, at frame 0;
- `last_frame` → attached to the **last** sequence, at the last frame.

For a long video, **do not use a global FL2VA header**: each block is a separate
clip. The first block can start with:

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.
```

The last block can start with:

```text
How the reference pictures align with the target video — <Picture 1> (from [Shot N]) aligns with the final frame of the target video.
```

The node's keyframes do the actual placement; the line guides the model.

For a **single clip** (one sequence) with two images, use the full official
FL2VA header:

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot N) aligns with the S.SS-second mark of the target video.
```

Images are resized with a centred cover-crop to `width × height`.

---

## 11. Supported durations and sequence counts

The node rejects unrealistic combinations (window too large for VRAM) and lists
the sequence counts that do work in the error message.

| Duration | Accepted sequence counts |
|---:|---|
| 5 s | 1 to 3 |
| 10 s | 1 to 7 |
| 15 s | 2 to 10 |
| 20 s | **3 to 14** |
| 30 s | 4 to 14, 16 to 20 |
| 45 s | 6 to 16, 18 to 20 |
| 60 s | 8 to 14, 16 to 17, 19 to 20 |
| 90 s | 12 to 14, 16, 18, 20 |

Examples:

- 20 s / 5 → OK;
- 20 s / 2 → rejected, the node offers 3 to 14;
- 60 s / 9 → OK;
- 60 s / 7 → rejected, the node offers 8 to 20.

---

## 12. Resolution, VRAM and preview

The workflows surround the Auto node with a few convenience nodes:

| Node | Setting | What it does |
|---|---|---|
| `Resolution Selector` | 16:9, 0.40 MP | feeds `width` / `height` (864 × 480) to the Auto node |
| `Model Attention Backend` | `comfy kitchen attention` | fast attention backend |
| `MiniMax H3 Low VRAM Attention` (KJNodes) | `head_chunks` 4 | lowers peak VRAM (identical result) |
| `MiniMax H3 Chunk FeedForward` (KJNodes) | `chunks` 2, `seq_threshold` 4096 | lowers peak VRAM (identical result) |
| `Model Preview Override` (KJNodes) | `preview_frames` 140, `preview_fps` 24, `tiny_vae` `taeh3.safetensors` | larger live preview |

The "Low VRAM" and "Chunk FeedForward" nodes do **not** change the result, only
the memory used. Short on VRAM? Raise `head_chunks` and `chunks`; plenty to
spare? Set them back to 1 to disable them.

For another size: change the ratio or the MP in `Resolution Selector` (e.g.
0.25 MP ≈ 688 × 384 for a quick test).

---

## 13. Full-reference mode (ref2va)

Same principle, with references. The **MiniMax H3 Auto Context Ref** node also
accepts:

- `ref_image_1` … `ref_image_4` → `<Picture 1>` … `<Picture 4>`;
- `ref_video` (+ `ref_video_audio`) → `<Video 1>`;
- `ref_audio_1`, `ref_audio_2` → `<Audio N>`.

It encodes the references once, then encodes each block with
`clip.tokenize(prompt, minimax_ref_items=...)` and attaches `minimax_refs` to
each window's conditioning.

The reference workflows load `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
(the ref2va checkpoint, **not** the FL2VA one). Three `LoadImage` nodes are wired
to `<Picture 1>` through `<Picture 3>` (`example.png`, `image (1).png`,
`image (2).png`): replace them with your own images.

### Full-reference prompts

Six sections per block, in this order: `subject_definitions`, `summary`,
`retention_analysis`, `detailed_description`, `overall_soundscape`,
`non_diegetic_music`. One block per sequence, separated by `---`, and **each
block stands alone**: it is encoded separately, so repeat the definitions in
every block.

- reference guide: `prompts/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md`;
- LLM system prompt: `prompts/SYSTEM_PROMPT_BONSAI_REF_FR.md` (French).

`ref_image_size`:

- `match` (default): each image is scaled down to the generation area — fast;
- `max`: 2048 px short side, better identity fidelity, **much slower**
  (reference tokens go through every step).

References are re-encoded for each sequence: 5 sequences = 5 vision passes.

---

## 14. How it works inside

When you hit Queue, the node:

1. snaps the duration to the H3 grid (`17k+5` frames at 24 fps);
2. searches for a `context_length` / `context_overlap` pair that produces
   **exactly** the requested number of windows;
3. prefers a reasonable window (max ~10 s) with at least 20 % overlap;
4. applies `comfy.context_windows.IndexListContextHandler` to the model, with
   `split_conds_to_windows = true` and sequential sampling;
5. encodes one prompt per sequence and places it on the right window;
6. builds the video + audio latent at the final duration;
7. returns the real frame count on the `frames` output.

Console message for 20 s / 5 sequences:

```text
[MiniMax H3 Auto Context] 20.04s, 5 sequence(s) -> 5 window(s);
context_length=42 latent (141 frames, 5.88s),
context_overlap=12 latent (39 frames, 1.63s),
cond regions K=5; sequential_steps=6 (LoRA 8 steps → 6 séquentiels (équilibré)), carry_frames=5
```

The window count is exact: the node walks the valid `context_length` and
`context_overlap` values and only keeps those that give the right number of
windows **and** a distinct prompt per window.

---

## 15. Realistic limits

- H3 is trained on ~5–15 s. Windows let you go further, but drift (faces,
  texture, audio) grows with duration.
- **20–30 s**: comfortable. **45–60 s**: possible, experimental. Beyond that,
  quality and render time blow up.
- A larger window costs more VRAM. For 60 s, prefer many sequences (8 to 20)
  over 5 big windows.
- Sequential sampling handles each window separately: 14 windows cost far more
  than one 5 s clip.

---

## 16. Troubleshooting

| Message / symptom | Cause | Fix |
|---|---|---|
| `3 prompt block(s) for 5 sequence(s)` | the number of `---` blocks does not match `sequences` | add or remove a block |
| `Cannot fit 2 sequence(s) into 20.04s…` | impossible combination with a safe window | pick a count from the range shown (§11) |
| The `MiniMax H3 Auto Context` node does not exist | pack not installed, or ComfyUI not restarted | check the `custom_nodes` folder, then restart |
| `MiniMax H3 Context Windows` / `Model Sparse Attention` missing (red) | ComfyUI too old | update ComfyUI |
| `Skip DiT Blocks KJ` / `Model Preview Override` red | KJNodes missing | install `ComfyUI-KJNodes`, or delete/bypass those nodes |
| Model not found on load | file in the wrong place or renamed | follow the folders and names in §3.3 |
| Out of VRAM (`out of memory`) | window too large or resolution too high | lower the MP, raise `sequences`, raise `head_chunks` / `chunks` |
| Visible jumps between two shots | not enough overlap | set `carry_frames` to `22` |
| Video does not match the prompts | `sequential_steps` preset unsuited to the step count | see §9 |

---

## 17. Repository contents

```text
__init__.py            node registration
nodes.py               the three nodes and the window maths
README.md              French README
README.en.md           this file
prompts/
  MODE_EMPLOI_FR.md                    detailed how-to (French)
  SYSTEM_PROMPT_BONSAI_FR.md           LLM system prompt (T2VA / FL2VA)
  SYSTEM_PROMPT_BONSAI_REF_FR.md       LLM system prompt (full-reference)
  SYSTEM_PROMPT_FL2VA_WINDOWS.md       system prompt (manual per-window setup)
  VIDEO_PROMPT_WRITING_GUIDE_ref_en.md official full-reference prompt guide
workflows/             the 10 workflows described in §8
```

## 18. Manual setup (optional)

`MiniMax H3 Window Prompts` plus the core `MiniMax H3 Context Windows` node let
you build the same thing by hand, choosing `context_length` /
`context_overlap` yourself. In that case:

- both nodes must use **the same** context values;
- `split_conds_to_windows = true`;
- with `124` / `39`, 20 s gives 6 windows, so you need 6 blocks;
- the full system prompt is `prompts/SYSTEM_PROMPT_FL2VA_WINDOWS.md`.

Handy for experimenting, but no longer needed for normal use.
