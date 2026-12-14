"""HTTP access to the Bacon Ipsum API."""

import logging
import time
from typing import TYPE_CHECKING

import httpx2


if TYPE_CHECKING:
    from bacon.domain import BaconQuery


LOG = logging.getLogger(__name__)

API_URL = "https://baconipsum.com/api/"
DEFAULT_TIMEOUT = 10.0  # seconds, per phase
DEFAULT_DEADLINE = 30.0  # seconds, whole request
MAX_RESPONSE_BYTES = 1_048_576
MAX_REDIRECTS = 5


class ApiError(Exception):
    """The API could not be reached or returned an unusable response."""


def _declared_length(response: httpx2.Response) -> int | None:
    """Return the Content-Length header as an int, or None if absent or malformed."""
    try:
        return int(response.headers["Content-Length"])
    except KeyError, ValueError:
        return None


def _decode(response: httpx2.Response, body: bytes) -> str:
    """Decode the body using the response charset, falling back to UTF-8."""
    try:
        return body.decode(response.encoding or "utf-8", errors="replace")
    except LookupError:  # the server named a charset Python does not know
        return body.decode("utf-8", errors="replace")


def fetch(
    query: BaconQuery,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    deadline: float = DEFAULT_DEADLINE,
    max_bytes: int = MAX_RESPONSE_BYTES,
    transport: httpx2.BaseTransport | None = None,
) -> str:
    """Request text from the API.

    Args:
        query: What to ask for.
        timeout: Timeout in seconds for each phase of the request.
        deadline: Overall limit in seconds for the whole request (connect, redirects, and body). It is checked on each
            response hop (including redirects) and between body chunks, so a single stalled read can overrun it by up
            to `timeout`, so the limit is soft ("about 30 s" by default).
        max_bytes: Largest response body to accept, in bytes.
        transport: Alternate HTTP transport (primarily for tests).

    Returns:
        The response body, decoded.

    Raises:
        ApiError: The request failed, exceeded the deadline or size limit, or the API answered with a non-2xx status.
    """
    params = query.to_params()
    LOG.debug("Query: %s", params)
    expires = time.monotonic() + deadline

    def check_deadline() -> None:
        if time.monotonic() > expires:
            msg = f"API request exceeded the {deadline:g}s overall deadline"
            raise ApiError(msg)

    def too_large() -> ApiError:
        return ApiError(f"API response exceeded the {max_bytes} byte limit")

    try:
        # requests followed redirects by default; httpx2 does not.
        # The hook runs for every hop, so a redirect chain cannot outlive the deadline; an ApiError raised in it is
        # not an httpx2.HTTPError and propagates unwrapped.
        with (
            httpx2.Client(
                timeout=timeout,
                transport=transport,
                follow_redirects=True,
                max_redirects=MAX_REDIRECTS,
                event_hooks={"response": [lambda _response: check_deadline()]},
            ) as client,
            # Ask for uncompressed text so max_bytes bounds the bytes we read, not a decompressed bomb.
            client.stream("GET", API_URL, params=params, headers={"Accept-Encoding": "identity"}) as response,
        ):
            check_deadline()
            LOG.debug("URL: %s", response.url)
            LOG.debug("Content-Type: %s", response.headers.get("Content-Type"))
            LOG.debug("Status Code: %s", response.status_code)

            if not response.is_success:
                msg = f"API endpoint returned HTTP {response.status_code}"
                raise ApiError(msg)

            declared = _declared_length(response)
            if declared is not None and declared > max_bytes:
                raise too_large()

            body = bytearray()
            for chunk in response.iter_bytes():
                check_deadline()
                body += chunk
                if len(body) > max_bytes:
                    raise too_large()
            check_deadline()
            return _decode(response, bytes(body))
    except httpx2.HTTPError as exc:
        msg = f"Could not reach the API endpoint: {exc!r}"
        raise ApiError(msg) from exc
