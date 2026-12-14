import logging
import logging.config

import pytest
from hypothesis import given
from hypothesis import strategies as st
from rich.console import Console

from bacon.cli.logging_config import TRUTHY, build_log_config, configure_logging


console = Console()


@pytest.mark.parametrize(
    ("verbose", "environ", "level", "handler"),
    [
        (False, {}, "INFO", "console"),
        (True, {}, "DEBUG", "console"),
        (False, {"BACON_DEBUG": "yes"}, "DEBUG", "console"),
        (False, {"BACON_DEBUG": "no"}, "INFO", "console"),
        (False, {"BACON_DEV": "1"}, "INFO", "rich"),
        (True, {"BACON_DEV": "true", "BACON_DEBUG": "0"}, "DEBUG", "rich"),
    ],
)
def test_build_log_config(*, verbose: bool, environ: dict[str, str], level: str, handler: str) -> None:
    config = build_log_config(verbose=verbose, environ=environ, console=console)

    assert config["root"]["handlers"] == [handler]
    assert config["handlers"][handler]["level"] == level


@given(value=st.sampled_from(sorted(TRUTHY)).map(lambda s: s.swapcase()))
def test_truthy_is_case_insensitive(value: str) -> None:
    config = build_log_config(verbose=False, environ={"BACON_DEBUG": value}, console=console)

    assert config["handlers"]["console"]["level"] == "DEBUG"


def test_config_is_accepted_by_dictconfig_and_configure_twice_keeps_one_handler() -> None:
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    try:
        logging.config.dictConfig(build_log_config(verbose=True, environ={}, console=console))
        configure_logging(verbose=True)
        configure_logging(verbose=False)

        assert len(root.handlers) == 1
        assert root.level == logging.INFO
    finally:
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)


def test_root_level_follows_computed_level() -> None:
    config = build_log_config(verbose=True, environ={}, console=console)

    assert config["root"]["level"] == "DEBUG"
    assert build_log_config(verbose=False, environ={}, console=console)["root"]["level"] == "INFO"
