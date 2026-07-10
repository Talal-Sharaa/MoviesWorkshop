import pytest

from movies_workshop import dependencies


@pytest.mark.parametrize(
    ("system", "available", "expected"),
    [
        ("Windows", {"winget"}, "winget"),
        ("Windows", {"choco"}, "Chocolatey"),
        ("Windows", {"scoop"}, "Scoop"),
        ("Darwin", {"brew"}, "Homebrew"),
        ("Darwin", {"port"}, "MacPorts"),
        ("Linux", {"apt-get"}, "apt-get"),
        ("Linux", {"dnf"}, "dnf"),
        ("Linux", {"pacman"}, "pacman"),
        ("Linux", {"zypper"}, "zypper"),
        ("Linux", {"apk"}, "apk"),
    ],
)
def test_selects_native_package_manager(
    monkeypatch: pytest.MonkeyPatch,
    system: str,
    available: set[str],
    expected: str,
) -> None:
    monkeypatch.setattr(
        dependencies.shutil,
        "which",
        lambda name: f"/bin/{name}" if name in available else None,
    )

    recipe = dependencies.choose_install_recipe(system)

    assert recipe is not None
    assert recipe.manager == expected


def test_returns_none_without_supported_manager(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dependencies.shutil, "which", lambda _name: None)

    assert dependencies.choose_install_recipe("Plan9") is None
