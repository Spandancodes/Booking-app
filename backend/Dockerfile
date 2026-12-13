FROM python:3.12-slim AS base
WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir .
COPY . .
RUN useradd --create-home campus
USER campus
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM base AS test
USER root
RUN pip install --no-cache-dir pytest pytest-asyncio pytest-cov pip-audit
USER campus

FROM base AS runtime
