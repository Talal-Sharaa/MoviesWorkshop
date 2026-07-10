import pytest

from movies_workshop.encoding import calculate_video_bitrate
from movies_workshop.models import Engine


def test_cpu_budget_stays_below_decimal_target() -> None:
    budget = calculate_video_bitrate(1.8, duration=7200, audio_kbps=192, engine=Engine.CPU)

    assert budget.target_bytes == 1_800_000_000
    assert budget.video_kbps > 200
    assert budget.budgeted_gb < 1.8


def test_gpu_reserves_more_space_than_cpu() -> None:
    cpu = calculate_video_bitrate(2.0, 5400, 192, Engine.CPU)
    gpu = calculate_video_bitrate(2.0, 5400, 192, Engine.GPU)

    assert gpu.video_kbps < cpu.video_kbps
    assert gpu.budgeted_gb < cpu.budgeted_gb


@pytest.mark.parametrize(
    ("target", "duration", "audio"),
    [(0, 100, 192), (1.0, 0, 192), (1.0, 100, -1)],
)
def test_budget_rejects_invalid_inputs(target: float, duration: float, audio: int) -> None:
    with pytest.raises(ValueError):
        calculate_video_bitrate(target, duration, audio, Engine.CPU)


def test_budget_rejects_impossibly_small_video_rate() -> None:
    with pytest.raises(ValueError, match="too small"):
        calculate_video_bitrate(0.1, duration=50_000, audio_kbps=640, engine=Engine.CPU)
