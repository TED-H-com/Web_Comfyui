"""Local media filenames and bounded subtitle parsing."""
import pytest

from webui.production_studio.model import StudioError, parse_subtitles
from webui.production_studio.store import Store


def test_subtitle_tags_preserve_unmatched_final_delimiter():
    tail = "<" * 100_000
    cues = parse_subtitles("00:00:00,000 --> 00:00:01,000\n<i>Hello</i> " + tail)
    assert cues == [{"start": 0, "end": 1, "text": "Hello " + tail}]


def test_stored_asset_uses_only_fixed_basenames(tmp_path):
    store = Store(tmp_path)
    with pytest.raises(StudioError):
        store.add_asset("owner", "invalid\r\nname.mp4", b"media")
    assert store.asset_path({"id": "a" * 32, "suffix": ".mp4"}).name == "source.mp4"
    with pytest.raises(KeyError):
        store.asset_path({"id": "a" * 32, "suffix": ".unknown"})
