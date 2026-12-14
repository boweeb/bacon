import dataclasses

import pytest
from hypothesis import given
from hypothesis import strategies as st

from bacon.domain import BaconQuery, OutputFormat, TextType


queries = st.builds(
    BaconQuery,
    type=st.sampled_from(TextType),
    format=st.sampled_from(OutputFormat),
    paras=st.integers(min_value=1, max_value=100),
    sentences=st.integers(min_value=0, max_value=100),
    lorem=st.booleans(),
)


@given(query=queries)
def test_to_params_properties(query: BaconQuery) -> None:
    params = query.to_params()

    assert params["type"] == query.type.value
    assert params["format"] == query.format.value
    assert ("start-with-lorem" in params) is query.lorem
    if query.sentences:
        assert params["sentences"] == query.sentences
        assert "paras" not in params
    else:
        assert params["paras"] == query.paras
        assert "sentences" not in params


def test_defaults() -> None:
    assert BaconQuery().to_params() == {
        "type": "meat-and-filler",
        "format": "text",
        "paras": 1,
        "start-with-lorem": 1,
    }


@pytest.mark.parametrize(
    ("paras", "sentences", "match"),
    [
        (0, 0, "paras"),
        (-1, 0, "paras"),
        (1, -1, "sentences"),
    ],
)
def test_invalid_counts_are_rejected(paras: int, sentences: int, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        BaconQuery(paras=paras, sentences=sentences)


def test_query_is_immutable() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        BaconQuery().paras = 2  # type: ignore[misc]  # ty: ignore[invalid-assignment]
