from pathlib import Path

from movies_workshop.encoding import Encoder
from movies_workshop.models import Codec, Engine, JobConfig, MediaInfo, Mode


class FakeToolchain:
    ffmpeg = Path("ffmpeg")

    def __init__(self) -> None:
        self.commands: list[list[str]] = []

    def run(self, command, **_kwargs):
        self.commands.append([str(item) for item in command])

    def encoder_help(self, _name: str) -> str:
        return "-multipass"


def make_job(tmp_path: Path, engine: Engine, codec: Codec) -> JobConfig:
    return JobConfig(
        mode=Mode.COMPRESS,
        video=tmp_path / "input movie.mkv",
        output=tmp_path / "output movie.mp4",
        media=MediaInfo(1920, 1080, 7200, "aac", 2),
        engine=engine,
        codec=codec,
        video_kbps=1800,
        audio_kbps=192,
        subtitle_filter="subtitles=filename='safe.srt'",
    )


def test_cpu_h264_target_builds_two_shell_free_passes(tmp_path: Path) -> None:
    tools = FakeToolchain()
    Encoder(tools).cpu_target(make_job(tmp_path, Engine.CPU, Codec.H264), tmp_path)  # type: ignore[arg-type]

    assert len(tools.commands) == 2
    assert "libx264" in tools.commands[0]
    assert tools.commands[0][tools.commands[0].index("-pass") + 1] == "1"
    assert tools.commands[1][tools.commands[1].index("-pass") + 1] == "2"
    assert str(tmp_path / "input movie.mkv") in tools.commands[0]


def test_cpu_hevc_target_uses_relative_stats_path(tmp_path: Path) -> None:
    tools = FakeToolchain()
    Encoder(tools).cpu_target(make_job(tmp_path, Engine.CPU, Codec.HEVC), tmp_path)  # type: ignore[arg-type]

    assert "pass=1:stats=x265-pass.log" in tools.commands[0]
    assert "pass=2:stats=x265-pass.log" in tools.commands[1]
    assert "hvc1" in tools.commands[1]


def test_gpu_target_uses_nvenc_safety_controls(tmp_path: Path) -> None:
    tools = FakeToolchain()
    Encoder(tools).gpu_target(make_job(tmp_path, Engine.GPU, Codec.HEVC), tmp_path)  # type: ignore[arg-type]

    command = tools.commands[0]
    assert "hevc_nvenc" in command
    assert "fullres" in command
    assert command[command.index("-maxrate") + 1] == "1800k"
    assert command[command.index("-bufsize") + 1] == "3600k"
    assert "hvc1" in command


def test_preview_keeps_original_subtitle_timeline(tmp_path: Path) -> None:
    tools = FakeToolchain()
    job = make_job(tmp_path, Engine.GPU, Codec.H264)
    Encoder(tools).preview(job, 1200, tmp_path / "preview.mp4", tmp_path)  # type: ignore[arg-type]

    command = tools.commands[0]
    filter_value = command[command.index("-vf") + 1]
    assert "PTS-STARTPTS+1200.000/TB" in filter_value
    assert "PTS-STARTPTS" in filter_value
    assert "h264_nvenc" in command
