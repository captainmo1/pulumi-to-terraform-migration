# Local development image. Production instances run the same code from the tarball (see deploy/install.sh).
FROM ghcr.io/astral-sh/uv:0.13.12 AS uv

FROM python:3.12.16-slim
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv PYTHONUNBUFFERED=1
WORKDIR /src
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
RUN useradd --system write-counter
USER write-counter
EXPOSE 8000
CMD ["/opt/venv/bin/uvicorn", "write_counter.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--timeout-keep-alive", "75"]
