"""Execution is opt-in. Missing, stale or unsafe evidence must never grant readiness."""
import hashlib
import json
from pathlib import Path
import sys


from webui import runtime_evidence as evidence
from scripts import activate_ltx25 as ltx


def test_evidence_is_private_and_version_bound(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    binding = {"endpoint": "http://127.0.0.1:18234", "version": "1", "digest": "example"}
    assert not evidence.verified("ollama", binding)
    evidence.record("ollama", binding)
    assert evidence.verified("ollama", binding)
    for key in binding:
        assert not evidence.verified("ollama", {**binding, key: "changed"})
    receipt = evidence.location("ollama")
    receipt.chmod(0o644)
    assert not evidence.verified("ollama", binding)
    receipt.chmod(0o600)
    receipt.write_bytes(b"{")
    assert not evidence.verified("ollama", binding)


def test_ltx_requires_consent_and_exact_input_files(tmp_path, monkeypatch):
    weights = tmp_path / "models/vae"
    weights.mkdir(parents=True)
    asset = weights / "test.safetensors"
    asset.write_bytes(b"fixture")
    graph = json.dumps({"nodes": [{"properties": {"models": [
        {"directory": "vae", "name": asset.name}]}}], "definitions": {"subgraphs": []}}).encode()
    name = "video_ltx2_5_t2v.json"
    (tmp_path / name).write_bytes(graph)
    monkeypatch.setattr(ltx, "PINS", {"t2v": hashlib.sha256(graph).hexdigest()})
    receipt = tmp_path / "approval"
    monkeypatch.setattr(sys, "argv", ["ltx", "--comfy", str(tmp_path), "--templates", str(tmp_path),
                                     "--receipt", str(receipt), "--enable"])
    dest = tmp_path / "user/default/workflows/LTX-2.5" / name
    assert ltx.main() == 2
    data = {"owner_accepted_ltx_2_5": False, "sha256": {"vae/" + asset.name: hashlib.sha256(b"fixture").hexdigest()}}
    receipt.write_text(json.dumps(data))
    receipt.chmod(0o600)
    assert ltx.main() == 2
    data["owner_accepted_ltx_2_5"] = True
    receipt.write_text(json.dumps(data))
    asset.write_bytes(b"drift")
    assert ltx.main() == 2 and not dest.exists()
    asset.write_bytes(b"fixture")
    assert ltx.main() == 0 and dest.read_bytes() == graph
    assert ltx.main() == 2  # never replace an existing project
