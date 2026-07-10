from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path


def open_with_default_application(path: Path) -> bool:
    try:
        if os.name == "nt":
            os.startfile(path)  # type: ignore[attr-defined]
            return True
        command = "open" if platform.system() == "Darwin" else "xdg-open"
        executable = shutil.which(command)
        if not executable:
            return False
        subprocess.Popen(
            [executable, str(path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except OSError:
        return False


def available_bytes(path: Path) -> int:
    return shutil.disk_usage(path).free
