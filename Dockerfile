FROM python:3.11-slim

ENV POETRY_HOME=/opt/poetry \
    POETRY_VERSION=1.6.1 \
    PATH="/opt/poetry/bin:$PATH"

RUN apt-get update && apt-get install -y build-essential curl && rm -rf /var/lib/apt/lists/* \
    && curl -sSL https://install.python-poetry.org | python -

WORKDIR /app

COPY pyproject.toml poetry.lock* ./
RUN poetry install --no-root --only main

COPY . .
RUN poetry install --no-dev

ENV PYTHONUNBUFFERED=1

CMD ["poetry", "run", "python", "-m", "app.cli", "--config", "config.example.yaml", "--paper"]
