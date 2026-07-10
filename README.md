# MoviesWorkshop

[![CI](https://github.com/Talal-Sharaa/MoviesWorkshop/actions/workflows/ci.yml/badge.svg)](https://github.com/Talal-Sharaa/MoviesWorkshop/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Talal-Sharaa/MoviesWorkshop?display_name=tag&sort=semver)](https://github.com/Talal-Sharaa/MoviesWorkshop/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)

MoviesWorkshop is a local, cross-platform video workshop for burning styled subtitles and compressing movies below a predictable decimal-GB limit. It combines an approachable interactive workflow with production-grade FFmpeg commands, CPU two-pass encoding, NVIDIA NVENC acceleration, automatic subtitle sizing, and a one-minute preview loop.

Your media stays on your computer. MoviesWorkshop does not upload videos, subtitles, metadata, or usage information.

## Highlights

- Runs on Windows, macOS, Arch/CachyOS, Ubuntu/Debian, Fedora/RHEL-family systems, openSUSE, and Alpine.
- Detects Python, FFmpeg, FFprobe, libass subtitle support, CPU encoders, NVIDIA hardware, and NVENC encoders.
- Offers to install missing tools through the native package manager.
- Preserves the three original workflows:
  - **Full trip:** burn subtitles and compress below 2.0 decimal GB by default.
  - **Burn only:** create a quality-first hard-subtitled MP4.
  - **Compress only:** compress below a decimal-GB target selected by the user.
- Supports H.264/AVC and H.265/HEVC on CPU or NVIDIA GPU.
- Uses exact two-pass bitrate targeting on CPU and conservative VBR budgeting on NVENC.
- Detects Arabic or Latin/non-Arabic subtitle text and scales font size and margins from the actual frame dimensions.
- Generates a 60-second preview and lets you adjust font size, margins, or preview position before the full encode.
- Handles SRT, ASS, SSA, and WebVTT subtitles, custom font directories, colours, alignment, outline, shadow, bold, and italic styles.
- Verifies the finished file with FFprobe and can retry automatically if a target-size encode exceeds its cap.
- Provides an interactive interface and repeatable command-line options for automation.

## Quick start

### Windows

Open PowerShell in the cloned repository:

```powershell
git clone https://github.com/Talal-Sharaa/MoviesWorkshop.git
Set-Location MoviesWorkshop
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\install.ps1
.\movies-workshop.ps1
```

The installer can install Python with `winget` when necessary. MoviesWorkshop then detects FFmpeg and offers to install it with `winget`, Chocolatey, or Scoop.

### Linux and macOS

```bash
git clone https://github.com/Talal-Sharaa/MoviesWorkshop.git
cd MoviesWorkshop
chmod +x scripts/install.sh movies-workshop.sh
./scripts/install.sh
./movies-workshop.sh
```

The installer creates an isolated `.venv`, installs MoviesWorkshop, detects FFmpeg, and uses the available native package manager. Supported managers are APT, DNF, Pacman, Zypper, APK, Homebrew, and MacPorts.

MoviesWorkshop always shows which package manager it will use before changing the system. Administrator elevation may be requested by that package manager.

## The interactive workflow

Run `movies-workshop` after installation, or use the repository launcher shown above.

1. Select **Full trip**, **Burn only**, or **Compress only**.
2. Paste or drag the input video path into the terminal.
3. For subtitle modes, select the subtitle file and review the detected writing system.
4. Accept or adjust the resolution-aware font and margin recommendations.
5. Choose CPU or NVIDIA GPU when NVENC is available.
6. Choose H.264 for maximum compatibility or HEVC for better compression efficiency.
7. Generate a 60-second preview, review it, and refine the subtitle style if needed.
8. Select audio handling, target size or quality, and the output path.
9. Review the summary and start the encode.

Temporary subtitle copies, custom-font copies, and two-pass statistics are isolated in an operating-system temporary directory and removed when the process exits.

## Command-line usage

```text
movies-workshop [--version]
movies-workshop run [options]
movies-workshop doctor [--install] [--yes]
```

Launching without a subcommand starts the interactive workflow.

### Examples

Interactive full trip with the normal 2.0 GB cap:

```bash
movies-workshop
```

Burn Arabic subtitles using HEVC and an NVIDIA GPU:

```bash
movies-workshop run \
  --mode burn \
  --video "Movie.mkv" \
  --subtitle "Movie.ar.srt" \
  --engine gpu \
  --codec hevc
```

Compress below 1.8 decimal GB with CPU two-pass HEVC:

```bash
movies-workshop run \
  --mode compress \
  --video "Movie.mkv" \
  --target-gb 1.8 \
  --engine cpu \
  --codec hevc
```

Repeatable non-interactive full trip using safe defaults:

```bash
movies-workshop run \
  --mode full \
  --video "Movie.mkv" \
  --subtitle "Movie.srt" \
  --target-gb 1.8 \
  --engine cpu \
  --codec hevc \
  --no-preview \
  --yes
```

Validate a job without starting the final encode:

```bash
movies-workshop run --mode compress --video "Movie.mkv" --target-gb 1.8 --dry-run
```

Inspect the environment:

```bash
movies-workshop doctor
movies-workshop doctor --install
```

Run `movies-workshop run --help` for every option.

## CPU or GPU?

| Goal | Recommended engine | Why |
|---|---|---|
| Best quality per byte | CPU | `libx264`/`libx265` generally use the bitrate more efficiently. |
| Closest predictable size | CPU | True two-pass encoding analyses the complete movie before the final pass. |
| Fast turnaround | NVIDIA GPU | NVENC is dramatically faster on supported hardware. |
| Quick subtitle preview | NVIDIA GPU | Preview speed matters more than maximum compression efficiency. |

Target-size NVENC uses a larger safety reserve because hardware VBR output is less exact than CPU two-pass output. In both cases, MoviesWorkshop treats the target as a strict upper cap, reports decimal gigabytes (`1 GB = 1,000,000,000 bytes`), and offers up to two conservative retries if necessary.

## Codec guidance

| Codec | Best for | Trade-off |
|---|---|---|
| H.264/AVC | Older TVs, browsers, phones, and broad sharing | Larger files at comparable quality. |
| H.265/HEVC | Smaller files, modern devices, archival copies | Slower CPU encoding and less universal playback. |

All output uses 8-bit `yuv420p` for broad playback support. HEVC MP4 files receive the `hvc1` compatibility tag, and every MP4 is optimized for progressive playback with `faststart`.

## How subtitle recommendations work

The same nominal subtitle size can look different across 1080p files because subtitle renderers may interpret script metadata, ASS play resolution, active frame geometry, font metrics, and embedded styles differently. MoviesWorkshop normalizes the important geometric inputs:

- probes the actual first video stream dimensions;
- explicitly sets `original_size`, `PlayResX`, and `PlayResY`;
- starts Latin/non-Arabic text near 5.0% of frame height;
- starts Arabic text near 5.7% to account for typical Arabic glyph proportions;
- starts the vertical margin near 5.5% of frame height;
- starts horizontal margins near 3.125% of frame width.

These values are starting points, not a claim about viewing distance or a font's visual metrics. The preview loop remains the final authority.

## Dependency behavior

MoviesWorkshop requires Python 3.10+, FFmpeg, FFprobe, and at least one selected encoder. Subtitle modes additionally require a build with the `subtitles` filter/libass. NVIDIA acceleration is optional.

Set explicit binaries when multiple FFmpeg installations exist:

```bash
export MOVIES_WORKSHOP_FFMPEG=/opt/ffmpeg/bin/ffmpeg
export MOVIES_WORKSHOP_FFPROBE=/opt/ffmpeg/bin/ffprobe
```

PowerShell:

```powershell
$env:MOVIES_WORKSHOP_FFMPEG = 'C:\ffmpeg\bin\ffmpeg.exe'
$env:MOVIES_WORKSHOP_FFPROBE = 'C:\ffmpeg\bin\ffprobe.exe'
```

See [Dependency installation and recovery](docs/DEPENDENCIES.md) for distro-specific notes and troubleshooting.

## Safeguards

- Refuses to overwrite the input file.
- Validates input paths, duration, dimensions, output directory, target range, and free disk space.
- Copies subtitle and font inputs into a safe temporary path before constructing the FFmpeg filter.
- Passes FFmpeg arguments directly without a shell, preventing shell expansion and wildcard problems.
- Re-encodes target-size audio to AAC so its bitrate is included in the size budget.
- Uses a conservative muxing-overhead allowance and engine-specific safety factor.
- Validates the output video stream with FFprobe before reporting success.
- Cleans temporary files on normal exit, cancellation, or expected failure.

## Development

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
ruff check .
pytest --cov
python -m build
```

The test suite does not encode real copyrighted media. Unit tests exercise calculations, Unicode detection, path escaping, installation selection, CLI parsing, and FFmpeg command construction. GitHub Actions runs the suite on Linux, Windows, and macOS with Python 3.10 through 3.13 coverage.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before proposing a change. The internal boundaries and safety decisions are documented in [Architecture](docs/ARCHITECTURE.md).

## Limitations

- The current release processes the first video stream and first audio stream.
- Output is MP4. Audio copying in burn-only mode still depends on whether the source codec is valid inside MP4.
- GPU acceleration currently targets NVIDIA NVENC. Intel Quick Sync, AMD AMF, and Apple VideoToolbox are candidates for future releases.
- Package availability depends on the configured operating-system repositories. Some RHEL-family systems require an FFmpeg-capable third-party repository before `dnf install ffmpeg` can succeed.
- Subtitle burning always re-encodes video; it cannot be lossless in the literal mathematical sense.

## License

MoviesWorkshop is released under the [MIT License](LICENSE).
