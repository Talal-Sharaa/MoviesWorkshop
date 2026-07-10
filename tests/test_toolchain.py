import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from movies_workshop.toolchain import Toolchain


def test_probe_uses_stream_duration_fallback_and_rotation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tools = Toolchain(Path("ffmpeg"), Path("ffprobe"))
    payload = {
        "streams": [
            {
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
                "duration": "90.5",
                "side_data_list": [{"rotation": -90}],
            },
            {"codec_type": "audio", "codec_name": "aac", "channels": 2},
        ],
        "format": {},
    }
    monkeypatch.setattr(
        tools,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(stdout=json.dumps(payload)),
    )

    media = tools.probe(Path("portrait.mp4"))

    assert (media.width, media.height) == (1080, 1920)
    assert media.duration == 90.5
    assert media.audio_codec == "aac"
    assert media.audio_channels == 2
