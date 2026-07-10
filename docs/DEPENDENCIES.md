# Dependency installation and recovery

MoviesWorkshop needs Python 3.10 or newer, FFmpeg, FFprobe, the libass-backed `subtitles` filter, and the encoder selected for a job.

## Automated setup

The repository installers create an isolated Python environment and then run:

```text
movies-workshop doctor --install
```

The doctor discovers existing tools before attempting installation. It never replaces a working FFmpeg installation. If FFmpeg is absent, it selects the first supported package manager available on the current operating system.

| Platform | Detection order | Packages |
|---|---|---|
| Windows | winget, Chocolatey, Scoop | Gyan FFmpeg / `ffmpeg` |
| macOS | Homebrew, MacPorts | `ffmpeg` |
| Debian/Ubuntu | APT | `ffmpeg`, `fontconfig` |
| Fedora/RHEL family | DNF | `ffmpeg`, `fontconfig` |
| Arch/CachyOS | Pacman | `ffmpeg`, `fontconfig` |
| openSUSE | Zypper | `ffmpeg`, `fontconfig` |
| Alpine | APK | `ffmpeg`, `fontconfig` |

Administrator elevation is used only when the selected system package manager requires it.

## Manual verification

```bash
ffmpeg -version
ffprobe -version
ffmpeg -hide_banner -filters
ffmpeg -hide_banner -encoders
movies-workshop doctor
```

The filter list must contain `subtitles`. CPU H.264 requires `libx264`; CPU HEVC requires `libx265`. GPU modes require `h264_nvenc` or `hevc_nvenc` plus a working NVIDIA driver visible through `nvidia-smi`.

## RHEL-family note

Some RHEL-family distributions do not provide a full FFmpeg package in their default repositories. Configure an FFmpeg-capable repository that is approved for your system, install FFmpeg, and rerun `movies-workshop doctor`. MoviesWorkshop deliberately does not add third-party system repositories automatically.

## FFmpeg installed but not detected

Open a new terminal after installation. Windows package managers often update the persistent `PATH` after the current process has started.

You can also select exact binaries:

```bash
MOVIES_WORKSHOP_FFMPEG=/path/to/ffmpeg \
MOVIES_WORKSHOP_FFPROBE=/path/to/ffprobe \
movies-workshop doctor
```

On PowerShell:

```powershell
$env:MOVIES_WORKSHOP_FFMPEG = 'C:\path\to\ffmpeg.exe'
$env:MOVIES_WORKSHOP_FFPROBE = 'C:\path\to\ffprobe.exe'
movies-workshop doctor
```

## The subtitles filter is missing

Minimal or "free-only" FFmpeg builds may omit libass. Replace the build with a full distribution package. Confirm with:

```bash
ffmpeg -hide_banner -filters | grep subtitles
```

MoviesWorkshop refuses subtitle work when this filter is unavailable because continuing would fail late in a long encode.

## NVENC encoder shown but unusable

An FFmpeg build can advertise NVENC even when the driver or GPU is unavailable. Check:

```bash
nvidia-smi -L
ffmpeg -hide_banner -h encoder=hevc_nvenc
```

Update the NVIDIA driver through the operating system or choose CPU encoding. MoviesWorkshop requires both successful `nvidia-smi` discovery and the selected FFmpeg encoder before offering GPU mode.

## Python virtual environment fails on Debian/Ubuntu

Install the venv component and rerun the installer:

```bash
sudo apt-get update
sudo apt-get install -y python3-venv
./scripts/install.sh
```

## Uninstall

Delete the cloned repository and its `.venv`. FFmpeg and Python are system tools and are not removed automatically because other applications may depend on them. Use the same package manager that installed them if you intentionally want to remove them.
