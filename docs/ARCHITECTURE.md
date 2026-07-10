# Architecture

MoviesWorkshop separates user interaction, platform discovery, media inspection, command construction, and execution. The boundaries keep FFmpeg commands auditable and make platform-specific behavior testable without encoding a real movie.

## Component map

```mermaid
flowchart TD
    CLI[CLI and arguments] --> WF[Interactive workflow]
    WF --> SUB[Subtitle analysis]
    WF --> TC[Toolchain discovery]
    WF --> ENC[Encoder orchestration]
    TC --> PM[Native package manager]
    TC --> PROBE[FFprobe]
    ENC --> FFMPEG[FFmpeg]
    ENC --> VERIFY[Output verification]
```

## Modules

| Module | Responsibility |
|---|---|
| `cli.py` | CLI grammar, doctor command, exit codes, and top-level error boundary. |
| `console.py` | Cross-platform prompts, validation loops, pasted-path cleanup, and terminal messages. |
| `workflow.py` | State transitions across mode, media, subtitles, engine, codec, preview, output, and verification. |
| `subtitles.py` | Unicode script detection, geometric sizing, ASS colours, safe path escaping, and temporary input preparation. |
| `dependencies.py` | Package-manager detection, administrator elevation, and controlled installation commands. |
| `toolchain.py` | FFmpeg/FFprobe discovery, capability inspection, media probing, subprocess execution, and output validation. |
| `encoding.py` | Auditable FFmpeg argument lists for previews, quality encodes, CPU two-pass targets, and NVENC targets. |
| `models.py` | Typed workflow models and enum contracts. |
| `platform_utils.py` | Default-player launch and disk-space inspection. |

## Safety model

### No shell command composition

Every media command is supplied to `subprocess.run` as an argument list with `shell=False`. A filename containing spaces, `?`, `$()`, quotes, or wildcard characters therefore remains data rather than executable shell syntax.

### Safe subtitle staging

FFmpeg filter syntax has its own escaping rules, especially for drive letters on Windows. MoviesWorkshop copies the subtitle into a generated temporary directory with a controlled name. Optional font files are copied into a controlled sibling directory. The resulting paths are escaped for FFmpeg's filter parser rather than the host shell.

### Target-size accounting

The video bitrate is calculated per job:

```text
target bytes = decimal GB × 1,000,000,000
total bit rate = target bytes × 8 × engine safety / duration
video kb/s = total bit rate / 1000 − audio kb/s − mux allowance
```

CPU uses a `0.965` safety factor and true two-pass encoding. NVENC uses `0.92` because VBR hardware output is less deterministic. A further 16 kb/s allowance covers container and metadata overhead. Targets that leave less than 200 kb/s for video are rejected.

The actual output size is compared with the exact requested byte cap. Oversized output can be retried at:

```text
new video rate = old rate × requested bytes / actual bytes × 0.94
```

Retries stop after two reductions.

### Output validation

Existence alone is not success. FFprobe must parse the final file and report a video stream. The CLI reports the final decimal-GB size only after that check passes.

## Platform strategy

Python's standard library provides the shared behavior. Platform-specific code is limited to:

- package-manager recipes and elevation;
- locating Windows executable names;
- refreshing Windows `PATH` after package installation;
- the null output device used by pass one;
- opening a preview with `os.startfile`, `open`, or `xdg-open`.

This keeps the encoding contract identical across operating systems.

## Failure and cancellation behavior

Expected failures use typed exceptions and return exit code `1`. User cancellation and `Ctrl+C` return `130`. Temporary directories are managed by `TemporaryDirectory`, so filter inputs and two-pass statistics are removed as the workflow unwinds.

## Extension points

Additional hardware engines should implement the same four decisions already isolated in `encoding.py`:

1. capability detection;
2. quality-mode arguments;
3. target-mode arguments and safety factor;
4. platform CI coverage.

Future container formats or multi-track selection should be introduced as explicit model fields rather than inferred inside command assembly.
