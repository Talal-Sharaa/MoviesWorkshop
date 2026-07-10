from movies_workshop.console import clean_pasted_path


def test_clean_pasted_path_removes_quotes_and_common_escapes() -> None:
    assert (
        clean_pasted_path(r"'/home/me/My\ Movie\ \(2026\).mkv'") == "/home/me/My Movie (2026).mkv"
    )


def test_clean_pasted_path_preserves_unquoted_windows_path() -> None:
    assert clean_pasted_path(r"C:\Movies\Film.mkv") == r"C:\Movies\Film.mkv"
