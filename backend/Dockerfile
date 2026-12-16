FROM python:3.12-slim AS base
WORKDIR /app
RUN python -m pip install --no-cache-dir --upgrade pip==26.3.1
COPY pyproject.toml .
RUN pip install --no-cache-dir .
RUN useradd --create-home campus && install -d -m 700 -o campus -g campus /var/lib/campus-media
USER campus
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM base AS test
USER root
RUN pip install --no-cache-dir pytest pytest-asyncio pytest-cov pip-audit
COPY . .
USER campus

FROM base AS runtime
COPY . .
