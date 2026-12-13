from typing import TYPE_CHECKING

import httpx2
import pytest

from bacon.client import API_URL, ApiError, fetch
from bacon.domain import BaconQuery, TextType


if TYPE_CHECKING:
    from .conftest import Handler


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
    handler: Handler = lambda _request: httpx2.Response(status)  # noqa: E731

    with pytest.raises(ApiError, match=str(status)):
        fetch(BaconQuery(), transport=httpx2.MockTransport(handler))


def test_fetch_raises_on_transport_failure() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        msg = "boom"
        raise httpx2.ConnectError(msg, request=request)

    with pytest.raises(ApiError, match="Could not reach"):
        fetch(BaconQuery(), transport=httpx2.MockTransport(handler))
