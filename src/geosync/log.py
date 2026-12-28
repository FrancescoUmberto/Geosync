"""
Custom logger for geosync.

- LOG LEVEL is INFO by default. The environment variable GEOSYNC_LOG_LEVEL overrides
  it, and the ``level`` argument of ``Logger`` overrides both.
- LOG FORMAT (timestamp, level, logger name and message) is set by
  ``configure_logging()``. Call it once, from the application entry point (the CLI),
  not from library code, so programs that import the library keep their own format.
- COLORS: in a terminal the time and the level are colored, unless NO_COLOR is set.
"""

import logging
import os
import sys
from typing import Any

ENV_VAR = "GEOSYNC_LOG_LEVEL"
LOG_FORMAT = "%(asctime)s [%(levelname)2s] @ [%(name)2s] -- %(message)s"


class LogLevel:
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


LEVELS = frozenset(v for k, v in vars(LogLevel).items() if not k.startswith("_"))

# ANSI codes: dim, green, yellow, red, bold red.
COLORS = {
    LogLevel.DEBUG: "2",
    LogLevel.INFO: "32",
    LogLevel.WARNING: "33",
    LogLevel.ERROR: "31",
    LogLevel.CRITICAL: "1;31",
}
TIME_COLOR = "38;5;248"  # light gray, from the 256 colors: the same in any theme


class ColorFormatter(logging.Formatter):
    """Color the time and the level of each record."""

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        return _paint(super().formatTime(record, datefmt), TIME_COLOR)

    def formatMessage(self, record: logging.LogRecord) -> str:
        line = super().formatMessage(record)
        level = record.levelname
        return line.replace(level, _paint(level, COLORS.get(level, "0")), 1)


def _paint(text: str, color: str) -> str:
    return f"\033[{color}m{text}\033[0m"


def level_from_env() -> str:
    """The level in GEOSYNC_LOG_LEVEL, or INFO if it is unset or not a valid level."""
    level = os.getenv(ENV_VAR, LogLevel.INFO).upper()
    return level if level in LEVELS else LogLevel.INFO


def configure_logging(level: str | None = None) -> None:
    """Print log records to stderr with LOG_FORMAT. Call once, from the CLI."""
    handler = logging.StreamHandler()
    color = sys.stderr.isatty() and not os.getenv("NO_COLOR")
    handler.setFormatter((ColorFormatter if color else logging.Formatter)(LOG_FORMAT))
    logging.basicConfig(handlers=[handler], level=level or level_from_env())


class Logger:
    def __init__(self, name: str, level: str | None = None) -> None:
        """
        :param name: Logger name, usually ``__name__``.
        :param level: Fixed level; if None, it is read from GEOSYNC_LOG_LEVEL.
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level or level_from_env())

    def set_log_level_from_env(self) -> None:
        self.logger.setLevel(level_from_env())

    def _log(
        self, level: int, msg: str, args: tuple[object, ...], kwargs: dict[str, Any]
    ) -> None:
        # Skip this method and the public one that called it, so the record shows
        # the caller's file and line instead of log.py.
        kwargs["stacklevel"] = kwargs.get("stacklevel", 1) + 2
        self.logger.log(level, msg, *args, **kwargs)

    def debug(self, msg: str, *args: object, **kwargs: Any) -> None:
        self._log(logging.DEBUG, msg, args, kwargs)

    def info(self, msg: str, *args: object, **kwargs: Any) -> None:
        self._log(logging.INFO, msg, args, kwargs)

    def warning(self, msg: str, *args: object, **kwargs: Any) -> None:
        self._log(logging.WARNING, msg, args, kwargs)

    def error(self, msg: str, *args: object, **kwargs: Any) -> None:
        self._log(logging.ERROR, msg, args, kwargs)

    def critical(self, msg: str, *args: object, **kwargs: Any) -> None:
        self._log(logging.CRITICAL, msg, args, kwargs)
