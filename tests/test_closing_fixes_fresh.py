"""Explicit readiness reads bypass the shared node catalogue."""
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

import server
from compute_routing import ComputeRoutingError
from compute_web import ComputeWeb


def test_explicit_features_refreshes_while_implicit_reads_share_cache(monkeypatch):
    monkeypatch.setattr(server, "_OBJECT_INFO_CACHE", None)
    monkeypatch.setattr(server, "_OBJECT_INFO_EXPIRES", 0)
    monkeypatch.setattr(server, "_OBJECT_INFO_FLIGHT", None)
    monkeypatch.setattr(server, "FEATURES", [{"id": "image", "studio": "image", "title": "Image",
        "builder": "image", "requiredNodes": ["SyntheticNode"]}])
    fetch = Mock(side_effect=[{"OtherNode": {}}, {"SyntheticNode": {}}, {"OtherNode": {}}])
    monkeypatch.setattr(server, "request_json", fetch)
    assert not server.feature_status()[0]["ready"]
    assert not server.feature_status()[0]["ready"]
    assert fetch.call_args_list == [call("/object_info")]

    h = object.__new__(server.Handler)
    h.send_json = Mock()
    for ready in (True, False):
        h.api_features()
        assert h.send_json.call_args.args[0]["features"][0]["ready"] is ready
    assert fetch.call_args_list == [call("/object_info")] * 3


@pytest.fixture
def web():
    web = object.__new__(ComputeWeb)
    web.owner = "owner"
    web.s = Mock()
    web.router = web.s.router
    web.router.preview.return_value = {}
    web.colab = SimpleNamespace(snapshot=lambda owner: {"accounts": []})
    web._colab_plan = Mock(side_effect=ValueError)
    web._autoip_inputs = Mock(side_effect=ValueError)
    return web


@pytest.mark.parametrize("options", [{"refresh": True}, {"refresh": False}, {}])
def test_preview_refresh_precedes_routing_only_when_requested(web, options):
    request = {"featureId": "image"}
    web.preview({"request": request, "placement": "local", **options})
    expected = [call.invalidate_object_info_cache()] if options.get("refresh") else []
    assert web.s.mock_calls == expected + [call.router.preview("owner", request, "local", {})]


@pytest.mark.parametrize("value", ["yes", 1, None])
def test_preview_refuses_non_boolean_refresh(web, value):
    with pytest.raises(ComputeRoutingError, match="^請求只能指定自己的生成設定$"):
        web.preview({"placement": "local", "refresh": value})
    assert not web.s.mock_calls


def test_submit_refuses_refresh(web):
    with pytest.raises(ComputeRoutingError, match="^請求只能指定自己的生成設定$"):
        web.submit({"placement": "local", "refresh": True})
    assert not web.s.mock_calls
