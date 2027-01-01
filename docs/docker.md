# Docker and llama-swap

The image contains the Vulkan engine, its shaders, Mesa RADV and `serve.py`. Models stay outside, mounted on `/models`. The host only needs the `amdgpu` kernel driver (`/dev/dri`).

## Get the image

```sh
docker pull ghcr.io/syst3m1can0maly/shifter-780m:latest
```

It is rebuilt on each change to the `docker` branch, and each build also has a `sha-<commit>` tag. Every Saturday at 10:00 (Paris time), the `Sync upstream` workflow merges new commits from the upstream `master` branch, then builds and tests the image. It publishes the image and updates `docker` only if the merge has no conflict and the build succeeds. Each update is described in a [release](https://github.com/Syst3m1cAn0maly/shifter-780m/releases); a failed run leaves everything unchanged and shows the reason in its summary. Pull it before its first use from llama-swap, so that the download does not count against the model's load timeout. `docker run` does not update an image that is already present: pull again to update.

The image is built in two steps. The root `Dockerfile` is upstream's, kept unchanged so that upstream changes to it merge without conflict. `docker/Dockerfile` adds the fork's layer on top: the `hf` download tool, the `/cache` volume and entrypoint used below, and the upstream unit tests, which fail the build if a merge breaks the server. The server's clean shutdown on `docker stop` is in the fork's code, not in the Dockerfile.

To build it yourself, run `docker buildx bake` (the `shifter-780m` image, see `docker-bake.hcl`) and use that name instead. Without buildx: `docker build -t shifter-780m-upstream . && docker build -f docker/Dockerfile -t shifter-780m .`

## Download a model

The image includes `hf`. For example, for Inkling-2-Mini (see the [README](../README.md#2-download-a-model-from-hugging-face) for the other models, and keep the same directory layout):

```sh
docker run --rm -v /mnt/models:/models --entrypoint hf \
  ghcr.io/syst3m1can0maly/shifter-780m:latest \
  download chrisjaustin/Inkling-2-Mini-SHI4-GGUF \
  Inkling-2-Mini-SHI4.gguf Inkling-2-Mini-DSpark.gguf --local-dir /models/inkling2
```

## Run it alone

Useful to check the GPU and the model before adding llama-swap:

```sh
docker run --rm --name shifter --device /dev/dri \
  -p 127.0.0.1:8000:8000 -v /mnt/models:/models:ro -v shifter-cache:/cache \
  ghcr.io/syst3m1can0maly/shifter-780m:latest \
  --model /models/inkling2/Inkling-2-Mini-SHI4.gguf \
  --draft /models/inkling2/Inkling-2-Mini-DSpark.gguf
curl http://127.0.0.1:8000/health
```

Arguments after the image name go to `serve.py` (see [`SERVING.md`](../SERVING.md)). The server has no authentication, so do not publish its port on an untrusted network.

## llama-swap

[`docker/llama-swap.yaml`](../docker/llama-swap.yaml) has an entry for each supported model. Merge its `macros` and `models` into your llama-swap configuration, adapt the three macros at the top, and delete the models you do not have. The paths in `-v` are resolved by the Docker daemon, so `shifter-models` is always a path on the host.

How llama-swap reaches the model containers depends on where it runs:

- **In a container on a user-defined network** (the file as is): set `shifter-network` to that network's name (`docker network ls`). Models are reached by container name and no port is published. Docker's default `bridge` network does not resolve names.
- **On the host, or with `network_mode: host`**: in `shifter-run`, replace `--network ${shifter-network}` with `-p 127.0.0.1:${PORT}:8000`, and in each model set `proxy: "http://127.0.0.1:${PORT}"`.

llama-swap waits for `/health`, which only answers once the model is loaded. `cmdStop` stops the container cleanly. If the engine crashes, the server starts a new one by itself and the failed request returns an error.

## Notes

- **Cache:** `/cache` keeps the compiled pipelines and the prompt prefix cache across restarts. Without this volume, every start compiles the shaders again.
- **`no Vulkan device`:** `/dev/dri` is missing from the container, or is not accessible. Only the AMD driver is enabled, so there is no CPU fallback.
- **Non-root:** add `--user UID:GID --group-add $(stat -c %g /dev/dri/renderD128)` to `docker run`. In llama-swap, write the number itself, as `cmd` is not run by a shell.
- **Images by `file://`:** disabled, because the server listens on `0.0.0.0`. Send `data:` or `http(s)://` URLs.
