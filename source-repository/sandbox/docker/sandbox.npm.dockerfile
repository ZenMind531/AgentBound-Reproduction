FROM mcp-sandbox:base-latest

RUN apt update && \
    apt install -y curl && \
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt install -y nodejs && \
    apt remove -y curl && \
    rm -rf /var/lib/apt/lists/*

ENV RUNTIME="npm"
