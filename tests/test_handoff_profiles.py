"""Planner input validation applies before lookup of any profile attributes."""
from unittest.mock import Mock

import pytest


def test_asset_handoff_validates_generator_before_reading_profile_keys(monkeypatch):
    monkeypatch.syspath_prepend("webui")
    from provider_fabric.asset_handoff import REQUEST_VERSION, prepare_asset_handoff
    from provider_fabric.store import ProviderFabricStore

    store = Mock(spec=ProviderFabricStore)
    store.get_owned_remote_asset.return_value = {
        "versions": [{"version_id": "asset-version", "source_available": True}],
        "media_kind": "image", "visual_class": "anime", "character_ids": []}
    body = {"schema_version": REQUEST_VERSION, "asset_version_id": "asset-version"}
    with pytest.raises(TypeError, match="VariantProfile"):
        prepare_asset_handoff(store, "owner", "asset", body, iter([object()]))
    result = prepare_asset_handoff(store, "owner", "asset", body, iter(()))
    assert not result["candidates"] and not result["authority"]["provider_submission_authorized"]
