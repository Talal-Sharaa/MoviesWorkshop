from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from .console import Console
from .dependencies import (
    choose_install_recipe,
    discover_binary,
    refresh_windows_path,
    run_install_recipe,
)
from .errors import DependencyError, EncodingError, MediaProbeError
from .models import MediaInfo


class Toolchain:
    def __init__(self, ffmpeg: Path, ffprobe: Path) -> None:
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe
        self._encoders: str | None = None
        self._filters: str | None = None

    @classmethod
    def discover(cls) -> Toolchain | None:
        ffmpeg = discover_binary("ffmpeg", os.environ.get("MOVIES_WORKSHOP_FFMPEG"))
        ffprobe = discover_binary("ffprobe", os.environ.get("MOVIES_WORKSHOP_FFPROBE"))
        if ffmpeg and not ffprobe:
            sibling = ffmpeg.with_name("ffprobe.exe" if os.name == "nt" else "ffprobe")
            ffprobe = sibling if sibling.is_file() else None
        return cls(ffmpeg, ffprobe) if ffmpeg and ffprobe else None

    @classmethod
    def ensure(
        cls,
        console: Console,
        *,
        install: bool = False,
        auto_offer: bool = True,
    ) -> Toolchain:
        toolchain = cls.discover()
        if toolchain:
            toolchain.validate(require_subtitles=False)
            return toolchain

        recipe = choose_install_recipe()
        if recipe is None:
            raise DependencyError(
                "FFmpeg and FFprobe were not found, and no supported package manager was detected. "
                "See docs/DEPENDENCIES.md for manual installation instructions."
            )
        approved = install or (
            auto_offer
            and console.yes_no(
                f"FFmpeg/FFprobe are missing. Install them automatically with {recipe.manager}?",
                True,
            )
        )
        if not approved:
            raise DependencyError("FFmpeg installation was declined.")
        try:
            run_install_recipe(recipe, console)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise DependencyError(
                f"Automatic FFmpeg installation with {recipe.manager} failed. "
                "See docs/DEPENDENCIES.md for recovery steps."
            ) from exc
        refresh_windows_path()
        toolchain = cls.discover()
        if not toolchain:
            raise DependencyError(
                "FFmpeg was installed but is not visible in this terminal. "
                "Open a new terminal and run "
                "`movies-workshop doctor`."
            )
        toolchain.validate(require_subtitles=False)
        return toolchain

    def run(
        self,
        command: Sequence[str | Path],
        *,
        capture: bool = False,
        cwd: Path | None = None,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        args = [str(item) for item in command]
        try:
            return subprocess.run(
                args,
                cwd=cwd,
                check=check,
                text=True,
                capture_output=capture,
            )
        except FileNotFoundError as exc:
            raise DependencyError(f"Executable not found: {args[0]}") from exc
        except subprocess.CalledProcessError as exc:
            detail = (exc.stderr or "").strip()
            suffix = f"\n{detail[-2000:]}" if detail else ""
            raise EncodingError(f"Command failed with exit code {exc.returncode}.{suffix}") from exc

    def validate(self, *, require_subtitles: bool = True) -> None:
        version = self.run([self.ffmpeg, "-hide_banner", "-version"], capture=True)
        if version.returncode != 0:
            raise DependencyError("FFmpeg is installed but cannot run.")
        if require_subtitles and not self.has_filter("subtitles"):
            raise DependencyError(
                "This FFmpeg build does not include the subtitles filter (libass). "
                "Install a full build."
            )

    def has_filter(self, name: str) -> bool:
        if self._filters is None:
            self._filters = self.run([self.ffmpeg, "-hide_banner", "-filters"], capture=True).stdout
        return any(line.split() and name in line.split() for line in self._filters.splitlines())

    def has_encoder(self, name: str) -> bool:
        if self._encoders is None:
            self._encoders = self.run(
                [self.ffmpeg, "-hide_banner", "-encoders"], capture=True
            ).stdout
        return any(name in line.split() for line in self._encoders.splitlines())

    def encoder_help(self, name: str) -> str:
        result = self.run(
            [self.ffmpeg, "-hide_banner", "-h", f"encoder={name}"],
            capture=True,
            check=False,
        )
        return result.stdout + result.stderr

    def probe(self, video: Path) -> MediaInfo:
        result = self.run(
            [
                self.ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,channels,width,height,duration:"
                "stream_side_data=rotation:format=duration",
                "-of",
                "json",
                video,
            ],
            capture=True,
        )
        try:
            data = json.loads(result.stdout)
            video_stream = next(s for s in data["streams"] if s.get("codec_type") == "video")
            audio_stream = next(
                (s for s in data["streams"] if s.get("codec_type") == "audio"), None
            )
            duration_value = data.get("format", {}).get("duration") or video_stream.get("duration")
            duration = float(duration_value)
            width = int(video_stream["width"])
            height = int(video_stream["height"])
            rotations = [
                side_data.get("rotation") for side_data in video_stream.get("side_data_list", [])
            ]
            if any(
                abs(float(rotation)) in {90, 270} for rotation in rotations if rotation is not None
            ):
                width, height = height, width
        except (KeyError, StopIteration, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise MediaProbeError("Could not read video dimensions or duration.") from exc
        if width <= 0 or height <= 0 or duration <= 0:
            raise MediaProbeError("The input reports invalid dimensions or duration.")
        return MediaInfo(
            width=width,
            height=height,
            duration=duration,
            audio_codec=audio_stream.get("codec_name") if audio_stream else None,
            audio_channels=int(audio_stream["channels"])
            if audio_stream and audio_stream.get("channels")
            else None,
        )

    def validate_output(self, output: Path) -> None:
        result = self.run(
            [
                self.ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "json",
                output,
            ],
            capture=True,
        )
        try:
            streams = json.loads(result.stdout)["streams"]
        except (KeyError, json.JSONDecodeError) as exc:
            raise EncodingError("The output exists but FFprobe cannot read it.") from exc
        if not any(stream.get("codec_type") == "video" for stream in streams):
            raise EncodingError("The output does not contain a readable video stream.")


def nvidia_available() -> bool:
    executable = shutil.which("nvidia-smi")
    if not executable:
        return False
    result = subprocess.run([executable, "-L"], capture_output=True, text=True, check=False)
    return result.returncode == 0 and "GPU" in result.stdout
