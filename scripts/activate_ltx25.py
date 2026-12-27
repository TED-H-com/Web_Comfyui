"""Verify and install the three reviewed local LTX graphs, never download weights."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile

PINS = {
    "t2v": "0040f7d44a57bbaaddff78a2fbe6a9bc9631897f034f8c0fa179f94a4c8e6b84",
    "i2v": "0a88024394467250013ce611ee46d01cc7e73078a0899e4c80709080c5101f71",
    "flf2v": "c5acb1c4fd153e804bd06d74b7e22a479442339d43605c12bc102b245c344aa0",
}


def inventory(templates: Path) -> tuple[dict[str, bytes], set[str]]:
    graphs, weights = {}, set()
    for kind, expected in PINS.items():
        name = f"video_ltx2_5_{kind}.json"
        data = (templates / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("template_revision_mismatch")
        graphs[name] = data
        graph = json.loads(data)
        for group in [graph, *graph["definitions"]["subgraphs"]]:
            for node in group["nodes"]:
                for entry in node.get("properties", {}).get("models", []):
                    weights.add(entry["directory"] + "/" + entry["name"])
    if not weights or any(Path(item).is_absolute() or ".." in Path(item).parts for item in weights):
        raise ValueError("invalid_inventory")
    return graphs, weights


def authorize(receipt: Path, models: Path, weights: set[str]) -> None:
    info = receipt.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077
            or info.st_nlink != 1 or info.st_size > 65536):
        raise ValueError("unsafe_owner_receipt")
    record = json.loads(receipt.read_bytes())
    if not isinstance(record, dict) or record.get("owner_accepted_ltx_2_5") is not True:
        raise ValueError("authorization_required")
    pins = record.get("sha256")
    if not isinstance(pins, dict) or set(pins) != weights:
        raise ValueError("incomplete_weight_pins")
    for item in sorted(weights):
        source = models / item
        if not source.is_file() or source.stat().st_size == 0:
            raise ValueError("missing_weights")
        with source.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != pins[item]:
                raise ValueError("weight_mismatch")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comfy", type=Path, default=Path.home() / "comfyui")
    parser.add_argument("--templates", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--enable", action="store_true")
    args = parser.parse_args()
    home = args.comfy
    try:
        candidates = list(home.glob(".venv/lib/python*/site-packages/comfyui_workflow_templates_json/templates"))
        if not args.templates and len(candidates) != 1:
            raise ValueError("specify_templates")
        graphs, weights = inventory(args.templates or candidates[0])
        if not args.receipt:
            print(json.dumps({"owner_accepted_ltx_2_5": False, "sha256": dict.fromkeys(sorted(weights), "")}, indent=2))
            return 2
        authorize(args.receipt, home / "models", weights)
        if args.enable:
            root = home / "user/default/workflows"
            root.mkdir(parents=True, exist_ok=True)
            dest = root / "LTX-2.5"
            if dest.is_symlink() or dest.exists():
                raise ValueError("destination_exists")
            staging = Path(tempfile.mkdtemp(dir=root, prefix=".ltx-"))
            try:
                for name, data in graphs.items():
                    (staging / name).write_bytes(data)
                staging.rename(dest)
            finally:
                if staging.exists():
                    shutil.rmtree(staging)
        print("Installed local graphs" if args.enable else "Files verified", "· execution unverified")
        return 0
    except (ValueError, OSError, KeyError, TypeError) as error:
        print("Disabled:", str(error) if type(error) is ValueError else "check local installation and receipt")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
