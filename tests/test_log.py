import io
import logging

import pytest

from geosync import log


class Stderr(io.StringIO):
    def __init__(self, terminal: bool) -> None:
        super().__init__()
        self.terminal = terminal

    def isatty(self) -> bool:
        return self.terminal


@pytest.mark.parametrize(
    ("terminal", "no_color", "start"),
    [
        (True, "", "\033[38;5;248mTIME\033[0m [\033[31mERROR\033[0m]"),
        (True, "1", "TIME [ERROR]"),
        (False, "", "TIME [ERROR]"),
    ],
)
def test_time_and_level_are_colored_only_in_a_terminal(
    monkeypatch: pytest.MonkeyPatch, terminal: bool, no_color: str, start: str
) -> None:
    stderr = Stderr(terminal)
    monkeypatch.setattr("sys.stderr", stderr)
    monkeypatch.setenv("NO_COLOR", no_color)
    monkeypatch.setattr(log, "LOG_FORMAT", "%(asctime)s [%(levelname)s] %(message)s")
    monkeypatch.setattr(logging.Formatter, "formatTime", lambda *args: "TIME")
    # basicConfig() does nothing if the root logger has handlers, like pytest's.
    monkeypatch.setattr(logging.getLogger(), "handlers", [])

    log.configure_logging(log.LogLevel.WARNING)
    log.Logger("geosync.test").error("an ERROR here")
    assert stderr.getvalue() == f"{start} an ERROR here\n"
