"""The release guide reads registry literals without executing project code."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from app_guide_catalog import StaticSource


def test_local_annotations_are_not_evaluated(tmp_path):
    path = tmp_path / "registry.py"
    path.write_text("def features():\n    items: unavailable() = [1]\n    return items\n")
    assert StaticSource(path, functions=("features",)).call("features") == [1]
    for statement in ("items: list", "items: list = unavailable()"):
        path.write_text(f"def features():\n    {statement}\n    return items\n")
        with pytest.raises(ValueError):
            StaticSource(path, functions=("features",)).call("features")
