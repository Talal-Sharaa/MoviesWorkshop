from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .console import Console
from .errors import DependencyError


@dataclass(frozen=True)
class InstallRecipe:
    manager: str
    command: tuple[str, ...]
    requires_elevation: bool = False


def elevated(command: tuple[str, ...]) -> tuple[str, ...]:
    if os.name == "nt" or getattr(os, "geteuid", lambda: 1)() == 0:
        return command
    sudo = shutil.which("sudo")
    if not sudo:
        raise DependencyError(
            "Installing FFmpeg requires administrator access, but sudo was not found."
        )
    return (sudo, *command)


def choose_install_recipe(system: str | None = None) -> InstallRecipe | None:
    system = system or platform.system()
    if system == "Windows":
        if shutil.which("winget"):
            return InstallRecipe(
                "winget",
                (
                    "winget",
                    "install",
                    "--id",
                    "Gyan.FFmpeg",
                    "--exact",
                    "--accept-package-agreements",
                    "--accept-source-agreements",
                ),
            )
        if shutil.which("choco"):
            return InstallRecipe("Chocolatey", ("choco", "install", "ffmpeg", "-y"))
        if shutil.which("scoop"):
            return InstallRecipe("Scoop", ("scoop", "install", "ffmpeg"))
        return None

    if system == "Darwin":
        if shutil.which("brew"):
            return InstallRecipe("Homebrew", ("brew", "install", "ffmpeg"))
        if shutil.which("port"):
            return InstallRecipe("MacPorts", ("port", "install", "ffmpeg"), True)
        return None

    if system == "Linux":
        recipes = (
            (
                "apt-get",
                ("apt-get", "update"),
                ("apt-get", "install", "-y", "ffmpeg", "fontconfig"),
            ),
            ("dnf", (), ("dnf", "install", "-y", "ffmpeg", "fontconfig")),
            ("pacman", (), ("pacman", "-S", "--needed", "--noconfirm", "ffmpeg", "fontconfig")),
            ("zypper", (), ("zypper", "--non-interactive", "install", "ffmpeg", "fontconfig")),
            ("apk", (), ("apk", "add", "ffmpeg", "fontconfig")),
        )
        for manager, prefix, install in recipes:
            if shutil.which(manager):
                command = (*prefix, "&&", *install) if prefix else install
                return InstallRecipe(manager, command, True)
    return None


def run_install_recipe(recipe: InstallRecipe, console: Console) -> None:
    console.info(f"Installing FFmpeg with {recipe.manager}...")
    command = recipe.command
    # apt-get needs two commands. Keep shell=False for every other recipe.
    if "&&" in command:
        split = command.index("&&")
        first = elevated(command[:split])
        second = elevated(command[split + 1 :])
        subprocess.run(first, check=True)
        subprocess.run(second, check=True)
    else:
        subprocess.run(elevated(command) if recipe.requires_elevation else command, check=True)


def discover_binary(name: str, explicit: str | None = None) -> Path | None:
    if explicit:
        path = Path(explicit).expanduser()
        return path.resolve() if path.is_file() else None
    found = shutil.which(name)
    return Path(found).resolve() if found else None


def refresh_windows_path() -> None:
    if os.name != "nt":
        return
    paths = [os.environ.get("PATH", "")]
    for scope in ("Machine", "User"):
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"[Environment]::GetEnvironmentVariable('Path','{scope}')",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.stdout.strip():
            paths.append(result.stdout.strip())
    os.environ["PATH"] = os.pathsep.join(paths)
