"""Neutralize terminal control sequences in untrusted text."""

import re


_CONTROL = re.compile(
    r"""
    (?:\x1b\]|\x9d) .*? (?:\x07|\x1b\\|\x9c|\Z)   # OSC, up to BEL / ST (or end if unterminated)
    | (?:\x1b[PX^_]|[\x90\x98\x9e\x9f]) .*? (?:\x1b\\|\x9c|\Z)   # DCS, SOS, PM, APC: up to ST only
    | (?:\x1b\[|\x9b) [\x30-\x3f]* [\x20-\x2f]* [\x40-\x7e]?   # CSI: params, intermediates, final byte
    | \x1b [\x20-\x2f]* [\x30-\x7e]?   # other ESC sequences, including a bare ESC
    | [\x00-\x08\x0b-\x1f\x7f-\x9f]   # remaining C0, DEL, and C1 controls (keeps \t and \n)
    """,
    re.DOTALL | re.VERBOSE,
)


def strip_control(text: str) -> str:
    r"""Remove terminal control characters and escape sequences, keeping newlines and tabs.

    Args:
        text: Untrusted text.

    Returns:
        The text with OSC, DCS, SOS, PM, APC, CSI, and other escape sequences and all C0, DEL, and C1 controls
        removed, except `\n` and `\t`. Carriage returns are removed. An unterminated string sequence (OSC, DCS,
        SOS, PM, APC) drops the rest of the text, and a stray ESC also consumes the character after it when that
        character could continue an escape sequence (0x30 to 0x7e).
    """
    return _CONTROL.sub("", text)
