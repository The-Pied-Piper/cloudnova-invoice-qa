FROM python:3.14-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project

COPY pyproject.toml uv.lock ./
COPY src ./src
COPY evals ./evals
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked

# Download the embedding model into the image, then stop the library from
# looking for it on the network.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5')"
RUN chmod -R a+rX /opt/fastembed
ENV HF_HUB_OFFLINE=1

RUN useradd --create-home app
USER app

ENTRYPOINT ["python", "-m", "cloudnova"]
