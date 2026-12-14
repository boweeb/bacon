from types import SimpleNamespace
from typing import TYPE_CHECKING, override

import httpx2
import pytest

from bacon.client import API_URL, ApiError, fetch
from bacon.domain import BaconQuery, TextType


if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from .conftest import Handler


def _respond(response_factory: Callable[[], httpx2.Response]) -> Handler:
    """Build a handler that ignores the request and returns a fresh response."""

    def handler(_request: httpx2.Request) -> httpx2.Response:
        return response_factory()

    return handler


def test_fetch_returns_body_and_sends_query() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, text="Bacon ipsum dolor sit amet.")

    query = BaconQuery(type=TextType.ALL_MEAT, paras=2, lorem=False)
    body = fetch(query, transport=httpx2.MockTransport(handler))

    assert body == "Bacon ipsum dolor sit amet."
    (request,) = seen
    assert str(request.url).startswith(API_URL)
    assert dict(request.url.params) == {"type": "all-meat", "format": "text", "paras": "2"}


def test_fetch_follows_redirects() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/moved":
            return httpx2.Response(200, text="final body")
        return httpx2.Response(302, headers={"Location": "https://baconipsum.com/moved"})

    assert fetch(BaconQuery(), transport=httpx2.MockTransport(handler)) == "final body"


@pytest.mark.parametrize("status", [400, 404, 500, 503])
def test_fetch_raises_on_error_status(status: int) -> None:
    handler = _respond(lambda: httpx2.Response(status))

    with pytest.raises(ApiError, match=str(status)):
        fetch(BaconQuery(), transport=httpx2.MockTransport(handler))


def test_fetch_raises_on_transport_failure() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        msg = "boom"
        raise httpx2.ConnectError(msg, request=request)

    with pytest.raises(ApiError, match="Could not reach"):
        fetch(BaconQuery(), transport=httpx2.MockTransport(handler))


def _stream(chunks: list[bytes]) -> httpx2.SyncByteStream:
    class Chunks(httpx2.SyncByteStream):
        @override
        def __iter__(self) -> Iterator[bytes]:
            yield from chunks

    return Chunks()


def test_fetch_rejects_declared_length_over_cap() -> None:
    handler: Handler = _respond(
        lambda: httpx2.Response(200, headers={"Content-Length": "100"}, content=b"x" * 100),
    )

    with pytest.raises(ApiError, match="byte limit"):
        fetch(BaconQuery(), max_bytes=99, transport=httpx2.MockTransport(handler))


def test_fetch_ignores_malformed_content_length() -> None:
    handler: Handler = _respond(lambda: httpx2.Response(200, headers={"Content-Length": "abc"}, content=b"ok"))

    assert fetch(BaconQuery(), transport=httpx2.MockTransport(handler)) == "ok"


def test_fetch_rejects_streamed_body_over_cap_without_length() -> None:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        response = httpx2.Response(200, stream=_stream([b"x" * 60, b"y" * 60]))
        assert "Content-Length" not in response.headers
        return response

    with pytest.raises(ApiError, match="byte limit"):
        fetch(BaconQuery(), max_bytes=100, transport=httpx2.MockTransport(handler))


def test_fetch_accepts_body_exactly_at_cap() -> None:
    handler: Handler = _respond(lambda: httpx2.Response(200, stream=_stream([b"x" * 50, b"y" * 50])))

    assert fetch(BaconQuery(), max_bytes=100, transport=httpx2.MockTransport(handler)) == "x" * 50 + "y" * 50


def test_fetch_error_status_checked_before_body() -> None:
    handler: Handler = _respond(lambda: httpx2.Response(500, content=b"x" * 500))

    with pytest.raises(ApiError, match="HTTP 500"):
        fetch(BaconQuery(), max_bytes=10, transport=httpx2.MockTransport(handler))


def test_fetch_unknown_charset_falls_back_to_utf8() -> None:
    headers = {"Content-Type": "text/plain; charset=bogus-charset"}
    handler: Handler = _respond(lambda: httpx2.Response(200, headers=headers, content="café".encode()))

    assert fetch(BaconQuery(), transport=httpx2.MockTransport(handler)) == "café"


def test_fetch_enforces_overall_deadline_between_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    monkeypatch.setattr("bacon.client.time", SimpleNamespace(monotonic=lambda: now[0]))

    class Slow(httpx2.SyncByteStream):
        @override
        def __iter__(self) -> Iterator[bytes]:
            for _ in range(5):
                now[0] += 10.0  # each chunk "takes" 10 s
                yield b"x"

    handler: Handler = _respond(lambda: httpx2.Response(200, stream=Slow()))

    with pytest.raises(ApiError, match="deadline"):
        fetch(BaconQuery(), deadline=25.0, transport=httpx2.MockTransport(handler))


def test_fetch_enforces_deadline_after_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    monkeypatch.setattr("bacon.client.time", SimpleNamespace(monotonic=lambda: now[0]))

    def handler(_request: httpx2.Request) -> httpx2.Response:
        now[0] += 31.0
        return httpx2.Response(200, text="late")

    with pytest.raises(ApiError, match="deadline"):
        fetch(BaconQuery(), transport=httpx2.MockTransport(handler))


def test_fetch_enforces_deadline_across_redirects(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    monkeypatch.setattr("bacon.client.time", SimpleNamespace(monotonic=lambda: now[0]))
    hops: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        hops.append(request.url.path)
        now[0] += 12.0  # each hop "takes" 12 s
        return httpx2.Response(302, headers={"Location": f"https://baconipsum.com/hop{len(hops)}"})

    with pytest.raises(ApiError, match="deadline"):
        fetch(BaconQuery(), deadline=30.0, transport=httpx2.MockTransport(handler))

    assert len(hops) == 3  # stopped at the hop that crossed the deadline, not after the redirect cap


def test_fetch_caps_redirects() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(302, headers={"Location": str(request.url.copy_with(path="/again"))})

    with pytest.raises(ApiError, match="Could not reach"):
        fetch(BaconQuery(), transport=httpx2.MockTransport(handler))


def test_fetch_requests_identity_encoding() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, text="ok")

    fetch(BaconQuery(), transport=httpx2.MockTransport(handler))

    (request,) = seen
    assert request.headers["Accept-Encoding"] == "identity"
