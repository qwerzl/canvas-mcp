FROM python:3.14-slim@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f
WORKDIR /app
RUN pip install --no-cache-dir uv==0.13.4
COPY pyproject.toml uv.lock LICENSE README.md ./
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable && \
    useradd --uid 1000 --create-home mcp && mkdir /data && chown mcp:mcp /data
ENV PATH="/app/.venv/bin:$PATH" \
    FASTMCP_HOME="/data/fastmcp" \
    PYTHONDONTWRITEBYTECODE="1" \
    CANVAS_ROLE="student" \
    ALLOWED_WRITE_TOOLS="none" \
    EXECUTE_TYPESCRIPT_ENABLED="false" \
    ENABLE_DATA_ANONYMIZATION="true"
USER 1000:1000
EXPOSE 8819
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8819/healthz', timeout=2)" || exit 1
CMD ["canvas-mcp-server", "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "8819"]
