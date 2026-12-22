"""Copy protocol for job graphs and public character snapshots."""
from enum import Enum, IntEnum
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webui"))
import server


class Mode(IntEnum):
    TEST = 1


Unsupported = Enum("Unsupported", {"DATA": {"nested": [1]}})


def test_json_graph_preserves_the_encoder_contract():
    source = {"rows": [{"id":Mode.TEST, "values":(True, None, [])}], float("inf"):"nonfinite"}
    expected = json.loads(json.dumps(source))
    copy = server._json_copy(source, strict=True)
    assert copy == expected and type(copy["rows"][0]["id"]) is int
    copy["rows"][0]["values"][-1].append("changed")
    assert source["rows"][0]["values"][-1] == []
    assert server._json_copy(Unsupported.DATA) is None
    with pytest.raises(TypeError):
        server._json_copy(Unsupported.DATA, strict=True)
    cyclic = {}
    cyclic["self"] = cyclic
    with pytest.raises(ValueError):
        server._json_copy(cyclic, strict=True)
