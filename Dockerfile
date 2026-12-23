# MCP server over stdio: docker run -i --rm ghcr.io/livejiaquan/voxpop
FROM python:3.12-slim
LABEL io.modelcontextprotocol.server.name="io.github.livejiaquan/voxpop"
LABEL org.opencontainers.image.source="https://github.com/livejiaquan/voxpop"
LABEL org.opencontainers.image.description="Let AI agents read public discussions (HN, Lemmy, PTT, V2EX, Mastodon, Bluesky) without logging in"
LABEL org.opencontainers.image.licenses="MIT"
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd -m voxpop
USER voxpop
ENTRYPOINT ["voxpop-mcp"]
