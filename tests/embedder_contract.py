"""The embedder contract: tests any `Embedder` must pass.

To run it against an adapter, subclass `EmbedderContract` in a test module, named
`Test...`, and override the `embedder` fixture to return the adapter.
"""

import pytest

from cloudnova.application.ports import Embedder

TEXTS = ["Invoice for Initech Corp", "Refund for Globex", "Annual plan, 100 seats"]


class EmbedderContract:
    @pytest.fixture
    def embedder(self) -> Embedder:
        raise NotImplementedError("override `embedder` to build the adapter")

    def test_the_same_text_always_gives_the_same_vector(
        self, embedder: Embedder
    ) -> None:
        first = embedder.embed_documents(TEXTS)
        second = embedder.embed_documents(TEXTS)

        assert first == second
        assert embedder.embed_query(TEXTS[0]) == embedder.embed_query(TEXTS[0])

    def test_different_texts_give_different_vectors(self, embedder: Embedder) -> None:
        vectors = embedder.embed_documents(TEXTS)

        assert len({tuple(vector) for vector in vectors}) == len(TEXTS)

    def test_documents_come_back_one_vector_per_text_in_order(
        self, embedder: Embedder
    ) -> None:
        together = embedder.embed_documents(TEXTS)
        alone = [embedder.embed_documents([text])[0] for text in TEXTS]

        assert len(together) == len(TEXTS)
        assert together == alone

    def test_no_texts_give_no_vectors(self, embedder: Embedder) -> None:
        assert embedder.embed_documents([]) == []

    def test_the_query_form_and_the_document_form_of_a_text_differ(
        self, embedder: Embedder
    ) -> None:
        document = embedder.embed_documents([TEXTS[0]])[0]

        assert list(embedder.embed_query(TEXTS[0])) != list(document)

    def test_the_size_is_the_length_of_every_vector(self, embedder: Embedder) -> None:
        size = embedder.vector_size()

        assert size > 0
        assert all(len(v) == size for v in embedder.embed_documents(TEXTS))
        assert len(embedder.embed_query(TEXTS[0])) == size

    def test_vectors_are_plain_floats(self, embedder: Embedder) -> None:
        vector = embedder.embed_query(TEXTS[0])

        assert all(type(value) is float for value in vector)
