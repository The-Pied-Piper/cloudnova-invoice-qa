"""The fastembed adapter, with the real model on a handful of short texts only."""

import math
from collections.abc import Iterable

import pytest
from embedder_contract import TEXTS, EmbedderContract
from fastembed.common.types import NumpyArray
from fastembed.text.onnx_embedding import OnnxTextEmbedding

from cloudnova.adapter.embedder import MODEL_NAME, QUERY_PREFIX, FastembedEmbedder
from cloudnova.application.ports import Embedder, Vector


def cosine_similarity(left: Vector, right: Vector) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norms = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return dot / norms


@pytest.fixture(scope="module")
def real_embedder() -> Embedder:
    return FastembedEmbedder()


class TestFastembedEmbedder(EmbedderContract):
    @pytest.fixture
    def embedder(self, real_embedder: Embedder) -> Embedder:
        return real_embedder


def test_the_model_and_the_query_prefix_are_the_spec_s() -> None:
    assert MODEL_NAME == "BAAI/bge-small-en-v1.5"
    assert QUERY_PREFIX == "Represent this sentence for searching relevant passages:"


def test_the_vector_size_is_384(real_embedder: Embedder) -> None:
    assert real_embedder.vector_size() == 384
    assert len(real_embedder.embed_query(TEXTS[0])) == 384


def test_a_query_is_embedded_with_the_prefix_the_core_never_adds(
    real_embedder: Embedder,
) -> None:
    query = real_embedder.embed_query(TEXTS[0])
    prefixed = real_embedder.embed_documents([f"{QUERY_PREFIX} {TEXTS[0]}"])[0]
    plain = real_embedder.embed_documents([TEXTS[0]])[0]

    assert cosine_similarity(query, prefixed) > 0.999
    assert cosine_similarity(query, plain) < 0.999


def test_the_library_s_parallel_option_is_never_turned_on(
    real_embedder: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = OnnxTextEmbedding.embed
    parallel_seen: list[int | None] = []

    def spy(
        self: OnnxTextEmbedding,
        documents: str | Iterable[str],
        batch_size: int = 256,
        parallel: int | None = None,
        **kwargs: object,
    ) -> Iterable[NumpyArray]:
        parallel_seen.append(parallel)
        return original(self, documents, batch_size, parallel, **kwargs)

    monkeypatch.setattr(OnnxTextEmbedding, "embed", spy)

    real_embedder.embed_documents(TEXTS)
    real_embedder.embed_query(TEXTS[0])

    assert len(parallel_seen) >= 2
    assert parallel_seen == [None] * len(parallel_seen)
