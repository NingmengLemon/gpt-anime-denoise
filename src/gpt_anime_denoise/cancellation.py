"""Cancellation hook shared by long-running image operations."""

from collections.abc import Callable

StopCheck = Callable[[], bool] | None


class Cancelled(Exception):
    """Raised when the optional stop() callback asks a long step to give up early."""


def check_cancelled(stop: StopCheck) -> None:
    if stop is not None and stop():
        raise Cancelled
