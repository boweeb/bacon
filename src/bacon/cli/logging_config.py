"""Logging configuration; nothing here has side effects until `configure_logging` is called."""

import logging.config
import os
import sys
from typing import TYPE_CHECKING, Any, override

from rich.console import Console

from bacon.sanitize import strip_control


if TYPE_CHECKING:
    from collections.abc import Mapping


TRUTHY = frozenset({"1", "t", "true", "y", "yes"})


class StripControlFilter(logging.Filter):
    """Neutralize terminal control sequences in log messages, which may embed server-controlled text."""

    @override
    def filter(self, record: logging.LogRecord) -> bool:
        """Replace the record's message with its rendered, sanitized form."""
        record.msg = strip_control(record.getMessage())
        record.args = None
        return True


def _is_truthy(environ: Mapping[str, str], name: str) -> bool:
    return environ.get(name, "").lower() in TRUTHY


def build_log_config(*, verbose: bool, environ: Mapping[str, str], console: Console) -> dict[str, Any]:
    """Compose a `logging.config.dictConfig` dictionary. Logs always go to stderr.

    Args:
        verbose: Enable debug logs (like `BACON_DEBUG`).
        environ: Environment variables; `BACON_DEBUG` forces debug level and `BACON_DEV` selects the "rich" handler.
        console: Rich console (bound to stderr) used by the "rich" handler.

    Returns:
        Logging configuration dictionary.
    """
    level = "DEBUG" if verbose or _is_truthy(environ, "BACON_DEBUG") else "INFO"
    handler = "rich" if _is_truthy(environ, "BACON_DEV") else "console"
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "simple": {"format": "[{levelname}] {message}", "style": "{"},
            # A blank datefmt hides the date/time column.
            "rich_fmt": {"format": "%(message)s <%(name)s.%(funcName)s()>", "datefmt": " "},
        },
        "filters": {"strip_control": {"()": StripControlFilter}},
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": level,
                "formatter": "simple",
                "filters": ["strip_control"],
                "stream": sys.stderr,
            },
            "rich": {
                "class": "rich.logging.RichHandler",
                "level": level,
                "formatter": "rich_fmt",
                "filters": ["strip_control"],
                "console": console,
            },
        },
        "loggers": {
            # Keep HTTP library chatter out of the debug output.
            "httpx2": {"level": "WARNING", "propagate": True},
            "httpcore2": {"level": "WARNING", "propagate": True},
        },
        "root": {"level": level, "handlers": [handler]},
    }


def configure_logging(*, verbose: bool) -> None:
    """Apply the logging configuration for the current process environment."""
    console = Console(file=sys.stderr, log_time=False)
    logging.config.dictConfig(build_log_config(verbose=verbose, environ=os.environ, console=console))
