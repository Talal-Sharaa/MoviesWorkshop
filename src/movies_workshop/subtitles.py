from __future__ import annotations

import re
import shutil
from pathlib import Path

from .models import SubtitleStyle

ARABIC_RE = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
SUPPORTED_SUBTITLE_EXTENSIONS = {".srt", ".ass", ".ssa", ".vtt"}
FONT_EXTENSIONS = {".ttf", ".otf", ".ttc", ".woff", ".woff2"}


def read_subtitle_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "cp1256", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def detect_subtitle_script(path: Path) -> str:
    return "arabic" if ARABIC_RE.search(read_subtitle_text(path)) else "latin"


def style_suggestions(width: int, height: int, script: str) -> tuple[int, int, int]:
    ratio = 0.057 if script == "arabic" else 0.050
    font_size = min(200, max(8, int(height * ratio + 0.5)))
    margin_v = min(500, max(0, int(height * 0.055 + 0.5)))
    margin_h = min(500, max(0, int(width * 0.03125 + 0.5)))
    return font_size, margin_v, margin_h


def rgb_to_ass(value: str) -> str:
    rgb = value.removeprefix("#").upper()
    if not re.fullmatch(r"[0-9A-F]{6}", rgb):
        raise ValueError("Expected a six-digit RGB colour.")
    return f"&H00{rgb[4:6]}{rgb[2:4]}{rgb[0:2]}"


def escape_filter_path(path: Path) -> str:
    value = path.resolve().as_posix()
    for source, replacement in (
        ("\\", "/"),
        (":", r"\:"),
        ("'", r"\'"),
        ("[", r"\["),
        ("]", r"\]"),
        (",", r"\,"),
        (";", r"\;"),
    ):
        value = value.replace(source, replacement)
    return value


def prepare_subtitle_filter(
    subtitle: Path,
    style: SubtitleStyle,
    width: int,
    height: int,
    work_dir: Path,
    fonts_dir: Path | None = None,
) -> str:
    extension = subtitle.suffix.lower() or ".txt"
    safe_subtitle = work_dir / f"subtitle{extension}"
    shutil.copy2(subtitle, safe_subtitle)

    fonts_part = ""
    if fonts_dir is not None:
        safe_fonts = work_dir / "fonts"
        safe_fonts.mkdir(exist_ok=True)
        copied = 0
        for candidate in fonts_dir.iterdir():
            if candidate.is_file() and candidate.suffix.lower() in FONT_EXTENSIONS:
                shutil.copy2(candidate, safe_fonts / candidate.name)
                copied += 1
        if copied:
            fonts_part = f":fontsdir='{escape_filter_path(safe_fonts)}'"

    return (
        f"subtitles=filename='{escape_filter_path(safe_subtitle)}'"
        f":original_size={width}x{height}{fonts_part}"
        f":force_style='{style.force_style(width, height)}'"
    )
