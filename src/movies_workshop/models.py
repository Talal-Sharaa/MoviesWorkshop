from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Mode(str, Enum):
    FULL = "full"
    BURN = "burn"
    COMPRESS = "compress"


class Engine(str, Enum):
    CPU = "cpu"
    GPU = "gpu"


class Codec(str, Enum):
    H264 = "h264"
    HEVC = "hevc"


@dataclass(frozen=True)
class MediaInfo:
    width: int
    height: int
    duration: float
    audio_codec: str | None = None
    audio_channels: int | None = None

    @property
    def has_audio(self) -> bool:
        return self.audio_codec is not None


@dataclass
class SubtitleStyle:
    font_name: str = "Arial"
    font_size: int = 52
    margin_v: int = 60
    margin_h: int = 60
    outline: float = 2.0
    shadow: float = 2.0
    alignment: int = 2
    border_style: int = 1
    primary_color: str = "&H00FFFFFF"
    outline_color: str = "&H00000000"
    back_color: str = "&H80000000"
    bold: int = 0
    italic: int = 0

    def force_style(self, width: int, height: int) -> str:
        values = {
            "FontName": self.font_name,
            "FontSize": self.font_size,
            "PrimaryColour": self.primary_color,
            "OutlineColour": self.outline_color,
            "BackColour": self.back_color,
            "Bold": self.bold,
            "Italic": self.italic,
            "BorderStyle": self.border_style,
            "Outline": self.outline,
            "Shadow": self.shadow,
            "Alignment": self.alignment,
            "MarginL": self.margin_h,
            "MarginR": self.margin_h,
            "MarginV": self.margin_v,
            "PlayResX": width,
            "PlayResY": height,
        }
        return ",".join(f"{key}={value}" for key, value in values.items())


@dataclass
class JobConfig:
    mode: Mode
    video: Path
    output: Path
    media: MediaInfo
    engine: Engine
    codec: Codec
    subtitle: Path | None = None
    subtitle_style: SubtitleStyle | None = None
    custom_fonts_dir: Path | None = None
    subtitle_filter: str | None = None
    target_gb: float | None = None
    target_bytes: int | None = None
    video_kbps: int | None = None
    audio_kbps: int = 0
    copy_audio: bool = False
    quality: int | None = None
    preset: str | None = None
    extra: dict[str, str] = field(default_factory=dict)
