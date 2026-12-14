"""Domain model for Bacon Ipsum requests; pure, no IO."""

from dataclasses import dataclass
from enum import StrEnum


type Params = dict[str, str | int]


class TextType(StrEnum):
    """Kind of text to generate."""

    ALL_MEAT = "all-meat"
    MEAT_AND_FILLER = "meat-and-filler"


class OutputFormat(StrEnum):
    """Format of the returned payload."""

    JSON = "json"
    TEXT = "text"
    HTML = "html"


@dataclass(frozen=True, slots=True)
class BaconQuery:
    """What to ask the Bacon Ipsum API for.

    Attributes:
        type: Kind of text to generate.
        paras: Number of paragraphs; ignored when `sentences` is non-zero.
        sentences: Number of sentences; zero means "use `paras`".
        lorem: Start the first paragraph with "Bacon ipsum dolor sit amet".
        format: Format of the returned payload.
    """

    type: TextType = TextType.MEAT_AND_FILLER
    paras: int = 1
    sentences: int = 0
    lorem: bool = True
    format: OutputFormat = OutputFormat.TEXT

    def __post_init__(self) -> None:
        """Enforce count invariants so invalid queries fail at construction.

        Raises:
            ValueError: `paras` is below 1 or `sentences` is negative.
        """
        if self.paras < 1:
            msg = f"paras must be at least 1, got {self.paras}"
            raise ValueError(msg)
        if self.sentences < 0:
            msg = f"sentences must not be negative, got {self.sentences}"
            raise ValueError(msg)

    def to_params(self) -> Params:
        """Encode as API query parameters; `sentences` overrides `paras`.

        Returns:
            Query parameters for the API.
        """
        params: Params = {"type": str(self.type), "format": str(self.format)}
        if self.sentences:
            params["sentences"] = self.sentences
        else:
            params["paras"] = self.paras
        if self.lorem:
            params["start-with-lorem"] = 1
        return params
