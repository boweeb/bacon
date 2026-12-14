"""Command line entry point."""

import logging
import sys
from typing import Annotated

import typer
from rich.console import Console
from rich.traceback import install as rich_traceback_install

from bacon import __version__
from bacon.cli.logging_config import configure_logging
from bacon.client import ApiError, fetch
from bacon.domain import BaconQuery, OutputFormat, TextType
from bacon.sanitize import strip_control


LOG = logging.getLogger(__name__)

app = typer.Typer(
    add_completion=False,
    context_settings={"help_option_names": ["-h", "--help"], "max_content_width": 120},
)


def _version_callback(*, value: bool) -> None:
    if value:
        typer.echo(f"bacon {__version__}")
        raise typer.Exit


@app.command()
def root(  # noqa: PLR0913  # one parameter per CLI option
    *,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", envvar="BACON_VERBOSE", help="Show debug logs.")] = False,
    type_: Annotated[
        TextType,
        typer.Option(
            "--type",
            "-t",
            envvar="BACON_TYPE",
            help=(
                '"all-meat" for meat only or "meat-and-filler" for meat mixed with miscellaneous "lorem ipsum" filler.'
            ),
        ),
    ] = TextType.MEAT_AND_FILLER,
    paras: Annotated[
        int,
        typer.Option("--paras", "-p", envvar="BACON_PARAS", min=1, help="Optional number of paragraphs."),
    ] = 1,
    sentences: Annotated[
        int,
        typer.Option(
            "--sentences",
            "-s",
            envvar="BACON_SENTENCES",
            min=0,
            help='Number of sentences (overrides "paras").',
        ),
    ] = 0,
    lorem: Annotated[
        bool,
        typer.Option(
            "--lorem/--no-lorem",
            "-l/-n",
            envvar="BACON_LOREM",
            help='Start the first paragraph with "Bacon ipsum dolor sit amet".',
        ),
    ] = True,
    format_: Annotated[
        OutputFormat,
        typer.Option("--format", "-f", envvar="BACON_FORMAT", help="Format of returned payload."),
    ] = OutputFormat.TEXT,
    _version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Bacon Ipsum API Client."""
    configure_logging(verbose=verbose)

    query = BaconQuery(type=type_, paras=paras, sentences=sentences, lorem=lorem, format=format_)
    try:
        content = fetch(query)
    except ApiError as exc:
        LOG.error("%s", exc)  # noqa: TRY400  # a traceback is noise for an expected failure
        raise typer.Exit(code=1) from exc

    typer.echo(strip_control(content))


def main() -> None:
    """Console script entry point."""
    rich_traceback_install(console=Console(file=sys.stderr))
    app()


if __name__ == "__main__":
    main()  # pragma: no cover
