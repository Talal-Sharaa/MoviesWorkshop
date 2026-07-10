from movies_workshop.models import SubtitleStyle


def test_force_style_contains_explicit_play_resolution() -> None:
    result = SubtitleStyle(font_name="Arial", font_size=62).force_style(1920, 1080)

    assert "FontName=Arial" in result
    assert "FontSize=62" in result
    assert "PlayResX=1920" in result
    assert "PlayResY=1080" in result
    assert "MarginL=60" in result
