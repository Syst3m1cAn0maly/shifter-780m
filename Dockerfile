# shifter-780m: Vulkan engine + OpenAI-compatible server. See docs/docker.md.
ARG UBUNTU=26.04

FROM ubuntu:${UBUNTU} AS build
RUN apt-get update \
 && apt-get install -y --no-install-recommends g++ make glslc libvulkan-dev python3-venv \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
COPY Makefile ./
COPY third_party third_party
COPY src src
RUN make -j"$(nproc)" build/engine build/spv/.stamp \
 && strip build/engine \
 && rm build/*.o

FROM ubuntu:${UBUNTU}
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates libvulkan1 mesa-vulkan-drivers python3 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY --from=build /app/build build
COPY LICENSE serve.py compaction.py ./
COPY tools/sqref.py tools/

# /cache holds the prefix KV cache, the engine's pipeline cache and Mesa's shader cache.
# Only RADV is exposed: without /dev/dri the engine then fails with "no Vulkan
# device" instead of falling back to Mesa's CPU driver.
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    XDG_CACHE_HOME=/cache \
    VK_DRIVER_FILES=/usr/share/vulkan/icd.d/radeon_icd.json
RUN mkdir -p /cache /models && chmod 1777 /cache
VOLUME /cache
EXPOSE 8000

# Arguments after the image name are appended; a later --host/--port wins.
ENTRYPOINT ["python", "/app/serve.py", "--host", "0.0.0.0", "--port", "8000", "--cache-dir", "/cache/shifter-780m"]
