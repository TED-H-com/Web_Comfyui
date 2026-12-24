"""Input boundaries and the official music graph wiring, without inference."""
from copy import deepcopy

import pytest

from webui import music_studio as music


@pytest.fixture
def nodes():
    # Fixed execution-node contract observed on ComfyUI 0.37.0. This is separate
    # from FEATURES so a declaration cannot silently make its own test pass.
    result = {name: {} for name in (
        "UNETLoader", "CLIPLoader", "VAELoader", "MiniMaxMusic3TextEncode",
        "EmptyMiniMaxMusic3LatentAudio", "ConditioningZeroOut", "KSampler",
        "VAEDecodeAudioTiled", "SaveAudio", "CheckpointLoaderSimple",
        "YuE2GenerateMusic", "EmptyYuE2LatentAudio", "VAEDecodeAudio",
    )}
    for node, field, values in (
        ("UNETLoader", "unet_name", ["minimax_music3_dit_fp16.safetensors"]),
        ("CLIPLoader", "clip_name", ["minimax_music3_text_encoder_pruned_int8_convrot.safetensors"]),
        ("CLIPLoader", "type", ["minimax", "yue2"]),
        ("VAELoader", "vae_name", ["minimax_music3_dav.safetensors"]),
        ("CheckpointLoaderSimple", "ckpt_name", ["yue2_3b_int8_convrot.safetensors"]),
    ):
        result[node].setdefault("input", {}).setdefault("required", {})[field] = [values]
    return result


@pytest.mark.parametrize("feature", ["music-minimax3", "music-yue2"])
def test_generated_duration_drives_latent_and_same_seed_drives_both_stages(nodes, feature):
    graph = music.build_prompt(feature, {"prompt": "instrumental", "seed": 42, "maxDuration": 8}, nodes)
    assert graph["4"]["inputs"]["max_duration"] == 8
    assert graph["6"]["inputs"] == {"seconds": ["4", 1], "batch_size": 1}
    assert graph["4"]["inputs"]["seed"] == graph["7"]["inputs"]["seed"] == 42
    assert graph["7"]["inputs"]["positive"] == ["4", 0]
    assert graph["5"]["inputs"]["conditioning"] == ["4", 0]
    assert graph["9"] == {"class_type": "SaveAudio", "inputs": {
        "audio": ["8", 0], "filename_prefix": f"Castle/{feature}"}}


def test_minimax_loader_and_tiled_decode_contract(nodes):
    graph = music.build_prompt("music-minimax3", {"prompt": "quiet instrumental", "seed": 0}, nodes)
    assert graph["2"]["inputs"]["type"] == "minimax"
    assert graph["4"]["class_type"] == "MiniMaxMusic3TextEncode"
    assert graph["4"]["inputs"]["clip"] == ["2", 0]
    assert graph["4"]["inputs"]["lyrics"] == ""
    assert graph["7"]["inputs"]["steps"] == 30
    assert graph["7"]["inputs"]["sampler_name"] == "euler"
    assert graph["7"]["inputs"]["scheduler"] == "simple"
    assert graph["8"] == {"class_type": "VAEDecodeAudioTiled", "inputs": {
        "samples": ["7", 0], "vae": ["3", 0], "tile_size": 1536, "overlap": 64}}


def test_yue_uses_checkpoint_outputs_and_supported_empty_score(nodes):
    graph = music.build_prompt("music-yue2", {"prompt": "quiet instrumental", "seed": 0}, nodes)
    assert graph["1"]["class_type"] == "CheckpointLoaderSimple"
    assert graph["4"]["inputs"]["clip"] == ["1", 1]
    assert graph["4"]["inputs"]["abc"] == ""
    assert graph["4"]["inputs"]["mode"] == "full"
    assert graph["8"]["inputs"]["vae"] == ["1", 2]
    assert graph["7"]["inputs"]["steps"] == 32
    assert graph["7"]["inputs"]["sampler_name"] == "dpm_2"
    assert graph["7"]["inputs"]["scheduler"] == "sgm_uniform"
    assert not any(n["class_type"] in {"YuE2GenerateABC", "LoadAudio"} for n in graph.values())


@pytest.mark.parametrize("field,value", [
    ("prompt", " "), ("prompt", []), ("prompt", "x" * 4001),
    ("lyrics", "x" * 6001), ("lyrics", {}), ("lyrics", "text\x00"),
    ("prompt", "\ud800"), ("lyrics", "\udfff"),
    ("maxDuration", 0), ("maxDuration", 121), ("maxDuration", float("inf")),
    ("maxDuration", "NaN"), ("maxDuration", True), ("maxDuration", None),
    ("steps", 0), ("steps", 61), ("steps", 1.5), ("steps", {}),
    ("cfg", -1), ("cfg", 11), ("cfg", "NaN"),
    ("seed", -2), ("seed", 2**53), ("seed", .1), ("seed", True),
    ("seed", 10**1000),
    ("prefix", "/tmp/escape"), ("prefix", "Castle/../escape"),
    ("prefix", "Castle/%date:yyyy%"), ("prefix", "Castle/a\\b"),
    ("prefix", "Castle/."), ("prefix", 4), ("prefix", "Castle/" + "a" * 201),
])
def test_reject_invalid_inputs_before_graph(nodes, field, value):
    with pytest.raises(ValueError):
        music.build_prompt("music-minimax3", {"prompt": "instrumental", field: value}, nodes)


def test_preserves_plain_user_lyrics_and_owner_prefix_without_mutating_inputs(nodes):
    settings = {"prompt": "instrumental", "lyrics": "\t[Verse]\nuser text\r\n",
                "seed": 0, "prefix": "Castle/c/test-owner/music_20261224_a1b2"}
    before = deepcopy(settings)
    graph = music.build_prompt("music-minimax3", settings, nodes)
    assert settings == before
    assert graph["4"]["inputs"]["lyrics"] == settings["lyrics"]
    assert graph["9"]["inputs"]["filename_prefix"] == settings["prefix"]


def test_missing_node_or_model_refuses_instead_of_selecting_another_engine(nodes):
    del nodes["MiniMaxMusic3TextEncode"]
    with pytest.raises(ValueError, match="MiniMaxMusic3TextEncode"):
        music.build_prompt("music-minimax3", {"prompt": "instrumental"}, nodes)
    nodes["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"] = [["other.safetensors"]]
    with pytest.raises(ValueError, match="yue2_3b"):
        music.build_prompt("music-yue2", {"prompt": "instrumental"}, nodes)


def test_accepts_v3_combo_metadata_and_randomizes_only_requested_seed(nodes, monkeypatch):
    nodes["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"] = [
        "COMBO", {"options": ["yue2_3b_int8_convrot.safetensors"]}]
    monkeypatch.setattr(music.secrets, "randbelow", lambda upper: upper - 1)
    graph = music.build_prompt("music-yue2", {"prompt": "instrumental", "seed": -1}, nodes)
    assert graph["4"]["inputs"]["seed"] == 2**53 - 1
    graph = music.build_prompt("music-yue2", {"prompt": "instrumental", "seed": 0}, nodes)
    assert graph["4"]["inputs"]["seed"] == 0


@pytest.mark.parametrize("info", [None, {}, [], False])
def test_unavailable_catalogue_is_not_ready(info):
    with pytest.raises(ValueError):
        music.build_prompt("music-yue2", {"prompt": "instrumental"}, info)


def test_unknown_feature_and_non_object_settings_rejected(nodes):
    with pytest.raises(ValueError):
        music.build_prompt("other", {"prompt": "instrumental"}, nodes)
    with pytest.raises(ValueError):
        music.build_prompt("music-yue2", [], nodes)


@pytest.mark.parametrize("malformed", [[], None, {"required": []}, {"optional": False}])
def test_malformed_loader_catalogue_refuses_cleanly(nodes, malformed):
    nodes["CheckpointLoaderSimple"]["input"] = malformed
    with pytest.raises(ValueError, match="尚未就緒"):
        music.build_prompt("music-yue2", {"prompt": "instrumental"}, nodes)
