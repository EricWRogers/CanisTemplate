ARG STEAM_RUNTIME_IMAGE=registry.gitlab.steamos.cloud/steamrt/sniper/sdk:latest
FROM ${STEAM_RUNTIME_IMAGE}
USER root
RUN apt-get update && apt-get install -y --no-install-recommends patchelf \
    && rm -rf /var/lib/apt/lists/*
# The SDK includes GCC 14 alongside its older default GCC 10.
ENV CC=gcc-14 CXX=g++-14
