FROM mcp-sandbox:base-latest

RUN apt update && \
    apt install -y python3 python3-pip pipx && \
    pipx install uv --global && \
    rm -rf /var/lib/apt/lists/*

ENV RUNTIME="pypi"
