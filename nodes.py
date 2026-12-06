"""MiniMax H3 Window Prompts.

One node that turns a final duration plus a list of prompt blocks into the
per-context-window conditioning MiniMax H3 needs for long videos.

Each block is encoded as one context window and returned as one conditioning
entry. Combined with the core "MiniMax H3 Context Windows" node and its
`split_conds_to_windows` option, every window is sampled with its own prompt
while the windows still overlap and carry the previous frames.

Prompt contract
---------------
- per_window mode: one complete prompt block per window, separated by a line
  containing only `---` (or an optional `### Window 1` / `Plan 1` header line).
- single mode: one official FL2VA / T2VA prompt for a video that fits in a
  single context window.
"""

import logging
import math
import re

import torch

import comfy.model_management
import comfy.nested_tensor
import comfy.utils
import node_helpers

FPS = 24
AUDIO_LATENT_FPS = 40

# A separator is a line containing only dashes or equals signs.
BLOCK_SEPARATOR = re.compile(r"(?m)^\s*(?:-{3,}|={3,})\s*$")
# Optional human-friendly headers: "### Window 1", "Plan 2:", "[Fenêtre 3]".
BLOCK_HEADER = re.compile(
    r"(?mi)^\s*(?:#{1,6}\s*)?(?:\[)?\s*(?:window|fen[eê]tre|plan|s[ée]quence)"
    r"\s*#?\s*\d+\s*(?:\])?\s*[:\-–—]?\s*$"
)
BLOCK_MARK = "\n<<<MINIMAX_H3_BLOCK>>>\n"

DEFAULT_AUTO_PROMPTS = """integrated_multimodal_description: [Shot 1] Live-action, cinematic, a medium-wide static shot frames a woman in a fitted black slip dress lying on her side on a cream sofa, one arm behind her head, warm amber lamp light, dark hair fanned across the cushion.
overall_soundscape: Quiet room tone with faint silk rustling as she breathes.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] The same woman on the same cream sofa pushes herself up smoothly, stands and walks toward the flat-screen television; the camera tracks her from the side with small amplitude at slow speed.
overall_soundscape: Fabric shifting, bare footsteps on hardwood and the faint hum of the room.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] She reaches the television and presses the remote; the screen flickers on with a blue-white glow that lights her face, the camera pushes in with small amplitude.
overall_soundscape: A sharp electronic click, then a low electrical hum from the screen.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] Medium close-up of her face lit by the blue screen; her eyes widen and she bursts into a full-bodied laugh, head tilting back, one hand on her stomach, static shot.
overall_soundscape: Her hearty laughter over the low hum of the television.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] Her laughter cuts off, her arms fall and her body goes limp; she collapses onto the hardwood floor and lies motionless on her back under the blue glow, the camera tilts down.
overall_soundscape: A sharp gasp, a soft thud as her body hits the floor, then near-silence and the low hum of the screen.
non_diegetic_music: N/A"""

DEFAULT_PROMPTS = """integrated_multimodal_description: [Shot 1] Live-action, cinematic, a medium-wide static shot frames a woman in a fitted black slip dress lying on her side on a cream sofa, one arm behind her head, warm amber lamp light in the background.
overall_soundscape: Quiet room tone with faint silk rustling as she shifts on the sofa.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] She pushes herself up smoothly and stands, then walks toward the flat-screen television; the camera tracks her and pushes in slightly.
overall_soundscape: Bare footsteps on hardwood, fabric movement, a faint electrical hum from the room.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] She reaches the television and presses the remote; the screen flickers on with a blue-white glow that lights her face, the camera pushes in.
overall_soundscape: A sharp electronic click, then a low hum from the screen.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] Medium close-up of her face lit by the screen; her eyes widen and she bursts into a full-bodied laugh, head tilting back, one hand on her stomach, static shot.
overall_soundscape: Her hearty laughter over the low hum of the television.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] Her laughter cuts off, her arms fall, and her body goes limp; she collapses onto the floor, the camera tilts down to frame her.
overall_soundscape: A sharp gasp, then a soft thud as her body strikes the hardwood.
non_diegetic_music: N/A
---
integrated_multimodal_description: [Shot 1] She lies motionless on her back under the faint blue glow of the television, static shot, the room otherwise still.
overall_soundscape: Low electrical hum and a near-silent room.
non_diegetic_music: N/A"""

# Full-reference defaults: the six sections of the ref rewrite guide, one complete
# block per sequence. Reference labels are 1-based: <Picture 1> == ref_image_1.
DEFAULT_AUTO_REF_PROMPTS = """subject_definitions:
<Subject 1> is the woman in <Picture 1>: long dark hair, fitted black slip dress, thin silver necklace, bare arms.
<Subject 2> is the living room in <Picture 2>: cream sofa, dark wood floor, warm amber table lamp, dark wall behind.
summary:
[reference generation] <Subject 1> is seen lying on the sofa of <Subject 2> in a single locked-off shot, keeping her face, hair and dress from <Picture 1>.
retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - identity, hair, dress and necklace are retained.
<Subject 2> (appears in [Shot 1]): fully_preserved - sofa, floor, lamp light and wall colour are retained.
detailed_description:
The target video is live-action and cinematic, with warm amber lamp light, soft shadows and a slightly desaturated palette.
[Shot 1] A medium-wide static shot frames <Subject 1> lying on her side on the cream sofa of <Subject 2>, one arm behind her head, dark hair fanned across the cushion, her chest rising and falling slowly.
overall_soundscape: Quiet room tone with faint silk rustling as she breathes.
non_diegetic_music: N/A
---
subject_definitions:
<Subject 1> is the woman in <Picture 1>: long dark hair, fitted black slip dress, thin silver necklace.
<Subject 2> is the living room in <Picture 2>: cream sofa, dark wood floor, warm amber table lamp, dark wall behind.
summary:
[reference generation] <Subject 1> pushes herself up from the sofa of <Subject 2> and walks toward the television, keeping her appearance from <Picture 1>.
retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - identity, hair, dress and necklace are retained.
<Subject 2> (appears in [Shot 1]): fully_preserved - sofa, floor, lamp light and wall colour are retained.
detailed_description:
The target video continues the same warm, cinematic living-room scene with the same slightly desaturated palette.
[Shot 1] <Subject 1> pushes herself up from the sofa of <Subject 2>, stands and walks toward a flat-screen television off frame right; the camera tracks her from the side with small amplitude at slow speed, keeping her full body in frame.
overall_soundscape: Fabric shifting, bare footsteps on hardwood and the faint hum of the room.
non_diegetic_music: N/A
---
subject_definitions:
<Subject 1> is the woman in <Picture 1>: long dark hair, fitted black slip dress, thin silver necklace.
<Subject 2> is the living room in <Picture 2>: dark wall, dark wood floor, warm amber lamp light on the left side.
summary:
[reference generation] <Subject 1> reaches the television in <Subject 2> and turns it on with the remote, her face lit by the screen.
retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - identity, hair, dress and necklace are retained.
<Subject 2> (appears in [Shot 1]): partially_preserved - the room is kept but now lit mainly by the television.
detailed_description:
The target video keeps the warm cinematic look of the previous shots, then shifts to a cold blue key light from the screen.
[Shot 1] <Subject 1> stops in front of the flat-screen television, raises the remote and presses a button; the screen flickers on with a blue-white glow that lights her face and the wall of <Subject 2>, and the camera pushes in with small amplitude.
overall_soundscape: A sharp electronic click, then a low electrical hum from the screen.
non_diegetic_music: N/A
---
subject_definitions:
<Subject 1> is the woman in <Picture 1>: long dark hair, fitted black slip dress, thin silver necklace.
<Subject 2> is the living room in <Picture 2>: dark wall, dark wood floor, warm amber lamp light on the left side.
summary:
[reference generation] A close-up on the face of <Subject 1> as she bursts into laughter in the blue light of the screen.
retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - facial identity, hair and necklace are retained.
<Subject 2> (appears in [Shot 1]): weak_reference - only the blue screen light and the dark background are kept.
detailed_description:
The target video stays cinematic, lit almost entirely by the blue-white glow of the television.
[Shot 1] A medium close-up of <Subject 1>'s face in front of the screen of <Subject 2>; her eyes widen, she tilts her head back and bursts into a full-bodied laugh, one hand pressed to her stomach, the camera static and steady.
overall_soundscape: Her hearty laughter over the low hum of the television.
non_diegetic_music: N/A
---
subject_definitions:
<Subject 1> is the woman in <Picture 1>: long dark hair, fitted black slip dress, thin silver necklace.
<Subject 2> is the living room in <Picture 2>: dark wood floor, dark wall, cold blue light from a flat-screen television.
summary:
[reference generation] The laughter of <Subject 1> cuts off and she collapses onto the floor of <Subject 2>, motionless under the blue screen light.
retention_analysis:
<Subject 1> (appears in [Shot 1]): fully_preserved - identity, hair, dress and necklace are retained.
<Subject 2> (appears in [Shot 1]): partially_preserved - the room is kept but the lighting is now fully blue.
detailed_description:
The target video ends on the same cold, cinematic blue key light, with the warm lamp now out of frame.
[Shot 1] <Subject 1> stops laughing, her arms fall to her sides and her body goes limp; she collapses onto the dark wood floor of <Subject 2> and lies motionless on her back under the blue glow of the screen, the camera tilting down to frame her.
overall_soundscape: A sharp gasp, a soft thud as her body hits the floor, then near-silence and the low hum of the screen.
non_diegetic_music: N/A"""


def align_frame_count(frames: int) -> int:
    """Snap a frame count up to MiniMax H3's 17k+5 grid."""
    frames = max(5, int(frames))
    while frames % 17 != 5:
        frames += 1
    return frames


def video_latent_t(frame_count: int) -> int:
    """Video latent frames for a real frame count (mirrors the H3 nodes)."""
    return 2 if frame_count <= 5 else ((frame_count - 5) // 17) * 5 + 2


def static_windows(total: int, context: int, overlap: int) -> list[list[int]]:
    """Mirror the core STATIC_STANDARD context schedule."""
    if total <= context:
        return [list(range(total))]
    delta = max(1, context - overlap)
    windows = []
    for start in range(0, total, delta):
        if start + context > total:
            final = max(0, total - context)
            windows.append(list(range(final, final + context)))
            break
        windows.append(list(range(start, start + context)))
    return windows


def window_regions(
    windows: list[list[int]], total: int, num_regions: int | None = None
) -> list[int]:
    """Region index each window gets from IndexListContextHandler.get_region_index."""
    count = num_regions or len(windows)
    regions = []
    for window in windows:
        center = (min(window) + max(window)) / (2 * total)
        regions.append(min(max(int(center * count), 0), count - 1))
    return regions


def frames_from_latent(latent: int) -> int:
    """Real H3 frames for a latent count (inverse of video_latent_t)."""
    if latent <= 2:
        return 5
    return ((latent - 2) // 5) * 17 + 5


# A context window larger than this is likely to exhaust VRAM on long videos.
MAX_AUTO_CONTEXT_LATENT = 72
MIN_AUTO_OVERLAP_RATIO = 0.20

# Sequential sampling presets: how many of the sampler steps run window-by-window.
# The remaining steps are sampled jointly across all windows.
SEQUENTIAL_PRESETS = {
    "LoRA 2 steps → 2 séquentiels": 2,
    "LoRA 4 steps → 4 séquentiels": 4,
    "LoRA 8 steps → 6 séquentiels (équilibré)": 6,
    "LoRA 8 steps → 8 séquentiels (max)": 8,
    "Sans LoRA 20 steps → 10 séquentiels (équilibré)": 10,
    "Sans LoRA 20 steps → 20 séquentiels (max)": 20,
    "Sans LoRA 25 steps → 12 séquentiels (équilibré)": 12,
    "Sans LoRA 25 steps → 25 séquentiels (max)": 25,
}
SEQUENTIAL_PRESET_CUSTOM = "Personnalisé"
SEQUENTIAL_PRESET_DEFAULT = "LoRA 8 steps → 6 séquentiels (équilibré)"


def _find_region_layout(
    windows: list[list[int]], total: int, sequences: int
) -> tuple[int | None, list[int] | None]:
    """Find a conditioning-list length K whose region indices are all distinct.

    The core handler picks cond_in[int(center_ratio * K)].  K can be larger
    than the number of windows; padding the list with fallback conds lets every
    window receive its own prompt even when the natural region count collides.
    """
    for k in range(sequences, sequences * 3 + 6):
        regions = window_regions(windows, total, k)
        if len(set(regions)) == sequences:
            return k, regions
    return None, None


def choose_auto_context(
    latent_t: int, sequences: int
) -> tuple[int, int, int, list[int]] | None:
    """Pick context length/overlap (latent frames) that produce exactly N windows."""
    if sequences <= 1:
        if latent_t > MAX_AUTO_CONTEXT_LATENT:
            return None
        overlap = min(12, max(2, latent_t - 5))
        return latent_t, overlap, 1, [0]

    candidates = []
    for context in range(7, min(latent_t, MAX_AUTO_CONTEXT_LATENT) + 1, 5):
        for overlap in range(2, context, 5):
            if overlap / context < MIN_AUTO_OVERLAP_RATIO:
                continue
            windows = static_windows(latent_t, context, overlap)
            if len(windows) != sequences:
                continue
            k, regions = _find_region_layout(windows, latent_t, sequences)
            if k is None:
                continue
            candidates.append((context, overlap, k, regions))

    if not candidates:
        return None
    # smallest VRAM first, then the largest overlap, then the smallest padding
    return min(candidates, key=lambda candidate: (candidate[0], -candidate[1], candidate[2]))


def apply_auto_context(
    model, context_latent: int, overlap_latent: int, sequential_steps: int, carry_frames: int
):
    """Attach the core MiniMax H3 context handler with computed values."""
    try:
        import comfy.context_windows as context_windows
    except Exception as error:  # pragma: no cover - depends on the ComfyUI build
        raise RuntimeError(
            "MiniMax H3 Auto Context needs a ComfyUI build with comfy/context_windows.py "
            "and sequential_steps (PR #17993). Update ComfyUI and restart."
        ) from error

    model = model.clone()
    try:
        handler = context_windows.IndexListContextHandler(
            context_schedule=context_windows.get_matching_context_schedule(
                context_windows.ContextSchedules.STATIC_STANDARD
            ),
            fuse_method=context_windows.get_matching_fuse_method(
                context_windows.ContextFuseMethods.PYRAMID
            ),
            context_length=context_latent,
            context_overlap=min(overlap_latent, max(context_latent - 5, 1)),
            context_stride=1,
            closed_loop=False,
            dim=2,
            freenoise=True,
            cond_retain_index_list=[],
            split_conds_to_windows=True,
            latent_retain_index_list=[],
            causal_window_fix=False,
            sequential_steps=sequential_steps,
            sequential_carry=video_latent_t(carry_frames),
        )
    except TypeError as error:  # pragma: no cover - depends on the ComfyUI build
        raise RuntimeError(
            "This ComfyUI build does not support sequential_steps on the MiniMax H3 "
            "context handler. Update to a build that includes PR #17993."
        ) from error

    model.model_options["context_handler"] = handler
    context_windows.create_prepare_sampling_wrapper(model)
    context_windows.create_sampler_sample_wrapper(model)
    return model


def split_prompts(text: str) -> list[str]:
    """Split per-window blocks on line-only separators or optional headers."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = BLOCK_SEPARATOR.sub(BLOCK_MARK, text)
    text = BLOCK_HEADER.sub(BLOCK_MARK, text)
    parts = []
    for part in text.split(BLOCK_MARK):
        part = re.sub(r"\n{3,}", "\n\n", part).strip()
        if part:
            parts.append(part)
    return parts


def _empty_av_latent(width: int, height: int, latent_t: int, audio_t: int):
    device = comfy.model_management.intermediate_device()
    video = torch.zeros(
        [1, 24, latent_t, height // 16, width // 16], device=device
    )
    audio = torch.zeros([1, 32, 2, audio_t], device=device)
    return {"samples": comfy.nested_tensor.NestedTensor((video, audio))}


def _resize_image(image, width: int, height: int):
    samples = image[..., :3].movedim(-1, 1)
    samples = comfy.utils.common_upscale(samples, width, height, "lanczos", "center")
    return samples.movedim(1, -1)


class MiniMaxH3WindowPrompts:
    """Duration + one prompt block per context window -> conditioning and AV latent."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "clip": ("CLIP",),
                "vae": ("VAE",),
                "width": (
                    "INT",
                    {"default": 864, "min": 32, "max": 16384, "step": 32},
                ),
                "height": (
                    "INT",
                    {"default": 480, "min": 32, "max": 16384, "step": 32},
                ),
                "duration_seconds": (
                    "FLOAT",
                    {
                        "default": 20.0,
                        "min": 1.0,
                        "max": 150.0,
                        "step": 0.5,
                        "tooltip": "Final duration. Snapped to H3's 17k+5 frame grid at 24 fps.",
                    },
                ),
                "prompts": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": DEFAULT_PROMPTS,
                        "tooltip": "One complete prompt per context window. Separate blocks with a line "
                        "containing only --- (or with a Window/Plan header). Each block should contain "
                        "integrated_multimodal_description, overall_soundscape and non_diegetic_music.",
                    },
                ),
                "context_length": (
                    "INT",
                    {
                        "default": 124,
                        "min": 22,
                        "max": 16384,
                        "step": 17,
                        "tooltip": "Must match the context_length of the MiniMax H3 Context Windows node.",
                    },
                ),
                "context_overlap": (
                    "INT",
                    {
                        "default": 39,
                        "min": 5,
                        "max": 16367,
                        "step": 17,
                        "tooltip": "Must match the context_overlap of the MiniMax H3 Context Windows node.",
                    },
                ),
                "prompt_mode": (
                    ["per_window", "single"],
                    {
                        "default": "per_window",
                        "tooltip": "per_window: one prompt block per context window (long videos). "
                        "single: one official FL2VA/T2VA prompt for a video that fits in a single window.",
                    },
                ),
                "strict_prompt_count": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "Raise an error if the number of prompt blocks does not exactly "
                        "match the number of context windows. Useful to catch a duration change.",
                    },
                ),
            },
            "optional": {
                "first_frame": ("IMAGE",),
                "last_frame": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("CONDITIONING", "LATENT")
    RETURN_NAMES = ("positive", "latent")
    FUNCTION = "build"
    CATEGORY = "model/conditioning/minimax"
    DESCRIPTION = (
        "MiniMax H3 long video helper: choose the final duration and give one complete prompt "
        "block per context window (separated by ---). Use single mode for one official "
        "FL2VA/T2VA prompt that fits in a single window."
    )

    def _encode_keyframe(self, image, vae, width, height, frame_index):
        resized = _resize_image(image[:1], width, height)
        keyframe = {"resolved_frame_index": int(frame_index)}
        keyframe["latent"] = vae.encode(resized)
        return resized, keyframe

    def build(
        self,
        clip,
        vae,
        width,
        height,
        duration_seconds,
        prompts,
        context_length,
        context_overlap,
        prompt_mode="per_window",
        strict_prompt_count=False,
        first_frame=None,
        last_frame=None,
    ):
        frame_count = align_frame_count(round(duration_seconds * FPS))
        latent_t = video_latent_t(frame_count)
        audio_t = round(frame_count / FPS * AUDIO_LATENT_FPS)
        latent = _empty_av_latent(width, height, latent_t, audio_t)

        ctx_latent = video_latent_t(align_frame_count(context_length))
        overlap_latent = min(
            video_latent_t(align_frame_count(context_overlap)), max(ctx_latent - 5, 1)
        )
        windows = static_windows(latent_t, ctx_latent, overlap_latent)
        window_count = len(windows)
        regions = window_regions(windows, latent_t)

        prompt_list = split_prompts(prompts)

        if prompt_mode == "single":
            if window_count > 1:
                raise ValueError(
                    "prompt_mode='single' but this duration produces "
                    f"{window_count} context windows. Use prompt_mode='per_window' and one "
                    "complete prompt block per window (separated by ---)."
                )
            prompt_list = [(prompts or "").strip()]

        if not prompt_list:
            prompt_list = [""]

        if (
            prompt_mode == "per_window"
            and window_count == 1
            and len(prompt_list) > 1
        ):
            logging.warning(
                "[MiniMax H3 Window Prompts] 1 window but %d prompt blocks; only the first "
                "block will be used.",
                len(prompt_list),
            )

        if (
            strict_prompt_count
            and prompt_mode == "per_window"
            and len(prompt_list) != window_count
        ):
            raise ValueError(
                f"{len(prompt_list)} prompt block(s) for {window_count} context window(s). "
                "Add/remove blocks, or disable strict_prompt_count."
            )

        if prompt_mode == "per_window" and window_count > 1:
            if (prompts or "").lstrip().startswith("How the reference pictures align"):
                logging.warning(
                    "[MiniMax H3 Window Prompts] FL2VA header detected in per-window mode. "
                    "Each window is a separate clip: keep the header only for single-window "
                    "videos, and use the I2VA line in the first block / L2VA line in the last "
                    "block only."
                )

        if window_count == 1:
            indices = [0]
        else:
            # spread the prompts evenly; repeats the closest one when there are
            # fewer prompts than windows and skips some when there are more.
            indices = [
                min(
                    len(prompt_list) - 1,
                    round(i * (len(prompt_list) - 1) / (window_count - 1)),
                )
                for i in range(window_count)
            ]

        # a window only receives the conditioning at its region index; the
        # clamped last window can share the previous one's region.
        used_indices = {indices[region] for region in set(regions)}
        used = len(used_indices)
        if used < len(prompt_list):
            logging.warning(
                "[MiniMax H3 Window Prompts] %d prompt(s) for %d window(s): %d prompt(s) "
                "will not be used. Increase the duration or remove prompts.",
                len(prompt_list),
                window_count,
                len(prompt_list) - used,
            )

        combined = []
        cache = {}
        for i, prompt_index in enumerate(indices):
            prompt = prompt_list[prompt_index]
            images = []
            keyframes = []

            if first_frame is not None and i == 0:
                image, keyframe = self._encode_keyframe(
                    first_frame, vae, width, height, 0
                )
                images.append(image)
                keyframes.append(keyframe)

            if last_frame is not None and i == window_count - 1:
                image, keyframe = self._encode_keyframe(
                    last_frame, vae, width, height, frame_count - 1
                )
                images.append(image)
                keyframes.append(keyframe)

            cache_key = (prompt, len(images))
            if not keyframes and cache_key in cache:
                combined.extend(cache[cache_key])
                continue

            if images:
                tokens = clip.tokenize(prompt, images=images)
            else:
                tokens = clip.tokenize(prompt)
            conditioning = clip.encode_from_tokens_scheduled(tokens)

            if keyframes:
                conditioning = node_helpers.conditioning_set_values(
                    conditioning, {"minimax_keyframes": keyframes}
                )
            if not keyframes:
                cache[cache_key] = conditioning

            combined.extend(conditioning)

        logging.info(
            "[MiniMax H3 Window Prompts] %.2fs -> %d frames (%d latent) -> %d window(s), "
            "%d conditioning(s), %d prompt block(s), mode=%s",
            frame_count / FPS,
            frame_count,
            latent_t,
            window_count,
            len(combined),
            len(prompt_list),
            prompt_mode,
        )

        return (combined, latent)


class MiniMaxH3AutoContext:
    """Duration + sequence count in, ready-to-sample H3 model/cond/latent out."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL",),
                "clip": ("CLIP",),
                "vae": ("VAE",),
                "width": (
                    "INT",
                    {"default": 864, "min": 64, "max": 8192, "step": 16},
                ),
                "height": (
                    "INT",
                    {"default": 480, "min": 64, "max": 8192, "step": 16},
                ),
                "duration_seconds": (
                    "FLOAT",
                    {
                        "default": 20.0,
                        "min": 0.2,
                        "max": 300.0,
                        "step": 0.1,
                        "tooltip": "Final video duration in seconds.",
                    },
                ),
                "sequences": (
                    "INT",
                    {
                        "default": 5,
                        "min": 1,
                        "max": 32,
                        "step": 1,
                        "tooltip": "Number of prompt blocks / context windows. The node computes "
                        "context_length and context_overlap so this is exact.",
                    },
                ),
                "prompts": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": DEFAULT_AUTO_PROMPTS,
                        "tooltip": "One complete T2VA block per sequence, separated by a line "
                        "containing only ---. The block count must equal sequences.",
                    },
                ),
                "sequential_preset": (
                    list(SEQUENTIAL_PRESETS) + [SEQUENTIAL_PRESET_CUSTOM],
                    {
                        "default": SEQUENTIAL_PRESET_DEFAULT,
                        "tooltip": "Préréglage de sequential_steps selon le LoRA et le nombre "
                        "total de steps. Choisis Personnalisé pour utiliser la valeur numérique "
                        "ci-dessous.",
                    },
                ),
                "sequential_steps": (
                    "INT",
                    {
                        "default": 6,
                        "min": 0,
                        "max": 10000,
                        "tooltip": "Utilisé seulement si sequential_preset = Personnalisé. "
                        "Nombre de steps faits fenêtre par fenêtre ; les steps restants sont "
                        "faits jointement. 0 = FreeNoise.",
                    },
                ),
                "carry_frames": (
                    "INT",
                    {
                        "default": 5,
                        "min": 5,
                        "max": 16367,
                        "step": 17,
                        "tooltip": "Real frames carried from one window to the next in sequential "
                        "mode. 5 matches the usual MiniMax H3 setting.",
                    },
                ),
            },
            "optional": {
                "first_frame": ("IMAGE",),
                "last_frame": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("MODEL", "CONDITIONING", "LATENT", "INT")
    RETURN_NAMES = ("model", "positive", "latent", "frames")
    FUNCTION = "build"
    CATEGORY = "model/patch/minimax"
    DESCRIPTION = (
        "MiniMax H3 Auto Context: choose a duration and a number of sequences; the node "
        "computes context_length/context_overlap, applies the context windows to the model "
        "and builds one conditioning per sequence. No manual context maths. The 'frames' "
        "INT output is the real frame count of the final video."
    )

    def _encode_keyframe(self, image, vae, width, height, frame_index):
        resized = _resize_image(image[:1], width, height)
        keyframe = {"resolved_frame_index": int(frame_index)}
        keyframe["latent"] = vae.encode(resized)
        return resized, keyframe

    def build(
        self,
        model,
        clip,
        vae,
        width,
        height,
        duration_seconds,
        sequences,
        prompts,
        sequential_preset=SEQUENTIAL_PRESET_DEFAULT,
        sequential_steps=6,
        carry_frames=5,
        first_frame=None,
        last_frame=None,
    ):
        sequences = max(1, int(sequences))
        frame_count = align_frame_count(round(duration_seconds * FPS))
        latent_t = video_latent_t(frame_count)
        audio_t = round(frame_count / FPS * AUDIO_LATENT_FPS)

        choice = choose_auto_context(latent_t, sequences)
        if choice is None:
            supported = [
                n for n in range(1, 33) if choose_auto_context(latent_t, n) is not None
            ]
            if supported:
                hint = (
                    f"Supported sequence counts for this duration: "
                    f"{supported[0]} to {supported[-1]}."
                )
            else:
                hint = "Shorten the video."
            raise ValueError(
                f"Cannot fit {sequences} sequence(s) into {frame_count / FPS:.2f}s with a "
                f"safe context window (max {MAX_AUTO_CONTEXT_LATENT} latent frames, about "
                f"{MAX_AUTO_CONTEXT_LATENT / 5 * 17 / FPS:.1f}s). {hint} Change the number of "
                "sequences or the duration."
            )

        context_latent, overlap_latent, num_regions, regions = choice
        windows = static_windows(latent_t, context_latent, overlap_latent)
        if len(windows) != sequences:
            raise RuntimeError(
                f"Internal error: chose context_length={context_latent}, "
                f"context_overlap={overlap_latent} for {len(windows)} window(s), "
                f"expected {sequences}."
            )

        prompt_list = split_prompts(prompts)
        if not prompt_list:
            prompt_list = [""]
        if sequences > 1 and (prompts or "").lstrip().startswith(
            "How the reference pictures align"
        ):
            logging.warning(
                "[MiniMax H3 Auto Context] FL2VA header detected with %d sequences. "
                "Each sequence is a separate clip: remove the global FL2VA header and "
                "use the I2VA line in the first block / L2VA line in the last block only.",
                sequences,
            )
        if len(prompt_list) != sequences:
            raise ValueError(
                f"{len(prompt_list)} prompt block(s) for {sequences} sequence(s). "
                "Write exactly one complete prompt block per sequence, separated by a line "
                "containing only ---."
            )

        if sequential_preset == SEQUENTIAL_PRESET_CUSTOM:
            effective_steps = int(sequential_steps)
        else:
            effective_steps = SEQUENTIAL_PRESETS.get(
                sequential_preset, int(sequential_steps)
            )
        effective_steps = max(0, effective_steps)

        if context_latent > 62:
            logging.warning(
                "[MiniMax H3 Auto Context] Context window is %.1fs (%d latent frames). "
                "If VRAM is tight, lower width/height or use more sequences.",
                frames_from_latent(context_latent) / FPS,
                context_latent,
            )

        latent = _empty_av_latent(width, height, latent_t, audio_t)

        # Each window reads cond_in[region]; pad K when natural regions collide.
        combined: list = [None] * num_regions
        cache = {}
        for index, prompt in enumerate(prompt_list):
            images = []
            keyframes = []

            if first_frame is not None and index == 0:
                image, keyframe = self._encode_keyframe(
                    first_frame, vae, width, height, 0
                )
                images.append(image)
                keyframes.append(keyframe)

            if last_frame is not None and index == len(prompt_list) - 1:
                image, keyframe = self._encode_keyframe(
                    last_frame, vae, width, height, frame_count - 1
                )
                images.append(image)
                keyframes.append(keyframe)

            cache_key = (prompt, len(images))
            if not keyframes and cache_key in cache:
                conditioning = cache[cache_key]
            else:
                if images:
                    tokens = clip.tokenize(prompt, images=images)
                else:
                    tokens = clip.tokenize(prompt)
                conditioning = clip.encode_from_tokens_scheduled(tokens)
                if keyframes:
                    conditioning = node_helpers.conditioning_set_values(
                        conditioning, {"minimax_keyframes": keyframes}
                    )
                else:
                    cache[cache_key] = conditioning

            combined[regions[index]] = conditioning

        fallback = combined[regions[0]]
        for index in range(num_regions):
            if combined[index] is None:
                combined[index] = fallback

        flat_conditioning = []
        for conditioning in combined:
            flat_conditioning.extend(conditioning)

        model = apply_auto_context(
            model,
            context_latent,
            overlap_latent,
            effective_steps,
            int(carry_frames),
        )

        logging.info(
            "[MiniMax H3 Auto Context] %.2fs, %d sequence(s) -> %d window(s); "
            "context_length=%d latent (%d frames, %.2fs), context_overlap=%d latent "
            "(%d frames, %.2fs), cond regions K=%d; sequential_steps=%d (%s), "
            "carry_frames=%d",
            frame_count / FPS,
            sequences,
            len(windows),
            context_latent,
            frames_from_latent(context_latent),
            frames_from_latent(context_latent) / FPS,
            overlap_latent,
            frames_from_latent(overlap_latent),
            frames_from_latent(overlap_latent) / FPS,
            num_regions,
            effective_steps,
            sequential_preset,
            carry_frames,
        )

        return (model, flat_conditioning, latent, frame_count)


# Reference pipeline constants, mirrored from comfy_extras/nodes_minimax_h3.py
REF_IMAGE_SHORT_EDGE = 2048
REF_CANVAS_MULTIPLE = 32
REF_BASE_SHORT_EDGE = 768
REF_MAX_PIXELS = 768 * 1344


def _fit_ref_canvas(width: int, height: int) -> tuple[int, int]:
    """768-short-edge canvas with a 768*1344 area cap, per-axis round to 32."""
    ratio = width / height
    if ratio >= 1.0:
        nom_w, nom_h = REF_BASE_SHORT_EDGE * ratio, REF_BASE_SHORT_EDGE
    else:
        nom_w, nom_h = REF_BASE_SHORT_EDGE, REF_BASE_SHORT_EDGE / ratio
    if nom_w * nom_h > REF_MAX_PIXELS:
        scale = math.sqrt(REF_MAX_PIXELS / (nom_w * nom_h))
        nom_w, nom_h = nom_w * scale, nom_h * scale
    return (
        max(REF_CANVAS_MULTIPLE, round(nom_w / REF_CANVAS_MULTIPLE) * REF_CANVAS_MULTIPLE),
        max(REF_CANVAS_MULTIPLE, round(nom_h / REF_CANVAS_MULTIPLE) * REF_CANVAS_MULTIPLE),
    )


def _resize_no_crop(image, width: int, height: int):
    """Aspect-preserving resize (the caller already picked a non-upscaling size)."""
    samples = image[..., :3].movedim(-1, 1)
    samples = comfy.utils.common_upscale(samples, width, height, "lanczos", "disabled")
    return samples.movedim(1, -1)


def _encode_ref_audio(audio_vae, audio):
    """Reference audio -> (audio latent, latent frames), same as the core ref node."""
    import comfy.audio

    waveform = audio["waveform"]
    sample_rate = audio["sample_rate"]
    vae_rate = getattr(audio_vae, "audio_sample_rate", 32000)
    if sample_rate != vae_rate:
        waveform = comfy.audio.resample(waveform, sample_rate, vae_rate)
    latent = audio_vae.encode(waveform[:1].movedim(1, -1))
    return latent, latent.shape[-1]


def _build_ref_assets(
    vae,
    audio_vae,
    width: int,
    height: int,
    frame_count: int,
    ref_image_size: str,
    ref_images: list,
    ref_video,
    ref_video_audio,
    ref_audios: list,
) -> tuple[list, list]:
    """Build the Qwen reference items and the DiT reference blocks once."""
    ref_items = []
    ref_blocks = []

    for image in ref_images:
        img_h, img_w = image.shape[1], image.shape[2]
        if ref_image_size == "max":
            scale = min(1.0, REF_IMAGE_SHORT_EDGE / min(img_w, img_h))
        else:
            scale = min(1.0, math.sqrt((width * height) / (img_w * img_h)))
        target_w = max(
            REF_CANVAS_MULTIPLE, round(img_w * scale / REF_CANVAS_MULTIPLE) * REF_CANVAS_MULTIPLE
        )
        target_h = max(
            REF_CANVAS_MULTIPLE, round(img_h * scale / REF_CANVAS_MULTIPLE) * REF_CANVAS_MULTIPLE
        )
        resized = _resize_no_crop(image[:1], target_w, target_h)
        ref_items.append({"type": "image", "data": resized})
        if vae is not None:
            ref_blocks.append(
                {
                    "kind": "image",
                    "latent_h": target_h // 16,
                    "latent_w": target_w // 16,
                    "latent": vae.encode(resized),
                }
            )

    if ref_video is not None:
        vid_h, vid_w = ref_video.shape[1], ref_video.shape[2]
        canvas_w, canvas_h = _fit_ref_canvas(vid_w, vid_h)
        if vid_w * vid_h < canvas_w * canvas_h:
            canvas_w = max(
                REF_CANVAS_MULTIPLE, round(vid_w / REF_CANVAS_MULTIPLE) * REF_CANVAS_MULTIPLE
            )
            canvas_h = max(
                REF_CANVAS_MULTIPLE, round(vid_h / REF_CANVAS_MULTIPLE) * REF_CANVAS_MULTIPLE
            )
        frames = _resize_no_crop(ref_video, canvas_w, canvas_h)
        if frames.shape[0] > frame_count:
            frames = frames[:frame_count]
        count = frames.shape[0]
        if count < 5:
            raise ValueError(
                "Reference videos need at least 5 frames (~0.2s at 24 fps)."
            )
        while count % 17 != 5:
            count -= 1
        frames = frames[:count]

        if ref_video_audio is not None:
            ref_items.append({"type": "audio"})
        sample_idx = list(range(0, frames.shape[0], FPS // 2))
        ref_items.append(
            {
                "type": "video",
                "data": frames[sample_idx],
                "timestamps": [index / 2.0 for index in range(len(sample_idx))],
            }
        )

        video_latent = vae.encode(frames)
        audio_latent, ref_audio_t = (None, 0)
        if ref_video_audio is not None and audio_vae is not None:
            audio_latent, ref_audio_t = _encode_ref_audio(audio_vae, ref_video_audio)
        ref_blocks.append(
            {
                "kind": "video_audio" if ref_audio_t else "video",
                "latent_t": video_latent.shape[2],
                "latent_h": canvas_h // 16,
                "latent_w": canvas_w // 16,
                "ref_audio_t": ref_audio_t,
                "latent": video_latent,
                "audio_latent": audio_latent,
            }
        )

    for audio in ref_audios:
        ref_items.append({"type": "audio"})
        audio_latent, ref_audio_t = _encode_ref_audio(audio_vae, audio)
        ref_blocks.append(
            {"kind": "audio", "ref_audio_t": ref_audio_t, "audio_latent": audio_latent}
        )

    return ref_items, ref_blocks


class MiniMaxH3AutoContextRef:
    """Duration + sequences + <Picture N> references -> H3 ref2va model/cond/latent."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL",),
                "clip": ("CLIP",),
                "vae": ("VAE",),
                "audio_vae": ("VAE",),
                "width": (
                    "INT",
                    {"default": 864, "min": 64, "max": 8192, "step": 16},
                ),
                "height": (
                    "INT",
                    {"default": 480, "min": 64, "max": 8192, "step": 16},
                ),
                "duration_seconds": (
                    "FLOAT",
                    {
                        "default": 20.0,
                        "min": 0.2,
                        "max": 300.0,
                        "step": 0.1,
                        "tooltip": "Durée finale de la vidéo, en secondes.",
                    },
                ),
                "sequences": (
                    "INT",
                    {
                        "default": 5,
                        "min": 1,
                        "max": 32,
                        "step": 1,
                        "tooltip": "Nombre de blocs de prompt / fenêtres de contexte. Le node "
                        "calcule context_length et context_overlap pour que ce soit exact.",
                    },
                ),
                "prompts": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": DEFAULT_AUTO_REF_PROMPTS,
                        "tooltip": "Un bloc complet de réécriture full-reference par séquence, "
                        "séparés par une ligne ne contenant que ---. Six sections : "
                        "subject_definitions, summary, retention_analysis, "
                        "detailed_description, overall_soundscape, non_diegetic_music.",
                    },
                ),
                "ref_image_size": (
                    ["match", "max"],
                    {
                        "default": "match",
                        "tooltip": "match : chaque image de référence est réduite à la surface de "
                        "la génération. max : bord court 2048 px pour une meilleure fidélité "
                        "d'identité, mais beaucoup plus lent (les tokens de référence passent à "
                        "chaque step).",
                    },
                ),
                "sequential_preset": (
                    list(SEQUENTIAL_PRESETS) + [SEQUENTIAL_PRESET_CUSTOM],
                    {
                        "default": SEQUENTIAL_PRESET_DEFAULT,
                        "tooltip": "Préréglage de sequential_steps selon le LoRA et le nombre "
                        "total de steps. Choisis Personnalisé pour utiliser la valeur numérique "
                        "ci-dessous.",
                    },
                ),
                "sequential_steps": (
                    "INT",
                    {
                        "default": 6,
                        "min": 0,
                        "max": 10000,
                        "tooltip": "Utilisé seulement si sequential_preset = Personnalisé. "
                        "Nombre de steps faits fenêtre par fenêtre ; les steps restants sont "
                        "faits jointement. 0 = FreeNoise.",
                    },
                ),
                "carry_frames": (
                    "INT",
                    {
                        "default": 5,
                        "min": 5,
                        "max": 16367,
                        "step": 17,
                        "tooltip": "Images réelles reportées d'une fenêtre à la suivante en mode "
                        "séquentiel. 5 correspond au réglage H3 habituel.",
                    },
                ),
            },
            "optional": {
                "ref_image_1": ("IMAGE",),
                "ref_image_2": ("IMAGE",),
                "ref_image_3": ("IMAGE",),
                "ref_image_4": ("IMAGE",),
                "ref_video": ("IMAGE",),
                "ref_video_audio": ("AUDIO",),
                "ref_audio_1": ("AUDIO",),
                "ref_audio_2": ("AUDIO",),
            },
        }

    RETURN_TYPES = ("MODEL", "CONDITIONING", "LATENT", "INT")
    RETURN_NAMES = ("model", "positive", "latent", "frames")
    FUNCTION = "build"
    CATEGORY = "model/patch/minimax"
    DESCRIPTION = (
        "MiniMax H3 Auto Context Ref: full-reference (ref2va) long videos. Choose a duration, "
        "a number of sequences and connect <Picture N> references; the node computes "
        "context_length/context_overlap, applies the context windows, tokenizes one "
        "six-section prompt block per sequence with the references and returns the frame "
        "count on 'frames'."
    )

    def build(
        self,
        model,
        clip,
        vae,
        audio_vae,
        width,
        height,
        duration_seconds,
        sequences,
        prompts,
        ref_image_size="match",
        sequential_preset=SEQUENTIAL_PRESET_DEFAULT,
        sequential_steps=6,
        carry_frames=5,
        ref_image_1=None,
        ref_image_2=None,
        ref_image_3=None,
        ref_image_4=None,
        ref_video=None,
        ref_video_audio=None,
        ref_audio_1=None,
        ref_audio_2=None,
    ):
        sequences = max(1, int(sequences))
        frame_count = align_frame_count(round(duration_seconds * FPS))
        latent_t = video_latent_t(frame_count)
        audio_t = round(frame_count / FPS * AUDIO_LATENT_FPS)

        choice = choose_auto_context(latent_t, sequences)
        if choice is None:
            supported = [
                n for n in range(1, 33) if choose_auto_context(latent_t, n) is not None
            ]
            if supported:
                hint = (
                    f"Supported sequence counts for this duration: "
                    f"{supported[0]} to {supported[-1]}."
                )
            else:
                hint = "Shorten the video."
            raise ValueError(
                f"Cannot fit {sequences} sequence(s) into {frame_count / FPS:.2f}s with a "
                f"safe context window (max {MAX_AUTO_CONTEXT_LATENT} latent frames, about "
                f"{MAX_AUTO_CONTEXT_LATENT / 5 * 17 / FPS:.1f}s). {hint} Change the number of "
                "sequences or the duration."
            )

        context_latent, overlap_latent, num_regions, regions = choice
        windows = static_windows(latent_t, context_latent, overlap_latent)
        if len(windows) != sequences:
            raise RuntimeError(
                f"Internal error: chose context_length={context_latent}, "
                f"context_overlap={overlap_latent} for {len(windows)} window(s), "
                f"expected {sequences}."
            )

        prompt_list = split_prompts(prompts)
        if not prompt_list:
            prompt_list = [""]
        if len(prompt_list) != sequences:
            raise ValueError(
                f"{len(prompt_list)} prompt block(s) for {sequences} sequence(s). "
                "Write exactly one complete full-reference prompt block per sequence, "
                "separated by a line containing only ---."
            )

        ref_images = [
            image
            for image in (ref_image_1, ref_image_2, ref_image_3, ref_image_4)
            if image is not None
        ]
        ref_audios = [audio for audio in (ref_audio_1, ref_audio_2) if audio is not None]
        has_visual_refs = bool(ref_images) or ref_video is not None

        if not has_visual_refs and not ref_audios and ref_video_audio is None:
            logging.warning(
                "[MiniMax H3 Auto Context Ref] no reference asset connected. The node runs "
                "like MiniMax H3 Auto Context, without <Picture N>/<Audio N> references."
            )
        elif has_visual_refs and not all(
            "subject_definitions" in block for block in prompt_list
        ):
            logging.warning(
                "[MiniMax H3 Auto Context Ref] a prompt block has no 'subject_definitions:' "
                "section. <Subject N>/<Picture N> tags cannot be resolved without it; use "
                "prompts/SYSTEM_PROMPT_BONSAI_REF_FR.md."
            )

        if sequential_preset == SEQUENTIAL_PRESET_CUSTOM:
            effective_steps = int(sequential_steps)
        else:
            effective_steps = SEQUENTIAL_PRESETS.get(
                sequential_preset, int(sequential_steps)
            )
        effective_steps = max(0, effective_steps)

        if context_latent > 62:
            logging.warning(
                "[MiniMax H3 Auto Context Ref] Context window is %.1fs (%d latent frames). "
                "If VRAM is tight, lower width/height or use more sequences.",
                frames_from_latent(context_latent) / FPS,
                context_latent,
            )

        # References are encoded once: every sequence reuses the same latent blocks.
        ref_items, ref_blocks = _build_ref_assets(
            vae,
            audio_vae,
            width,
            height,
            frame_count,
            ref_image_size,
            ref_images,
            ref_video,
            ref_video_audio,
            ref_audios,
        )

        latent = _empty_av_latent(width, height, latent_t, audio_t)

        combined: list = [None] * num_regions
        for index, prompt in enumerate(prompt_list):
            try:
                tokens = clip.tokenize(prompt, minimax_ref_items=ref_items)
            except TypeError as error:  # pragma: no cover - depends on the ComfyUI build
                raise RuntimeError(
                    "This ComfyUI build's minimax CLIP does not accept reference items. "
                    "Use a build with comfy_extras/nodes_minimax_h3.py (ref2va)."
                ) from error
            conditioning = clip.encode_from_tokens_scheduled(tokens)
            if ref_blocks:
                conditioning = node_helpers.conditioning_set_values(
                    conditioning, {"minimax_refs": ref_blocks}
                )
            combined[regions[index]] = conditioning

        fallback = combined[regions[0]]
        for index in range(num_regions):
            if combined[index] is None:
                combined[index] = fallback

        flat_conditioning = []
        for conditioning in combined:
            flat_conditioning.extend(conditioning)

        model = apply_auto_context(
            model,
            context_latent,
            overlap_latent,
            effective_steps,
            int(carry_frames),
        )

        logging.info(
            "[MiniMax H3 Auto Context Ref] %.2fs, %d sequence(s) -> %d window(s); "
            "context_length=%d latent (%d frames, %.2fs), context_overlap=%d latent "
            "(%d frames, %.2fs), cond regions K=%d; sequential_steps=%d (%s), "
            "carry_frames=%d; refs: %d image(s), video=%s, %d audio(s), size=%s",
            frame_count / FPS,
            sequences,
            len(windows),
            context_latent,
            frames_from_latent(context_latent),
            frames_from_latent(context_latent) / FPS,
            overlap_latent,
            frames_from_latent(overlap_latent),
            frames_from_latent(overlap_latent) / FPS,
            num_regions,
            effective_steps,
            sequential_preset,
            carry_frames,
            len(ref_images),
            ref_video is not None,
            len(ref_audios) + (1 if ref_video_audio is not None else 0),
            ref_image_size,
        )

        return (model, flat_conditioning, latent, frame_count)


NODE_CLASS_MAPPINGS = {
    "MiniMaxH3WindowPrompts": MiniMaxH3WindowPrompts,
    "MiniMaxH3AutoContext": MiniMaxH3AutoContext,
    "MiniMaxH3AutoContextRef": MiniMaxH3AutoContextRef,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MiniMaxH3WindowPrompts": "MiniMax H3 Window Prompts",
    "MiniMaxH3AutoContext": "MiniMax H3 Auto Context (durée + séquences)",
    "MiniMaxH3AutoContextRef": "MiniMax H3 Auto Context Ref (durée + séquences + références)",
}
