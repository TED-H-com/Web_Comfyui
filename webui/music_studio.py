"""Bounded local graph builders for the explicitly selected Music3/YuE2 engines.

Model execution belongs to ComfyUI's existing queue. This module only validates
user text and builds API graphs; it never downloads models or creates audio.
Sampler defaults follow the installed official templates (0.11.66). The shorter
product duration limit keeps a single request bounded on the shared workstation.
"""
from __future__ import annotations

import math
import re
import secrets


MINIMAX_MODEL = "minimax_music3_dit_fp16.safetensors"
MINIMAX_CLIP = "minimax_music3_text_encoder_pruned_int8_convrot.safetensors"
MINIMAX_VAE = "minimax_music3_dav.safetensors"
YUE_MODEL = "yue2_3b_int8_convrot.safetensors"
MAX_SECONDS = 120
MAX_PROMPT = 4000
MAX_LYRICS = 6000
MAX_SEED = 2**53 - 1


def _feature(feature_id: str, engine: str, builder: str, models: list[str], nodes: list[str], steps: int, cfg: float) -> dict:
    return {
        "id": feature_id, "studio": "music", "kind": "generate",
        "title": f"{engine} 音樂", "subtitle": "文字描述與歌詞 → 本機音訊",
        "builder": builder, "toolGroup": "music", "versionLabel": engine,
        "uploads": [], "requiredModels": models, "requiredNodes": nodes,
        "note": "留空歌詞可製作純音樂。秒數是上限，模型可能提前結束；完成後可在工作紀錄查看與下載音訊。",
        "fields": [
            {"id": "prompt", "type": "textarea", "label": "音樂描述", "default": "",
             "rows": 4, "required": True, "maxLength": MAX_PROMPT,
             "placeholder": "描述曲風、樂器、情緒與演唱方式"},
            {"id": "lyrics", "type": "textarea", "label": "歌詞（可留空）", "default": "",
             "rows": 5, "maxLength": MAX_LYRICS},
            {"id": "maxDuration", "type": "number", "label": "最長秒數", "default": 30,
             "min": 1, "max": MAX_SECONDS, "step": 1},
            {"id": "steps", "type": "slider", "label": "步數", "default": steps,
             "min": 1, "max": 60, "step": 1, "advanced": True},
            {"id": "cfg", "type": "slider", "label": "CFG", "default": cfg,
             "min": 0, "max": 10, "step": .1, "advanced": True},
            {"id": "seed", "type": "number", "label": "種子（-1 隨機）", "default": -1,
             "min": -1, "max": MAX_SEED, "step": 1, "advanced": True},
        ],
    }


FEATURES = [
    _feature("music-minimax3", "MiniMax-Music3", "minimax_music3",
             [MINIMAX_MODEL, MINIMAX_CLIP, MINIMAX_VAE],
             ["UNETLoader", "CLIPLoader", "VAELoader", "MiniMaxMusic3TextEncode",
              "EmptyMiniMaxMusic3LatentAudio", "ConditioningZeroOut", "KSampler",
              "VAEDecodeAudioTiled", "SaveAudio"], 30, 1.7),
    _feature("music-yue2", "YuE2", "yue2", [YUE_MODEL],
             ["CheckpointLoaderSimple", "YuE2GenerateMusic", "EmptyYuE2LatentAudio",
              "ConditioningZeroOut", "KSampler", "VAEDecodeAudio", "SaveAudio"], 32, 1.0),
]


def _number(value: object, low: float, high: float, label: str, *, integer: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"{label} 必須是數字")
    try:
        result = float(value)
    except (ValueError, OverflowError) as error:
        raise ValueError(f"{label} 必須是數字") from error
    if not math.isfinite(result) or not low <= result <= high or (integer and not result.is_integer()):
        raise ValueError(f"{label} 超出允許範圍")
    return result


def _text(value: object, limit: int, label: str, *, required: bool = False) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{label} 必須是最多 {limit} 字的文字")
    if (any(ord(c) < 32 and c not in "\n\r\t" for c in value)
            or any(0xD800 <= ord(c) <= 0xDFFF for c in value)):
        raise ValueError(f"{label} 包含無效控制字元")
    if required and not value.strip():
        raise ValueError(f"請填寫{label}")
    return value


def _options(object_info: dict, node: str, field: str) -> list:
    inputs = object_info.get(node, {}).get("input", {})
    if not isinstance(inputs, dict):
        return []
    required, optional = inputs.get("required", {}), inputs.get("optional", {})
    if not isinstance(required, dict) or not isinstance(optional, dict):
        return []
    schema = required.get(field, optional.get(field))
    if not isinstance(schema, list) or not schema:
        return []
    if isinstance(schema[0], list):
        return schema[0]
    if schema[0] == "COMBO" and len(schema) > 1 and isinstance(schema[1], dict):
        values = schema[1].get("options", [])
        return values if isinstance(values, list) else []
    return []


def _runtime(feature: dict, object_info: object) -> None:
    if not isinstance(object_info, dict) or not object_info:
        raise ValueError("音樂生成服務暫時無法連線")
    for node in feature["requiredNodes"]:
        if not isinstance(object_info.get(node), dict):
            raise ValueError(f"本機缺少音樂節點：{node}")
    selections = [("CheckpointLoaderSimple", "ckpt_name", YUE_MODEL)] if feature["id"] == "music-yue2" else [
        ("UNETLoader", "unet_name", MINIMAX_MODEL),
        ("CLIPLoader", "clip_name", MINIMAX_CLIP),
        ("CLIPLoader", "type", "minimax"),
        ("VAELoader", "vae_name", MINIMAX_VAE),
    ]
    for node, field, choice in selections:
        if choice not in _options(object_info, node, field):
            raise ValueError(f"本機音樂模型尚未就緒：{choice}")


def build_prompt(feature_id: str, settings: dict, object_info: dict) -> dict:
    """Return one local API graph after validating inputs and node availability.

    The caller supplies its trusted ``output_prefix`` as ``settings['prefix']``
    and retains responsibility for account admission, job identity and receipts.
    A node catalogue is mandatory; no network call is performed by this module.
    """
    feature = next((item for item in FEATURES if item["id"] == feature_id), None)
    if feature is None:
        raise ValueError("不支援的音樂模型")
    if not isinstance(settings, dict):
        raise ValueError("音樂設定格式無效")
    prompt = _text(settings.get("prompt", ""), MAX_PROMPT, "音樂描述", required=True)
    lyrics = _text(settings.get("lyrics", ""), MAX_LYRICS, "歌詞")
    seconds = _number(settings.get("maxDuration", 30), 1, MAX_SECONDS, "最長秒數")
    minimax = feature_id == "music-minimax3"
    steps = int(_number(settings.get("steps", 30 if minimax else 32), 1, 60, "步數", integer=True))
    cfg = _number(settings.get("cfg", 1.7 if minimax else 1), 0, 10, "CFG")
    seed = int(_number(settings.get("seed", -1), -1, MAX_SEED, "種子", integer=True))
    if seed == -1:
        seed = secrets.randbelow(MAX_SEED + 1)
    prefix = settings.get("prefix", f"Castle/{feature_id}")
    if (not isinstance(prefix, str) or len(prefix) > 200
            or not re.fullmatch(r"Castle(?:/[A-Za-z0-9_.-]+)+", prefix)
            or any(part in {".", ".."} for part in prefix.split("/"))):
        raise ValueError("音樂輸出位置無效")
    _runtime(feature, object_info)
    graph: dict[str, dict] = {}
    if minimax:
        graph.update({
            "1": {"class_type": "UNETLoader", "inputs": {"unet_name": MINIMAX_MODEL, "weight_dtype": "default"}},
            "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": MINIMAX_CLIP, "type": "minimax", "device": "default"}},
            "3": {"class_type": "VAELoader", "inputs": {"vae_name": MINIMAX_VAE}},
            "4": {"class_type": "MiniMaxMusic3TextEncode", "inputs": {
                "clip": ["2", 0], "caption": prompt, "lyrics": lyrics, "seed": seed,
                "max_duration": seconds, "cfg_scale": 1.7, "top_k": 50}},
        })
    else:
        graph.update({
            "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": YUE_MODEL}},
            "4": {"class_type": "YuE2GenerateMusic", "inputs": {
                "clip": ["1", 1], "style": prompt, "lyrics": lyrics, "abc": "", "seed": seed,
                "mode": "full", "max_duration": seconds, "temperature": 1.0, "top_p": .95,
                "top_k": 100, "repetition_penalty": 1.2, "cfg_scale": 1.0}},
        })
    graph.update({
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
        "6": {"class_type": "EmptyMiniMaxMusic3LatentAudio" if minimax else "EmptyYuE2LatentAudio",
              "inputs": {"seconds": ["4", 1], "batch_size": 1}},
        "7": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["6", 0],
            "seed": seed, "steps": steps, "cfg": cfg, "sampler_name": "euler" if minimax else "dpm_2",
            "scheduler": "simple" if minimax else "sgm_uniform", "denoise": 1.0}},
        "8": {"class_type": "VAEDecodeAudioTiled" if minimax else "VAEDecodeAudio",
              "inputs": {"samples": ["7", 0], "vae": ["3", 0] if minimax else ["1", 2]}},
        "9": {"class_type": "SaveAudio", "inputs": {"audio": ["8", 0], "filename_prefix": prefix}},
    })
    if minimax:
        graph["8"]["inputs"].update(tile_size=1536, overlap=64)
    return graph
