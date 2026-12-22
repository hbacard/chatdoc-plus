FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENCE ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY src ./src
RUN uv sync --locked --no-dev --no-editable --no-cache

RUN useradd --create-home --uid 1000 chatdoc && install -d -o chatdoc /data
USER chatdoc
ENV CHATDOC_DATA_DIR=/data CHATDOC_HOST=0.0.0.0
VOLUME /data
EXPOSE 8501
CMD ["/app/.venv/bin/chatdoc-plus", "--no-browser"]
