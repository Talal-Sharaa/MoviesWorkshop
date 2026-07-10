from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from .errors import UserCancelled

T = TypeVar("T")


class Console:
    def __init__(self, *, assume_yes: bool = False) -> None:
        self.assume_yes = assume_yes
        self.color = sys.stderr.isatty() and os.environ.get("NO_COLOR") is None

    def _label(self, text: str, color: str) -> str:
        return f"\033[{color}m{text}\033[0m" if self.color else text

    def info(self, message: str) -> None:
        print(f"\n{self._label('==>', '1;34')} {message}", file=sys.stderr)

    def warn(self, message: str) -> None:
        print(f"\n{self._label('Warning:', '1;33')} {message}", file=sys.stderr)

    def success(self, message: str) -> None:
        print(f"\n{self._label('Done:', '1;32')} {message}", file=sys.stderr)

    def prompt(self, message: str, default: str | None = None) -> str:
        suffix = f" [{default}]" if default is not None else ""
        try:
            value = input(f"{message}{suffix}: ").strip()
        except (EOFError, KeyboardInterrupt) as exc:
            raise UserCancelled("Cancelled.") from exc
        return value if value else (default or "")

    def yes_no(self, message: str, default: bool = True) -> bool:
        if self.assume_yes:
            return default
        suffix = "[Y/n]" if default else "[y/N]"
        while True:
            value = self.prompt(f"{message} {suffix}").lower()
            if not value:
                return default
            if value in {"y", "yes"}:
                return True
            if value in {"n", "no"}:
                return False
            self.warn("Please answer yes or no.")

    def choice(
        self,
        title: str,
        options: list[tuple[str, T]],
        *,
        default: int = 1,
    ) -> T:
        if self.assume_yes:
            return options[default - 1][1]
        print(f"\n{title}:", file=sys.stderr)
        for index, (label, _) in enumerate(options, start=1):
            print(f"  {index}) {label}", file=sys.stderr)
        while True:
            value = self.prompt("Choose", str(default))
            if value.isdigit() and 1 <= int(value) <= len(options):
                return options[int(value) - 1][1]
            self.warn(f"Choose a number from 1 to {len(options)}.")

    def integer(self, message: str, default: int, minimum: int, maximum: int) -> int:
        return int(self._number(message, default, minimum, maximum, int, "whole number"))

    def decimal(self, message: str, default: float, minimum: float, maximum: float) -> float:
        return float(self._number(message, default, minimum, maximum, float, "number"))

    def _number(
        self,
        message: str,
        default: int | float,
        minimum: int | float,
        maximum: int | float,
        parser: Callable[[str], int | float],
        kind: str,
    ) -> int | float:
        while True:
            value = self.prompt(message, str(default))
            try:
                parsed = parser(value)
            except ValueError:
                parsed = minimum - 1
            if minimum <= parsed <= maximum:
                return parsed
            self.warn(f"Enter a {kind} from {minimum} to {maximum}.")

    def existing_file(self, message: str, default: Path | None = None) -> Path:
        while True:
            value = clean_pasted_path(self.prompt(message, str(default) if default else None))
            path = Path(value).expanduser()
            if path.is_file():
                return path.resolve()
            self.warn(f"File not found: {path}")

    def optional_directory(self, message: str) -> Path | None:
        while True:
            value = clean_pasted_path(self.prompt(f"{message} (leave blank for none)"))
            if not value:
                return None
            path = Path(value).expanduser()
            if path.is_dir():
                return path.resolve()
            self.warn(f"Directory not found: {path}")

    def output_file(self, message: str, default: Path, input_file: Path) -> Path:
        while True:
            value = clean_pasted_path(self.prompt(message, str(default)))
            path = Path(value).expanduser()
            if path.suffix.lower() != ".mp4":
                path = path.with_suffix(".mp4")
            path = path.resolve()
            if path == input_file.resolve():
                self.warn("Output must not overwrite the input file.")
                continue
            if not path.parent.is_dir():
                self.warn(f"Output directory does not exist: {path.parent}")
                continue
            if path.exists() and not self.yes_no("Output exists. Overwrite it?", False):
                continue
            return path


def clean_pasted_path(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    for escaped, plain in (("\\ ", " "), ("\\(", "("), ("\\)", ")"), ("\\[", "["), ("\\]", "]")):
        value = value.replace(escaped, plain)
    return value
