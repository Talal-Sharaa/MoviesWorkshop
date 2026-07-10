# Contributing to MoviesWorkshop

Thank you for improving MoviesWorkshop. Changes should preserve predictable output, cross-platform behavior, and the principle that user media remains local.

## Before opening an issue

- Run `movies-workshop doctor` and include its non-sensitive capability results.
- Search existing issues for the operating system, FFmpeg encoder, or subtitle format involved.
- Do not upload copyrighted movies, private subtitles, access tokens, or personally identifying media metadata.
- Reduce reproducible media cases to a short, legally shareable synthetic clip whenever possible.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
ruff check .
pytest --cov
python -m build
```

On Windows, activate with `.venv\Scripts\Activate.ps1`.

## Pull requests

1. Fork the repository and create a focused branch.
2. Add or update tests for behavior changes.
3. Keep external runtime dependencies optional unless the change cannot reasonably use the standard library.
4. Build FFmpeg commands as argument lists; never interpolate a shell command.
5. Preserve Windows, macOS, and Linux path safety.
6. Update the README, architecture notes, dependency guide, and changelog when relevant.
7. Run Ruff, the full test suite, and the package build locally.
8. Explain user impact, validation, and any compatibility change in the pull request.

## Style

- Support Python 3.10 and newer.
- Use type hints on public functions and workflow boundaries.
- Keep calculations in pure functions so they remain directly testable.
- Turn expected operational failures into concise `MoviesWorkshopError` messages.
- Avoid silent fallbacks that change codec, engine, audio, target size, or output location.

## Testing media behavior

Tests committed to the repository must use generated or freely licensed fixtures. A test must not require a GPU. Hardware-specific behavior should be unit-tested through capability and command construction boundaries, with optional manual evidence described in the pull request.

## Reporting security problems

Do not open a public issue for a security vulnerability. Follow [SECURITY.md](SECURITY.md).
