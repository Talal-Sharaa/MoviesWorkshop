from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .errors import EncodingError
from .models import Codec, Engine, JobConfig
from .toolchain import Toolchain


@dataclass(frozen=True)
class BitrateBudget:
    target_bytes: int
    video_kbps: int
    budgeted_gb: float


def calculate_video_bitrate(
    target_gb: float,
    duration: float,
    audio_kbps: int,
    engine: Engine,
) -> BitrateBudget:
    if target_gb <= 0 or duration <= 0 or audio_kbps < 0:
        raise ValueError("Target size, duration, and audio bitrate must be valid positive values.")
    safety = 0.965 if engine is Engine.CPU else 0.92
    target_bytes = round(target_gb * 1_000_000_000)
    total_bps = (target_bytes * 8 * safety) / duration
    video_kbps = int((total_bps / 1000) - audio_kbps - 16)
    if video_kbps < 200:
        raise ValueError(
            "The target is too small for this duration and audio bitrate. "
            "Increase the target or lower the audio bitrate."
        )
    budgeted_gb = ((video_kbps + audio_kbps + 16) * 1000 * duration / 8) / 1_000_000_000
    return BitrateBudget(target_bytes, video_kbps, budgeted_gb)


def common_output_args(codec: Codec) -> list[str]:
    args = [
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-map_metadata",
        "0",
        "-map_chapters",
        "0",
    ]
    if codec is Codec.HEVC:
        args.extend(["-tag:v", "hvc1"])
    return args


def audio_args(job: JobConfig) -> list[str]:
    if not job.media.has_audio:
        return []
    if job.copy_audio:
        return ["-c:a", "copy"]
    return ["-c:a", "aac", "-b:a", f"{job.audio_kbps}k"]


def map_args(job: JobConfig, *, audio: bool = True) -> list[str]:
    args = ["-map", "0:v:0"]
    if audio and job.media.has_audio:
        args.extend(["-map", "0:a:0?"])
    return args


def filter_args(job: JobConfig) -> list[str]:
    return ["-vf", job.subtitle_filter] if job.subtitle_filter else []


class Encoder:
    def __init__(self, toolchain: Toolchain) -> None:
        self.tools = toolchain

    def preview(
        self,
        job: JobConfig,
        start_seconds: float,
        output: Path,
        work_dir: Path,
    ) -> None:
        if not job.subtitle_filter:
            raise EncodingError("A subtitle filter is required for a subtitle preview.")
        preview_filter = (
            f"setpts=PTS-STARTPTS+{start_seconds:.3f}/TB,{job.subtitle_filter},setpts=PTS-STARTPTS"
        )
        command: list[str | Path] = [
            self.tools.ffmpeg,
            "-y",
            "-ss",
            f"{start_seconds:.3f}",
            "-i",
            job.video,
            "-t",
            "60",
            "-vf",
            preview_filter,
            *map_args(job),
        ]
        command.extend(self._quality_video_args(job, preview=True))
        if job.media.has_audio:
            command.extend(["-c:a", "aac", "-b:a", "192k"])
        command.extend(common_output_args(job.codec))
        command.append(output)
        self.tools.run(command, cwd=work_dir)

    def burn_only(self, job: JobConfig, work_dir: Path) -> None:
        command: list[str | Path] = [self.tools.ffmpeg, "-y", "-i", job.video]
        command.extend(filter_args(job))
        command.extend(map_args(job))
        command.extend(self._quality_video_args(job))
        command.extend(audio_args(job))
        command.extend(common_output_args(job.codec))
        command.append(job.output)
        self.tools.run(command, cwd=work_dir)

    def cpu_target(self, job: JobConfig, work_dir: Path) -> None:
        if job.video_kbps is None:
            raise EncodingError("The target video bitrate was not calculated.")
        if job.codec is Codec.H264:
            self._cpu_h264_target(job, work_dir)
        else:
            self._cpu_hevc_target(job, work_dir)

    def _cpu_h264_target(self, job: JobConfig, work_dir: Path) -> None:
        base: list[str | Path] = [self.tools.ffmpeg, "-y", "-i", job.video]
        base.extend(filter_args(job))
        passlog = "x264-pass"
        first = [
            *base,
            *map_args(job, audio=False),
            "-c:v",
            "libx264",
            "-preset",
            job.preset or "slow",
            "-b:v",
            f"{job.video_kbps}k",
            "-pass",
            "1",
            "-passlogfile",
            passlog,
            "-pix_fmt",
            "yuv420p",
            "-an",
            "-f",
            "null",
            os.devnull,
        ]
        second = [
            *base,
            *map_args(job),
            "-c:v",
            "libx264",
            "-preset",
            job.preset or "slow",
            "-b:v",
            f"{job.video_kbps}k",
            "-pass",
            "2",
            "-passlogfile",
            passlog,
            *audio_args(job),
            *common_output_args(job.codec),
            job.output,
        ]
        self.tools.run(first, cwd=work_dir)
        self.tools.run(second, cwd=work_dir)

    def _cpu_hevc_target(self, job: JobConfig, work_dir: Path) -> None:
        base: list[str | Path] = [self.tools.ffmpeg, "-y", "-i", job.video]
        base.extend(filter_args(job))
        params_first = "pass=1:stats=x265-pass.log"
        params_second = "pass=2:stats=x265-pass.log"
        first = [
            *base,
            *map_args(job, audio=False),
            "-c:v",
            "libx265",
            "-preset",
            job.preset or "slow",
            "-b:v",
            f"{job.video_kbps}k",
            "-x265-params",
            params_first,
            "-pix_fmt",
            "yuv420p",
            "-an",
            "-f",
            "null",
            os.devnull,
        ]
        second = [
            *base,
            *map_args(job),
            "-c:v",
            "libx265",
            "-preset",
            job.preset or "slow",
            "-b:v",
            f"{job.video_kbps}k",
            "-x265-params",
            params_second,
            *audio_args(job),
            *common_output_args(job.codec),
            job.output,
        ]
        self.tools.run(first, cwd=work_dir)
        self.tools.run(second, cwd=work_dir)

    def gpu_target(self, job: JobConfig, work_dir: Path) -> None:
        if job.video_kbps is None:
            raise EncodingError("The target video bitrate was not calculated.")
        encoder = "h264_nvenc" if job.codec is Codec.H264 else "hevc_nvenc"
        command: list[str | Path] = [self.tools.ffmpeg, "-y", "-i", job.video]
        command.extend(filter_args(job))
        command.extend(map_args(job))
        command.extend(
            [
                "-c:v",
                encoder,
                "-preset",
                job.preset or "p7",
                "-tune",
                "hq",
                "-rc",
                "vbr",
            ]
        )
        if "-multipass" in self.tools.encoder_help(encoder):
            command.extend(["-multipass", "fullres"])
        command.extend(
            [
                "-b:v",
                f"{job.video_kbps}k",
                "-maxrate",
                f"{job.video_kbps}k",
                "-bufsize",
                f"{job.video_kbps * 2}k",
                "-spatial-aq",
                "1",
                "-temporal-aq",
                "1",
            ]
        )
        command.extend(audio_args(job))
        command.extend(common_output_args(job.codec))
        command.append(job.output)
        self.tools.run(command, cwd=work_dir)

    def _quality_video_args(self, job: JobConfig, *, preview: bool = False) -> list[str]:
        if job.engine is Engine.CPU:
            if job.codec is Codec.H264:
                return [
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast" if preview else (job.preset or "slow"),
                    "-crf",
                    str(18 if preview else (job.quality if job.quality is not None else 18)),
                ]
            return [
                "-c:v",
                "libx265",
                "-preset",
                "fast" if preview else (job.preset or "slow"),
                "-crf",
                str(20 if preview else (job.quality if job.quality is not None else 20)),
            ]

        encoder = "h264_nvenc" if job.codec is Codec.H264 else "hevc_nvenc"
        default_quality = 19 if job.codec is Codec.H264 else 21
        return [
            "-c:v",
            encoder,
            "-preset",
            "p5" if preview else (job.preset or "p7"),
            "-tune",
            "hq",
            "-rc",
            "vbr",
            "-cq",
            str(
                default_quality
                if preview
                else (job.quality if job.quality is not None else default_quality)
            ),
            "-b:v",
            "0",
            "-spatial-aq",
            "1",
            "-temporal-aq",
            "1",
        ]
