FROM rust:1.95.0-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends clang libclang-dev cmake pkg-config libssl-dev libcap-dev protobuf-compiler python3 && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace/codex/codex-rs
ENV CARGO_TARGET_DIR=/build/target
