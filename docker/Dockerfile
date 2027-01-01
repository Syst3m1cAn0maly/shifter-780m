# syntax=docker/dockerfile:1
# Fork layer on top of the upstream image. The root Dockerfile stays identical
# to upstream, so upstream changes to it merge without conflict.
#
#   docker buildx bake                       (both steps, see docker-bake.hcl)
#   docker build -t shifter-780m-upstream . && docker build -f docker/Dockerfile -t shifter-780m .
#
# See docs/docker.md.
ARG BASE=shifter-780m-upstream
FROM ${BASE}

# hf CLI to download models (upstream leaves it out), at the versions pinned in uv.lock.
RUN --mount=from=ghcr.io/astral-sh/uv:0.14.0,source=/uv,target=/usr/local/bin/uv \
    --mount=type=bind,source=pyproject.toml,target=/app/pyproject.toml \
    --mount=type=bind,source=uv.lock,target=/app/uv.lock \
    UV_NO_CACHE=1 UV_LINK_MODE=copy uv sync --frozen --no-dev --inexact --no-install-project \
      --python /usr/bin/python3 --no-python-downloads

# /cache holds the prefix KV cache, the engine's pipeline cache and Mesa's shader
# cache, and is writable by any user (docker run --user).
ENV PYTHONDONTWRITEBYTECODE=1 \
    XDG_CACHE_HOME=/cache
RUN mkdir -p /cache /models && chmod 1777 /cache

# Upstream unit tests: a merge that breaks the server fails the build.
RUN --mount=type=bind,source=tests,target=/app/tests \
    --mount=type=bind,source=src,target=/app/src \
    python -m unittest discover -s tests

COPY LICENSE ./
VOLUME /cache
# Arguments after the image name are appended; a later --host/--port wins.
ENTRYPOINT ["python", "/app/serve.py", "--host", "0.0.0.0", "--port", "8000", "--cache-dir", "/cache/shifter-780m"]
