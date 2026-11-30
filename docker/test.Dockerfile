# Testes unitários sem Java na máquina: docker build -f docker/test.Dockerfile -t olist-tests .
# Rodar:  docker run --rm -v "$PWD/src:/app/src" -v "$PWD/tests:/app/tests" olist-tests
FROM python:3.12-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-17-jre-headless \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
# Instala só as dependências (as versões travadas do uv.lock); o código entra por cópia ou volume.
RUN uv sync --frozen --no-install-project

COPY src ./src
COPY tests ./tests
CMD ["uv", "run", "--frozen", "--no-sync", "pytest", "-q"]
