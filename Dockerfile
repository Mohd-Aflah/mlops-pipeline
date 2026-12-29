# The forecast service only: no training data, no tests. Copyright (c) 2026 Mohammed Aflah. MIT Licence.
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# One small matrix product per forecast. More threads only fight over the processor.
ENV OPENBLAS_NUM_THREADS=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary :all: --require-hashes -r requirements.txt \
  && useradd --uid 10001 --no-create-home app
COPY bikeops bikeops

USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s \
  CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

# The registry is mounted at /app/registry, read-only, so a promotion needs no new image.
CMD ["python", "-m", "bikeops.cli", "serve", "--host", "0.0.0.0"]
