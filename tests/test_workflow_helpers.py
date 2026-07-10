import pytest

from movies_workshop.console import Console
from movies_workshop.errors import MoviesWorkshopError
from movies_workshop.workflow import (
    InteractiveWorkflow,
    RunOptions,
    format_timestamp,
    parse_timestamp,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("90", 90), ("01:30", 90), ("01:02:03", 3723), ("1.5", 1.5)],
)
def test_parse_timestamp(value: str, expected: float) -> None:
    assert parse_timestamp(value) == expected


@pytest.mark.parametrize("value", ["", "1:60", "1:60:00", "1.5:02", "-1", "1:2:3:4", "abc"])
def test_parse_timestamp_rejects_invalid_values(value: str) -> None:
    with pytest.raises(ValueError):
        parse_timestamp(value)


def test_format_timestamp() -> None:
    assert format_timestamp(3723.9) == "01:02:03"


def test_cli_numeric_overrides_are_validated() -> None:
    workflow = InteractiveWorkflow(  # type: ignore[arg-type]
        object(),
        Console(assume_yes=True),
        RunOptions(font_size=201),
    )

    with pytest.raises(MoviesWorkshopError, match="--font-size"):
        workflow._validate_options()
