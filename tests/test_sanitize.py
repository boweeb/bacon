import pytest
from hypothesis import given
from hypothesis import strategies as st

from bacon.sanitize import strip_control


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("\x1b[31mred\x1b[0m", "red"),
        ("\x1b[1;38;5;196mbold\x1b[m", "bold"),
        ("a\x1b]0;title\x07b", "ab"),
        ("a\x1b]0;title\x1b\\b", "ab"),
        ("\x1b]8;;http://evil\x1b\\link\x1b]8;;\x1b\\", "link"),
        ("a\x1b]0;unterminated", "a"),
        ("a\x9d0;title\x9cb", "ab"),
        ("a\x1bb", "a"),
        ("a\x1b", "a"),
        ("a\x9b31mb", "ab"),
        ("a\x00b\x07c\x7fd\x85e", "abcde"),
        ("one\r\ntwo\rthree", "one\ntwothree"),
        ("a\tb\nc", "a\tb\nc"),
        ("naïve 🥓 café", "naïve 🥓 café"),
        ("a\x1bPq;data\x1b\\b", "ab"),
        ("a\x90q;data\x9cb", "ab"),
        ("a\x1b_Gpayload\x1b\\b", "ab"),
        ("a\x1b^pm\x1b\\b\x1bXsos\x9cc", "abc"),
        ("a\x1bPq;data\x07b", "a"),
        ("a\x1b]0;x\x1b]0;y\x07b", "ab"),
        ("a\x1b]0;\x1b[31mx\x07b", "ab"),
        ("\x1b\x00[31m", "[31m"),
        ("", ""),
    ],
)
def test_strip_control(raw: str, expected: str) -> None:
    assert strip_control(raw) == expected


@given(st.text())
def test_no_controls_remain(text: str) -> None:
    result = strip_control(text)

    assert not any(ch not in "\n\t" and (ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F) for ch in result)


@given(st.text(alphabet=st.characters(codec="latin-1") | st.sampled_from("[]\\;"), max_size=40))
def test_idempotent(text: str) -> None:
    once = strip_control(text)

    assert strip_control(once) == once


@given(st.text(alphabet=st.characters(exclude_categories=["Cc"])))
def test_identity_without_control_chars(text: str) -> None:
    assert strip_control(text) == text


@given(st.text())
def test_never_grows(text: str) -> None:
    assert len(strip_control(text)) <= len(text)
