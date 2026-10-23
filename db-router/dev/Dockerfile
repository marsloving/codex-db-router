FROM rust:1.95.0-bookworm@sha256:6258907abe69656e41cd992e0b705cdcfabcbbe3db374f92ed2d47121282d4a1
RUN apt-get update && apt-get install -y --no-install-recommends clang libclang-dev cmake pkg-config libssl-dev libcap-dev protobuf-compiler python3 && rm -rf /var/lib/apt/lists/*
RUN rustup component add rustfmt clippy --toolchain 1.95.0
WORKDIR /workspace/codex/codex-rs
ENV CARGO_TARGET_DIR=/build/target
