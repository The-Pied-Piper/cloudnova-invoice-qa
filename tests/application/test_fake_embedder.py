"""The fake embedder passes the embedder contract and reports the size it was given."""

import pytest
from embedder_contract import EmbedderContract
from fakes import FakeEmbedder

from cloudnova.application.ports import Embedder


class TestFakeEmbedder(EmbedderContract):
    @pytest.fixture
    def embedder(self) -> Embedder:
        return FakeEmbedder()


def test_the_size_can_be_chosen() -> None:
    embedder: Embedder = FakeEmbedder(size=300)

    assert embedder.vector_size() == 300
    assert len(embedder.embed_query("anything")) == 300
