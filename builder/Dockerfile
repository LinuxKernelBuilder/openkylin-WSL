FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ca-certificates curl gpgv mmdebstrap apt-utils pigz python3 zstd \
    && rm -rf /var/lib/apt/lists/*
COPY builder /builder
COPY overlay /overlay
COPY tests/image.sh /tests/image.sh
ENTRYPOINT ["/builder/assemble.sh"]
