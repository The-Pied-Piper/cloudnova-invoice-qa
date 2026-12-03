"""The embedding adapter: `fastembed` with the default settings, run in-process."""

from collections.abc import Sequence

from fastembed import TextEmbedding

from cloudnova.application.ports import Vector

MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages:"


class FastembedEmbedder:
    """Embeds texts with the model's default settings; queries get the prefix."""

    def __init__(self) -> None:
        self._model = TextEmbedding(model_name=MODEL_NAME)

    def vector_size(self) -> int:
        """Return the length of every vector."""
        return self._model.embedding_size

    def embed_documents(self, texts: Sequence[str]) -> list[Vector]:
        """Embed document texts, one vector per text, in order."""
        if not texts:
            return []
        return [[float(x) for x in vector] for vector in self._model.embed(texts)]

    def embed_query(self, text: str) -> Vector:
        """Embed one query text, preceded by the model's query instruction."""
        (vector,) = self._model.embed([f"{QUERY_PREFIX} {text}"])
        return [float(x) for x in vector]
