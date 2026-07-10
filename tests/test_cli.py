from movies_workshop.cli import build_parser, options_from_namespace


def test_run_parser_maps_automation_options() -> None:
    args = build_parser().parse_args(
        [
            "run",
            "--mode",
            "full",
            "--video",
            "movie.mkv",
            "--subtitle",
            "movie.srt",
            "--target-gb",
            "1.8",
            "--engine",
            "cpu",
            "--codec",
            "hevc",
            "--no-preview",
            "--yes",
        ]
    )
    options = options_from_namespace(args)

    assert options.mode == "full"
    assert options.target_gb == 1.8
    assert options.preview is False
    assert options.assume_yes is True
