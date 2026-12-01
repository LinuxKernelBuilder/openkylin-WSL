FROM ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ca-certificates curl gpgv mmdebstrap apt-utils pigz python3 zstd \
    && rm -rf /var/lib/apt/lists/*
RUN mkdir /cache
COPY builder /builder
COPY overlay /overlay
COPY tests/image.sh /tests/image.sh
ENTRYPOINT ["/builder/assemble.sh"]
