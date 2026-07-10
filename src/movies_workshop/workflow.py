from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from .console import Console
from .encoding import Encoder, calculate_video_bitrate
from .errors import EncodingError, MoviesWorkshopError
from .models import Codec, Engine, JobConfig, Mode, SubtitleStyle
from .platform_utils import available_bytes, open_with_default_application
from .subtitles import (
    SUPPORTED_SUBTITLE_EXTENSIONS,
    detect_subtitle_script,
    prepare_subtitle_filter,
    rgb_to_ass,
    style_suggestions,
)
from .toolchain import Toolchain, nvidia_available


@dataclass
class RunOptions:
    mode: str | None = None
    video: Path | None = None
    subtitle: Path | None = None
    target_gb: float | None = None
    engine: str = "auto"
    codec: str | None = None
    output: Path | None = None
    font_name: str | None = None
    font_size: int | None = None
    margin_v: int | None = None
    margin_h: int | None = None
    fonts_dir: Path | None = None
    preview: bool | None = None
    preview_start: str | None = None
    quality: int | None = None
    preset: str | None = None
    audio: str | None = None
    audio_bitrate: int | None = None
    assume_yes: bool = False
    dry_run: bool = False


def parse_timestamp(value: str) -> float:
    parts = value.strip().split(":")
    if not 1 <= len(parts) <= 3:
        raise ValueError("Invalid timestamp")
    if len(parts) > 1 and any(not part.isdigit() for part in parts[:-1]):
        raise ValueError("Invalid timestamp")
    try:
        numbers = [float(part) for part in parts]
    except ValueError as exc:
        raise ValueError("Invalid timestamp") from exc
    if any(number < 0 for number in numbers):
        raise ValueError("Invalid timestamp")
    if len(numbers) >= 2 and numbers[-1] >= 60:
        raise ValueError("Invalid timestamp")
    if len(numbers) == 3 and numbers[-2] >= 60:
        raise ValueError("Invalid timestamp")
    if len(numbers) == 1:
        return numbers[0]
    if len(numbers) == 2:
        return numbers[0] * 60 + numbers[1]
    return numbers[0] * 3600 + numbers[1] * 60 + numbers[2]


def format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"


class InteractiveWorkflow:
    def __init__(self, toolchain: Toolchain, console: Console, options: RunOptions) -> None:
        self.tools = toolchain
        self.console = console
        self.options = options
        self.encoder = Encoder(toolchain)
        self.preview_output: Path | None = None
        self.detected_script: str | None = None
        self.suggested_style: tuple[int, int, int] | None = None

    def run(self) -> Path:
        print("\nMoviesWorkshop 1.0.0")
        print("Subtitle burning, previews, and predictable target-size compression.")

        self._validate_options()
        mode = self._choose_mode()
        if mode in {Mode.FULL, Mode.BURN} and not self.tools.has_filter("subtitles"):
            raise MoviesWorkshopError(
                "This FFmpeg build does not include the subtitles filter (libass). "
                "Install a full build before using subtitle modes."
            )
        video = self._choose_video()
        media = self.tools.probe(video)
        self.console.info(
            f"Detected video: {media.width}x{media.height}, {media.duration:.1f}s, "
            f"audio {media.audio_codec or 'none'}"
        )

        subtitle: Path | None = None
        style: SubtitleStyle | None = None
        fonts_dir: Path | None = None
        if mode in {Mode.FULL, Mode.BURN}:
            subtitle = self._choose_subtitle()
            style, fonts_dir = self._collect_style(subtitle, media.width, media.height)

        engine = self._choose_engine(mode)
        codec = self._choose_codec(mode, engine)
        job = JobConfig(
            mode=mode,
            video=video,
            output=video.with_name(f"{video.stem}.output.mp4"),
            media=media,
            engine=engine,
            codec=codec,
            subtitle=subtitle,
            subtitle_style=style,
            custom_fonts_dir=fonts_dir,
        )

        with tempfile.TemporaryDirectory(prefix="movies-workshop-") as temporary:
            work_dir = Path(temporary)
            if subtitle and style:
                self._refresh_filter(job, work_dir)
                self._preview_and_adjust(job, work_dir)
                self._refresh_filter(job, work_dir)

            self._configure_audio(job)
            self._configure_rate_and_output(job)
            self._check_disk_space(job)
            self._print_summary(job)

            if self.options.dry_run:
                self.console.success("Dry run completed; no output was encoded.")
                return job.output
            if not self.console.yes_no("Start encoding?", True):
                raise MoviesWorkshopError("Cancelled.")

            self._encode(job, work_dir)
            self._verify_with_retries(job, work_dir)
            return job.output

    def _validate_options(self) -> None:
        ranges = (
            ("--font-size", self.options.font_size, 8, 200),
            ("--margin-v", self.options.margin_v, 0, 500),
            ("--margin-h", self.options.margin_h, 0, 500),
            ("--quality", self.options.quality, 0, 40),
            ("--audio-bitrate", self.options.audio_bitrate, 64, 640),
        )
        for label, value, minimum, maximum in ranges:
            if value is not None and not minimum <= value <= maximum:
                raise MoviesWorkshopError(f"{label} must be between {minimum} and {maximum}.")

    def _choose_mode(self) -> Mode:
        if self.options.mode:
            return Mode(self.options.mode)
        return self.console.choice(
            "Modes",
            [
                ("Full trip: burn subtitles + compress below 2.0 decimal GB", Mode.FULL),
                ("Burn subtitles only (quality-first)", Mode.BURN),
                ("Compress only below a decimal-GB target", Mode.COMPRESS),
            ],
        )

    def _choose_video(self) -> Path:
        if self.options.video:
            video = self.options.video.expanduser().resolve()
            if video.is_file():
                return video
            raise MoviesWorkshopError(f"Video file not found: {video}")
        if self.options.assume_yes:
            raise MoviesWorkshopError("--video is required when --yes is used.")
        return self.console.existing_file("Video path")

    def _choose_subtitle(self) -> Path:
        if self.options.subtitle:
            subtitle = self.options.subtitle.expanduser().resolve()
            if not subtitle.is_file():
                raise MoviesWorkshopError(f"Subtitle file not found: {subtitle}")
        elif self.options.assume_yes:
            raise MoviesWorkshopError("--subtitle is required for full or burn mode with --yes.")
        else:
            subtitle = self.console.existing_file("Subtitle path (SRT, ASS, SSA, or VTT)")
        if subtitle.suffix.lower() not in SUPPORTED_SUBTITLE_EXTENSIONS:
            self.console.warn(
                f"Unusual subtitle extension '{subtitle.suffix}'; FFmpeg will attempt detection."
            )
        return subtitle

    def _collect_style(
        self, subtitle: Path, width: int, height: int
    ) -> tuple[SubtitleStyle, Path | None]:
        detected = detect_subtitle_script(subtitle)
        if self.options.assume_yes:
            script = detected
        else:
            detected_label = "Arabic" if detected == "arabic" else "Latin/non-Arabic"
            script = self.console.choice(
                "Subtitle writing system for automatic sizing",
                [
                    (f"Use detected result: {detected_label}", detected),
                    ("Arabic", "arabic"),
                    ("Latin/non-Arabic", "latin"),
                ],
            )
        self.detected_script = script
        suggested_size, suggested_v, suggested_h = style_suggestions(width, height, script)
        self.suggested_style = (suggested_size, suggested_v, suggested_h)
        label = "Arabic" if script == "arabic" else "Latin/non-Arabic"
        self.console.info(f"Sizing basis: {label}, actual frame {width}x{height}")
        self.console.info(
            f"Suggested style: font {suggested_size}, vertical margin {suggested_v}px, "
            f"horizontal margins {suggested_h}px"
        )

        font_name = self.options.font_name or (
            "Arial" if self.options.assume_yes else self.console.prompt("Font family", "Arial")
        )
        if any(character in font_name for character in ",':"):
            raise MoviesWorkshopError(
                "Font names containing commas, apostrophes, or colons are not supported."
            )
        font_size = (
            self.options.font_size
            if self.options.font_size is not None
            else (
                suggested_size
                if self.options.assume_yes
                else self.console.integer("Font size", suggested_size, 8, 200)
            )
        )
        margin_v = self.options.margin_v
        if margin_v is None:
            margin_v = (
                suggested_v
                if self.options.assume_yes
                else self.console.integer(
                    "Bottom/top vertical margin in pixels", suggested_v, 0, 500
                )
            )
        margin_h = self.options.margin_h
        if margin_h is None:
            margin_h = (
                suggested_h
                if self.options.assume_yes
                else self.console.integer("Left and right margin in pixels", suggested_h, 0, 500)
            )

        style = SubtitleStyle(
            font_name=font_name,
            font_size=font_size,
            margin_v=margin_v,
            margin_h=margin_h,
        )
        if not self.options.assume_yes:
            style.outline = self.console.decimal("Outline thickness", 2.0, 0, 20)
            style.shadow = self.console.decimal("Shadow depth", 2.0, 0, 20)
            style.alignment = self.console.choice(
                "Subtitle alignment",
                [
                    ("Bottom centre (recommended for movies)", 2),
                    ("Bottom left", 1),
                    ("Bottom right", 3),
                    ("Top centre", 8),
                ],
            )
            style.border_style = self.console.choice(
                "Subtitle background style",
                [
                    ("Text with outline and shadow", 1),
                    ("Semi-transparent background box", 3),
                ],
            )
            style.primary_color = self._choose_text_color()
            style.outline_color = self._ask_rgb("Outline colour", "#000000")
            style.bold = -1 if self.console.yes_no("Use bold subtitles?", False) else 0
            style.italic = -1 if self.console.yes_no("Use italic subtitles?", False) else 0
        style.back_color = "&H60000000" if style.border_style == 3 else "&H80000000"
        fonts_dir = self.options.fonts_dir
        if fonts_dir:
            fonts_dir = fonts_dir.expanduser().resolve()
            if not fonts_dir.is_dir():
                raise MoviesWorkshopError(f"Custom font directory not found: {fonts_dir}")
        elif not self.options.assume_yes:
            fonts_dir = self.console.optional_directory(
                "Optional directory containing custom font files"
            )
        return style, fonts_dir

    def _choose_text_color(self) -> str:
        selection = self.console.choice(
            "Subtitle text colour",
            [
                ("White", "&H00FFFFFF"),
                ("Warm white", "&H00E6F5FF"),
                ("Yellow", "&H0000FFFF"),
                ("Custom RGB", "custom"),
            ],
        )
        return (
            self._ask_rgb("Custom subtitle colour", "#FFFFFF")
            if selection == "custom"
            else selection
        )

    def _ask_rgb(self, message: str, default: str) -> str:
        while True:
            value = self.console.prompt(f"{message} (#RRGGBB)", default)
            try:
                return rgb_to_ass(value)
            except ValueError:
                self.console.warn("Enter a six-digit RGB colour such as #FFFFFF.")

    def _choose_engine(self, mode: Mode) -> Engine:
        gpu = nvidia_available()
        usable_gpu = gpu and (
            self.tools.has_encoder("h264_nvenc") or self.tools.has_encoder("hevc_nvenc")
        )
        if self.options.engine != "auto":
            chosen = Engine(self.options.engine)
            if chosen is Engine.GPU and not usable_gpu:
                raise MoviesWorkshopError(
                    "GPU encoding was requested, but NVIDIA NVENC is not usable."
                )
            return chosen
        if not usable_gpu:
            self.console.info("No usable NVIDIA NVENC encoder detected; CPU encoding will be used.")
            return Engine.CPU
        self.console.info("NVIDIA GPU and an FFmpeg NVENC encoder were detected.")
        default = 1 if mode in {Mode.FULL, Mode.COMPRESS} else 2
        return self.console.choice(
            "Encoding engine",
            [
                (
                    "CPU — slower, better compression efficiency and exact two-pass targeting",
                    Engine.CPU,
                ),
                ("NVIDIA GPU — much faster, with an additional size safety margin", Engine.GPU),
            ],
            default=default,
        )

    def _choose_codec(self, mode: Mode, engine: Engine) -> Codec:
        if self.options.codec:
            codec = Codec(self.options.codec)
        else:
            codec = self.console.choice(
                "Video codec",
                [
                    ("H.264/AVC — widest compatibility", Codec.H264),
                    ("H.265/HEVC — better compression efficiency", Codec.HEVC),
                ],
                default=1 if mode is Mode.BURN else 2,
            )
        encoder = {
            (Engine.CPU, Codec.H264): "libx264",
            (Engine.CPU, Codec.HEVC): "libx265",
            (Engine.GPU, Codec.H264): "h264_nvenc",
            (Engine.GPU, Codec.HEVC): "hevc_nvenc",
        }[(engine, codec)]
        if not self.tools.has_encoder(encoder):
            raise MoviesWorkshopError(f"Required FFmpeg encoder is unavailable: {encoder}")
        return codec

    def _refresh_filter(self, job: JobConfig, work_dir: Path) -> None:
        if not job.subtitle or not job.subtitle_style:
            return
        job.subtitle_filter = prepare_subtitle_filter(
            job.subtitle,
            job.subtitle_style,
            job.media.width,
            job.media.height,
            work_dir,
            job.custom_fonts_dir,
        )

    def _preview_and_adjust(self, job: JobConfig, work_dir: Path) -> None:
        if self.options.dry_run:
            return
        create_preview = self.options.preview
        if create_preview is None:
            create_preview = self.console.yes_no(
                "Create a one-minute subtitle preview before the full encode?", True
            )
        if not create_preview:
            return
        start = self._choose_preview_start(job.media.duration)
        self.preview_output = job.video.with_name(f"{job.video.stem}.subtitle-preview-60s.mp4")
        while True:
            self.console.info(f"Creating a 60-second preview from {format_timestamp(start)}")
            self.encoder.preview(job, start, self.preview_output, work_dir)
            self.tools.validate_output(self.preview_output)
            self.console.success(f"Preview created: {self.preview_output}")
            if self.options.assume_yes:
                return
            if self.console.yes_no(
                "Open the preview in your default video player now?", True
            ) and not open_with_default_application(self.preview_output):
                self.console.warn("No supported default-player launcher was found.")
            choice = self.console.choice(
                "After reviewing the preview",
                [
                    ("Continue with this subtitle style", "continue"),
                    ("Change font size only", "font"),
                    ("Change bottom/top margin only", "margin"),
                    ("Change all core subtitle style options", "all"),
                    ("Choose a different preview start time", "time"),
                    ("Cancel", "cancel"),
                ],
            )
            if choice == "continue":
                return
            if choice == "cancel":
                raise MoviesWorkshopError("Cancelled.")
            if choice == "time":
                start = self._choose_preview_start(job.media.duration)
            elif choice == "font" and job.subtitle_style:
                job.subtitle_style.font_size = self.console.integer(
                    "Font size", job.subtitle_style.font_size, 8, 200
                )
            elif choice == "margin" and job.subtitle_style:
                job.subtitle_style.margin_v = self.console.integer(
                    "Bottom/top vertical margin in pixels",
                    job.subtitle_style.margin_v,
                    0,
                    500,
                )
            elif choice == "all" and job.subtitle_style:
                job.subtitle_style.font_name = self.console.prompt(
                    "Font family", job.subtitle_style.font_name
                )
                job.subtitle_style.font_size = self.console.integer(
                    "Font size", job.subtitle_style.font_size, 8, 200
                )
                job.subtitle_style.margin_v = self.console.integer(
                    "Bottom/top vertical margin in pixels",
                    job.subtitle_style.margin_v,
                    0,
                    500,
                )
                job.subtitle_style.margin_h = self.console.integer(
                    "Left and right margin in pixels", job.subtitle_style.margin_h, 0, 500
                )
            self._refresh_filter(job, work_dir)

    def _choose_preview_start(self, duration: float) -> float:
        maximum = max(0.0, duration - 60)
        preferred = min(1200.0, maximum)
        if preferred >= maximum and maximum < 1200:
            preferred = maximum / 2
        default = format_timestamp(preferred)
        supplied = self.options.preview_start
        while True:
            value = supplied or self.console.prompt(
                "Preview start time (HH:MM:SS, MM:SS, or seconds)", default
            )
            try:
                seconds = parse_timestamp(value)
            except ValueError:
                seconds = -1
            if 0 <= seconds <= maximum:
                return seconds
            if supplied:
                raise MoviesWorkshopError(
                    f"Preview start must be no later than {format_timestamp(maximum)}."
                )
            self.console.warn(
                f"Choose a start no later than {format_timestamp(maximum)} "
                "for a full 60-second preview."
            )

    def _configure_audio(self, job: JobConfig) -> None:
        if not job.media.has_audio:
            return
        default_bitrate = 256 if (job.media.audio_channels or 0) > 2 else 192
        if job.mode in {Mode.FULL, Mode.COMPRESS}:
            job.copy_audio = False
            job.audio_kbps = self.options.audio_bitrate or (
                default_bitrate
                if self.options.assume_yes
                else self.console.integer("AAC audio bitrate in kb/s", default_bitrate, 64, 640)
            )
            self.console.info(
                "Target-size modes encode the first audio track to AAC for predictable sizing."
            )
            return

        handling = self.options.audio
        if handling is None:
            channels = job.media.audio_channels or "unknown"
            handling = self.console.choice(
                f"Audio handling (detected {job.media.audio_codec}, {channels} channels)",
                [
                    ("Copy audio without re-encoding", "copy"),
                    ("Encode as AAC for MP4 compatibility", "aac"),
                ],
            )
        job.copy_audio = handling == "copy"
        if not job.copy_audio:
            job.audio_kbps = self.options.audio_bitrate or (
                default_bitrate
                if self.options.assume_yes
                else self.console.integer("AAC audio bitrate in kb/s", default_bitrate, 64, 640)
            )

    def _configure_rate_and_output(self, job: JobConfig) -> None:
        base = job.video.with_suffix("")
        if job.mode is Mode.BURN:
            default_quality = 18 if job.codec is Codec.H264 else 20
            if job.engine is Engine.GPU:
                default_quality = 19 if job.codec is Codec.H264 else 21
            job.quality = self.options.quality or (
                default_quality
                if self.options.assume_yes
                else self.console.integer(
                    "Quality value; lower is better and larger", default_quality, 0, 40
                )
            )
            job.preset = self.options.preset or ("p7" if job.engine is Engine.GPU else "slow")
            default_output = Path(f"{base}.hardsub.mp4")
        else:
            target = self.options.target_gb
            if target is None:
                target = (
                    2.0
                    if job.mode is Mode.FULL
                    else (
                        2.0
                        if self.options.assume_yes
                        else self.console.decimal(
                            "Maximum output size in decimal GB", 2.0, 0.1, 100
                        )
                    )
                )
            if not 0.1 <= target <= 100:
                raise MoviesWorkshopError("Target size must be between 0.1 and 100 decimal GB.")
            job.target_gb = target
            try:
                budget = calculate_video_bitrate(
                    target, job.media.duration, job.audio_kbps, job.engine
                )
            except ValueError as exc:
                raise MoviesWorkshopError(str(exc)) from exc
            job.target_bytes = budget.target_bytes
            job.video_kbps = budget.video_kbps
            job.preset = self.options.preset or ("p7" if job.engine is Engine.GPU else "slow")
            self.console.info(
                f"Target: {target:g} decimal GB | video bitrate: {job.video_kbps} kb/s | "
                f"budgeted result: about {budget.budgeted_gb:.3f} GB"
            )
            if job.mode is Mode.FULL:
                if target == 2.0:
                    default_output = Path(f"{base}.hardsub.under-2GB.mp4")
                else:
                    slug = f"{target:g}".replace(".", "p")
                    default_output = Path(f"{base}.hardsub.under-{slug}GB.mp4")
            else:
                slug = f"{target:g}".replace(".", "p")
                default_output = Path(f"{base}.compressed-under-{slug}GB.mp4")

        if self.options.output:
            output = self.options.output.expanduser()
            if output.suffix.lower() != ".mp4":
                output = output.with_suffix(".mp4")
            output = output.resolve()
            if output == job.video.resolve():
                raise MoviesWorkshopError("Output must not overwrite the input file.")
            if not output.parent.is_dir():
                raise MoviesWorkshopError(f"Output directory does not exist: {output.parent}")
            if (
                output.exists()
                and not self.options.assume_yes
                and not self.console.yes_no("Output exists. Overwrite it?", False)
            ):
                raise MoviesWorkshopError("Cancelled.")
            job.output = output
        elif self.options.assume_yes:
            job.output = default_output.resolve()
        else:
            job.output = self.console.output_file("Output MP4 path", default_output, job.video)

    def _check_disk_space(self, job: JobConfig) -> None:
        required = (
            int(job.target_bytes * 1.05)
            if job.target_bytes
            else int(job.video.stat().st_size * 1.25)
        )
        free = available_bytes(job.output.parent)
        if free < required:
            raise MoviesWorkshopError(
                f"Insufficient free space in {job.output.parent}: need about "
                f"{required / 1_000_000_000:.2f} GB, have {free / 1_000_000_000:.2f} GB."
            )

    def _print_summary(self, job: JobConfig) -> None:
        print("\nSummary:")
        print(f"  Input:    {job.video}")
        if job.subtitle:
            print(f"  Subtitle: {job.subtitle}")
        if job.subtitle_style:
            print(
                f"  Style:    {job.subtitle_style.font_name}, size {job.subtitle_style.font_size}, "
                f"margin {job.subtitle_style.margin_v}px"
            )
        if self.preview_output:
            print(f"  Preview:  {self.preview_output}")
        print(f"  Output:   {job.output}")
        print(f"  Engine:   {job.engine.value}")
        print(f"  Codec:    {job.codec.value}")
        if job.target_gb:
            print(f"  Cap:      {job.target_gb:g} decimal GB")

    def _encode(self, job: JobConfig, work_dir: Path) -> None:
        if job.mode is Mode.BURN:
            self.encoder.burn_only(job, work_dir)
        elif job.engine is Engine.CPU:
            self.console.info("Starting CPU two-pass encode (passes 1 and 2)")
            self.encoder.cpu_target(job, work_dir)
        else:
            self.encoder.gpu_target(job, work_dir)

    def _verify_with_retries(self, job: JobConfig, work_dir: Path) -> None:
        retries = 0
        while True:
            if not job.output.is_file():
                raise EncodingError("FFmpeg did not create the expected output file.")
            self.tools.validate_output(job.output)
            size_bytes = job.output.stat().st_size
            size_gb = size_bytes / 1_000_000_000
            if not job.target_bytes or size_bytes < job.target_bytes:
                self.console.success(f"Finished: {job.output}")
                print(f"Final size: {size_gb:.3f} decimal GB")
                return
            self.console.warn(f"The {size_gb:.3f} GB result exceeded the {job.target_gb:g} GB cap.")
            if retries >= 2:
                raise EncodingError(
                    "The output remains above the cap after two automatic bitrate reductions."
                )
            if not self.console.yes_no("Retry automatically with a lower video bitrate?", True):
                return
            if job.video_kbps is None:
                raise EncodingError("Cannot retry without a calculated video bitrate.")
            job.video_kbps = max(
                200,
                int(job.video_kbps * (job.target_bytes / size_bytes) * 0.94),
            )
            retries += 1
            self.console.info(f"Retrying at {job.video_kbps} kb/s")
            self._encode(job, work_dir)
