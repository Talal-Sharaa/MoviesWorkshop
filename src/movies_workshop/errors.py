class MoviesWorkshopError(Exception):
    """An expected, user-facing MoviesWorkshop failure."""


class DependencyError(MoviesWorkshopError):
    """A required runtime dependency is missing or unusable."""


class MediaProbeError(MoviesWorkshopError):
    """FFprobe could not read the input media."""


class EncodingError(MoviesWorkshopError):
    """FFmpeg failed or produced an invalid output."""


class UserCancelled(MoviesWorkshopError):
    """The user intentionally cancelled the workflow."""
