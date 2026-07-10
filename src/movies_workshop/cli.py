from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .console import Console
from .errors import MoviesWorkshopError, UserCancelled
from .toolchain import Toolchain, nvidia_available
from .workflow import InteractiveWorkflow, RunOptions


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="movies-workshop",
        description="Burn subtitles and compress video to predictable target sizes.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    run = subparsers.add_parser("run", help="start the encoding workflow")
    run.add_argument("--mode", choices=("full", "burn", "compress"))
    run.add_argument("--video", type=Path)
    run.add_argument("--subtitle", type=Path)
    run.add_argument("--target-gb", type=float)
    run.add_argument("--engine", choices=("auto", "cpu", "gpu"), default="auto")
    run.add_argument("--codec", choices=("h264", "hevc"))
    run.add_argument("--output", type=Path)
    run.add_argument("--font-name")
    run.add_argument("--font-size", type=int)
    run.add_argument("--margin-v", type=int)
    run.add_argument("--margin-h", type=int)
    run.add_argument("--fonts-dir", type=Path)
    run.add_argument(
        "--preview",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="enable or disable the 60-second subtitle preview",
    )
    run.add_argument("--preview-start")
    run.add_argument("--quality", type=int)
    run.add_argument("--preset")
    run.add_argument("--audio", choices=("copy", "aac"))
    run.add_argument("--audio-bitrate", type=int)
    run.add_argument("--yes", dest="assume_yes", action="store_true", help="accept safe defaults")
    run.add_argument("--dry-run", action="store_true", help="validate and show the plan only")

    doctor = subparsers.add_parser("doctor", help="inspect or install runtime dependencies")
    doctor.add_argument("--install", action="store_true", help="install missing dependencies")
    doctor.add_argument("--yes", action="store_true", help="approve the detected installer")
    return parser


def options_from_namespace(args: argparse.Namespace) -> RunOptions:
    fields = RunOptions.__dataclass_fields__
    values = {name: getattr(args, name) for name in fields if hasattr(args, name)}
    return RunOptions(**values)


def run_doctor(args: argparse.Namespace) -> int:
    console = Console(assume_yes=args.yes)
    existing = Toolchain.discover()
    if existing:
        existing.validate(require_subtitles=False)
        print(f"FFmpeg:  {existing.ffmpeg}")
        print(f"FFprobe: {existing.ffprobe}")
        print(f"libass subtitles filter: {'yes' if existing.has_filter('subtitles') else 'no'}")
        print(f"libx264: {'yes' if existing.has_encoder('libx264') else 'no'}")
        print(f"libx265: {'yes' if existing.has_encoder('libx265') else 'no'}")
        print(f"NVIDIA GPU: {'yes' if nvidia_available() else 'no'}")
        print(f"h264_nvenc: {'yes' if existing.has_encoder('h264_nvenc') else 'no'}")
        print(f"hevc_nvenc: {'yes' if existing.has_encoder('hevc_nvenc') else 'no'}")
        console.success("MoviesWorkshop is ready.")
        return 0
    if not args.install:
        raise MoviesWorkshopError(
            "FFmpeg/FFprobe are missing. Run `movies-workshop doctor --install` to install them."
        )
    Toolchain.ensure(console, install=True)
    console.success("Dependencies installed and validated.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        args = parser.parse_args(["run"])
    try:
        if args.command == "doctor":
            return run_doctor(args)
        options = options_from_namespace(args)
        console = Console(assume_yes=options.assume_yes)
        toolchain = Toolchain.ensure(console, auto_offer=True)
        output = InteractiveWorkflow(toolchain, console, options).run()
        if not options.dry_run:
            print(f"\nOutput: {output}")
        return 0
    except UserCancelled:
        print("\nCancelled.", file=sys.stderr)
        return 130
    except MoviesWorkshopError as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
