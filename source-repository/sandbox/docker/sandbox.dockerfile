FROM debian:stable-slim

RUN apt update && \
    apt install -y iptables dnsutils ca-certificates && \
    update-ca-certificates && \
    rm -rf /var/lib/apt/lists/*

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

RUN useradd -m -s /bin/bash mcpuser

ENV PACKAGE="" \
    RUNTIME="" \
    ALLOWED_EGRESS="" \
    EXTRA_DNS="" \
    ALLOW_LOOPBACK="1" \
    PRE_INSTALLED=""

WORKDIR /sandbox

ENTRYPOINT [ "/usr/local/bin/entrypoint.sh" ]
