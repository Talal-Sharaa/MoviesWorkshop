from pathlib import Path

import pytest

from movies_workshop.models import SubtitleStyle
from movies_workshop.subtitles import (
    detect_subtitle_script,
    escape_filter_path,
    prepare_subtitle_filter,
    rgb_to_ass,
    style_suggestions,
)


def test_detects_arabic_text(tmp_path: Path) -> None:
    subtitle = tmp_path / "arabic.srt"
    subtitle.write_text("1\n00:00:01,000 --> 00:00:03,000\nمرحباً بالعالم\n", encoding="utf-8")

    assert detect_subtitle_script(subtitle) == "arabic"


def test_detects_latin_text(tmp_path: Path) -> None:
    subtitle = tmp_path / "english.srt"
    subtitle.write_text("1\n00:00:01,000 --> 00:00:03,000\nHello world\n", encoding="utf-8")

    assert detect_subtitle_script(subtitle) == "latin"


def test_style_suggestions_scale_with_frame_and_script() -> None:
    latin = style_suggestions(1920, 1080, "latin")
    arabic = style_suggestions(1920, 1080, "arabic")

    assert latin == (54, 59, 60)
    assert arabic == (62, 59, 60)
    assert arabic[0] > latin[0]


def test_style_suggestions_are_clamped() -> None:
    assert style_suggestions(10, 10, "latin") == (8, 1, 0)
    assert style_suggestions(100_000, 100_000, "arabic") == (200, 500, 500)


def test_style_suggestions_use_half_up_rounding_like_the_original_script() -> None:
    assert style_suggestions(100, 170, "latin")[0] == 9


def test_rgb_to_ass_converts_channel_order() -> None:
    assert rgb_to_ass("#112233") == "&H00332211"
    assert rgb_to_ass("FFFFFF") == "&H00FFFFFF"


def test_rgb_to_ass_rejects_invalid_value() -> None:
    with pytest.raises(ValueError):
        rgb_to_ass("white")


def test_escape_filter_path_handles_ffmpeg_delimiters(tmp_path: Path) -> None:
    escaped = escape_filter_path(tmp_path / "C:file's,[subtitle].srt")

    assert r"\:" in escaped
    assert r"\'" in escaped
    assert r"\," in escaped
    assert r"\[" in escaped


def test_prepares_safe_subtitle_and_custom_fonts(tmp_path: Path) -> None:
    source = tmp_path / "input subtitle.srt"
    source.write_text("hello", encoding="utf-8")
    fonts = tmp_path / "font source"
    fonts.mkdir()
    (fonts / "Movie Font.ttf").write_bytes(b"font")
    (fonts / "ignore.txt").write_text("not a font", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()

    result = prepare_subtitle_filter(
        source,
        SubtitleStyle(),
        1920,
        1080,
        work,
        fonts,
    )

    assert (work / "subtitle.srt").read_text(encoding="utf-8") == "hello"
    assert (work / "fonts" / "Movie Font.ttf").is_file()
    assert not (work / "fonts" / "ignore.txt").exists()
    assert "original_size=1920x1080" in result
    assert "fontsdir=" in result
    assert "PlayResX=1920" in result
