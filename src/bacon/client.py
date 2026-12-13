"""HTTP access to the Bacon Ipsum API."""

import logging
from typing import TYPE_CHECKING

import httpx2


if TYPE_CHECKING:
    from bacon.domain import BaconQuery


LOG = logging.getLogger(__name__)

API_URL = "https://baconipsum.com/api/"
DEFAULT_TIMEOUT = 10.0  # seconds


class ApiError(Exception):
    """The API could not be reached or returned an unusable response."""


def fetch(query: BaconQuery, *, timeout: float = DEFAULT_TIMEOUT, transport: httpx2.BaseTransport | None = None) -> str:
    """Request text from the API.

    Args:
        query: What to ask for.
        timeout: Timeout in seconds for each phase of the request.
        transport: Alternate HTTP transport (primarily for tests).

    Returns:
        The response body, verbatim.

    Raises:
        ApiError: The request failed or the API answered with a non-2xx status.
    """
    params = query.to_params()
    LOG.debug("Query: %s", params)
    try:
        # requests followed redirects by default; httpx2 does not.
        with httpx2.Client(timeout=timeout, transport=transport, follow_redirects=True) as client:
            response = client.get(API_URL, params=params)
    except httpx2.HTTPError as exc:
        msg = f"Could not reach the API endpoint: {exc!r}"
        raise ApiError(msg) from exc

    LOG.debug("URL: %s", response.url)
    LOG.debug("Content-Type: %s", response.headers.get("Content-Type"))
    LOG.debug("Status Code: %s", response.status_code)

    if not response.is_success:
        msg = f"API endpoint returned HTTP {response.status_code}"
        raise ApiError(msg)

    return response.text
