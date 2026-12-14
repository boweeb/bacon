from collections.abc import Callable

import httpx2
import pytest
from typer.testing import CliRunner

from bacon import __version__
from bacon.cli.entry import app

from .conftest import Handler


runner = CliRunner()

type StubApi = Callable[[Handler], None]


def test_version() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.stdout.strip() == f"bacon {__version__}"


def test_help_lists_options() -> None:
    result = runner.invoke(app, ["-h"])

    assert result.exit_code == 0
    for option in ("--type", "--paras", "--sentences", "--lorem", "--no-lorem", "--format", "--verbose"):
        assert option in result.stdout


def test_default_run_prints_body_to_stdout(stub_api: StubApi) -> None:
    stub_api(lambda _request: httpx2.Response(200, text="Bacon ipsum."))

    result = runner.invoke(app, [])

    assert result.exit_code == 0
    assert result.stdout == "Bacon ipsum.\n"


def test_control_sequences_stripped_from_output(stub_api: StubApi) -> None:
    stub_api(lambda _request: httpx2.Response(200, text="\x1b[31mred\x1b[0m \x1b]0;pwn\x07text"))

    result = runner.invoke(app, [])

    assert result.exit_code == 0
    assert result.stdout == "red text\n"


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["-p", "3"], {"paras": "3", "type": "meat-and-filler", "format": "text", "start-with-lorem": "1"}),
        (
            ["-s", "4", "-p", "3"],
            {"sentences": "4", "type": "meat-and-filler", "format": "text", "start-with-lorem": "1"},
        ),
        (["-t", "all-meat", "-n", "-f", "json"], {"paras": "1", "type": "all-meat", "format": "json"}),
    ],
)
def test_options_map_to_query(stub_api: StubApi, args: list[str], expected: dict[str, str]) -> None:
    seen: list[dict[str, str]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(dict(request.url.params))
        return httpx2.Response(200, text="[]")

    stub_api(handler)

    result = runner.invoke(app, args)

    assert result.exit_code == 0
    assert seen == [expected]


@pytest.mark.parametrize(
    ("env", "args", "expected"),
    [
        (("BACON_TYPE", "all-meat"), [], {"type": "all-meat"}),
        (("BACON_FORMAT", "html"), [], {"format": "html"}),
        (("BACON_PARAS", "5"), [], {"paras": "5"}),
        (("BACON_SENTENCES", "7"), [], {"sentences": "7"}),
        (("BACON_LOREM", "false"), [], {"start-with-lorem": None}),
        (("BACON_LOREM", "true"), [], {"start-with-lorem": "1"}),
        (("BACON_PARAS", "5"), ["-p", "2"], {"paras": "2"}),
        (("BACON_TYPE", "all-meat"), ["-t", "meat-and-filler"], {"type": "meat-and-filler"}),
        (("BACON_LOREM", "false"), ["--lorem"], {"start-with-lorem": "1"}),
    ],
)
def test_env_var_sets_option_and_cli_flag_wins(
    stub_api: StubApi,
    monkeypatch: pytest.MonkeyPatch,
    env: tuple[str, str],
    args: list[str],
    expected: dict[str, str | None],
) -> None:
    seen: list[dict[str, str]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(dict(request.url.params))
        return httpx2.Response(200, text="x")

    stub_api(handler)
    monkeypatch.setenv(*env)

    result = runner.invoke(app, args)

    assert result.exit_code == 0
    (params,) = seen
    # A None expectation means the parameter must be absent.
    assert {key: params.get(key) for key in expected} == expected


def test_bacon_verbose_env_enables_debug(stub_api: StubApi, monkeypatch: pytest.MonkeyPatch) -> None:
    stub_api(lambda _request: httpx2.Response(200, text="x"))
    monkeypatch.setenv("BACON_VERBOSE", "1")

    result = runner.invoke(app, [])

    assert result.exit_code == 0
    assert result.stdout == "x\n"
    assert "[DEBUG]" in result.stderr


def test_http_error_exits_nonzero_with_log_on_stderr(stub_api: StubApi) -> None:
    stub_api(lambda _request: httpx2.Response(500, text="nope"))

    result = runner.invoke(app, [])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "HTTP 500" in result.stderr


def test_verbose_emits_debug_logs_on_stderr(stub_api: StubApi) -> None:
    stub_api(lambda _request: httpx2.Response(200, text="x"))

    result = runner.invoke(app, ["-v"])

    assert result.exit_code == 0
    assert result.stdout == "x\n"
    assert "[DEBUG]" in result.stderr


def test_not_verbose_hides_debug_logs(stub_api: StubApi) -> None:
    stub_api(lambda _request: httpx2.Response(200, text="x"))

    result = runner.invoke(app, [])

    assert "[DEBUG]" not in result.stderr


def test_bacon_debug_env_enables_debug(stub_api: StubApi, monkeypatch: pytest.MonkeyPatch) -> None:
    stub_api(lambda _request: httpx2.Response(200, text="x"))
    monkeypatch.setenv("BACON_DEBUG", "1")

    result = runner.invoke(app, [])

    assert "[DEBUG]" in result.stderr


@pytest.mark.parametrize("args", [["-p", "0"], ["-t", "bogus"], ["-f", "xml"]])
def test_invalid_options_rejected(args: list[str]) -> None:
    assert runner.invoke(app, args).exit_code == 2


def test_log_output_has_control_sequences_stripped(stub_api: StubApi) -> None:
    stub_api(
        lambda _request: httpx2.Response(200, headers={"Content-Type": "text/plain\x1b]0;pwn\x07\x1b[31m"}, text="x")
    )

    result = runner.invoke(app, ["-v"])

    assert result.exit_code == 0
    assert "Content-Type: text/plain" in result.stderr
    assert "\x1b" not in result.stderr
