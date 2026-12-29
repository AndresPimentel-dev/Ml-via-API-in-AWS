# ML-via-API

A Python 3.12 REST API for authenticated machine-learning predictions. The service uses FastAPI, SQLAlchemy, Alembic, Redis, Celery, and AWS Embedded Metric Format (EMF).

## Requirements

- Python 3.12
- PostgreSQL or SQLite
- Redis for cache and Celery
- AWS credentials and a CloudWatch log destination for production metrics and logs
- The model files listed under [Model artifacts](#model-artifacts)

## Local setup

Create a virtual environment and install the pinned dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set these environment variables before starting the API:

| Variable | Required | Description |
| --- | --- | --- |
| `SECRET_KEY` | Yes | At least 32 bytes of high-entropy secret material used to sign JWTs. |
| `REDIS_URL` | Yes | Redis connection URL, for example `redis://localhost:6379/0`. |
| `DATABASE_URL` | No | SQLAlchemy URL. Defaults to `sqlite:///./local_fallback.db`; use PostgreSQL in production. `DBURL` remains a compatibility alias. |
| `MODEL_ARTIFACT_SHA256` | For predictions | JSON object mapping each pickle filename to its trusted SHA-256 digest. See [Model artifacts](#model-artifacts). |

For local development, copy `.env.example` to `.env` and replace the secret with a private value. The application loads `.env` automatically.

Run Redis locally, set the environment variables, then apply migrations and start the API:

```bash
alembic upgrade head
uvicorn src.api.main:app --host 0.0.0.0 --port 8000
```

Start a Celery worker in a second terminal:

```bash
celery -A src.infrastructure.celery.celery_app.celery_app worker --loglevel=INFO
```

API documentation is available at `http://localhost:8000/docs`. The liveness endpoint is `http://localhost:8000/health/live`.

## Model artifacts

Prediction artifacts are loaded lazily from `src/infrastructure/predictions`. The four `.pkl` files are deserialized only after their SHA-256 digests match the trusted `MODEL_ARTIFACT_SHA256` environment variable. Store the expected digests separately from the artifacts and provide them through your deployment secret/configuration system. Do not load pickle files from untrusted sources. The two CSV datasets are also required for predictions and should only contain reviewed model data.

Example manifest shape:

```json
{
  "vectorizador_tfidf.pkl": "<64-character-trusted-sha256>",
  "matriz_secop.pkl": "<64-character-trusted-sha256>",
  "modelo_prediccion_adjudicacion.pkl": "<64-character-trusted-sha256>",
  "preprocesador_prediccion.pkl": "<64-character-trusted-sha256>"
}
```

## Observability

Application logs are structured JSON written to stdout/stderr for collection by the AWS log agent or container runtime. Metrics use AWS Embedded Metric Format and are written to application logs for CloudWatch extraction under the `MLViaAPI` namespace. The service records operation counters, latency samples, and error counters for database, cache, Celery, and model operations. No Prometheus, Grafana, or Loki service is required.

The runtime identity needs permission to publish logs to the configured CloudWatch log destination. EMF metrics are extracted from those logs; the application does not publish metrics through the CloudWatch API.

## API behavior

- Register: `POST /api/v1/auth/register`
- Login: `POST /api/v1/auth/login`
- Create contract recommendations: `POST /api/v1/predictions/contracts`
- Estimate contract probability: `POST /api/v1/predictions/probability`
- List the authenticated user's predictions: `GET /api/v1/predictions`
- Delete an owned prediction: `DELETE /api/v1/predictions/{prediction_id}`

Protected routes use bearer tokens. User input is validated with strict Pydantic schemas, duplicate accounts return `409`, invalid login returns `401`, and missing or non-owned predictions return `404`.

## Tests

Run the test suite with:

```bash
python -m pytest
```

Tests use an in-memory SQLite database, fake Redis, and deterministic Celery workers. They do not require AWS credentials or model artifacts.

## Docker

Build and run the image after supplying the required environment variables and model artifacts:

```bash
docker build -t ml-via-api .
docker run --rm --env-file .env ml-via-api alembic upgrade head
docker run --rm -p 8000:8000 --env-file .env ml-via-api
```