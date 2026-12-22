"""Resource ownership during scene metadata database initialization."""
import sqlite3
from unittest.mock import Mock, patch

import pytest


@pytest.mark.parametrize("failure", ["connect", "page_size", "max_pages", "sidecars", "interrupt"])
def test_scene_metadata_setup_closes_only_owned_handles(monkeypatch, failure):
    monkeypatch.syspath_prepend("webui")
    from novel_scene_art.platform_store import PlatformSceneArtStore, StoreConfigurationError

    store = Mock()
    store._capacity.metadata_page_size_bytes = 4096
    store._capacity.metadata_max_page_count = 100
    connection = Mock()
    connection.execute.return_value.fetchone.side_effect = [
        (512 if failure == "page_size" else 4096,),
        (99 if failure == "max_pages" else 100,),
    ]
    store._harden_sidecars.side_effect = KeyboardInterrupt if failure == "interrupt" else OSError
    with patch.object(sqlite3, "connect", return_value=connection) as connect:
        if failure == "connect":
            connect.side_effect = sqlite3.OperationalError
        with pytest.raises(KeyboardInterrupt if failure == "interrupt" else StoreConfigurationError):
            PlatformSceneArtStore._connect(store)
    if failure == "connect":
        connection.close.assert_not_called()
    else:
        connection.close.assert_called_once_with()
