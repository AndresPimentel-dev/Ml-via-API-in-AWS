import os
from urllib.parse import urlparse

from celery import Celery
from dotenv import load_dotenv

from src.domain.interfaces import CeleryWorkersService
from src.infrastructure.predictions.ml_repository import PredictionProvider
from src.infrastructure.metrics.aws_emf import InstrumentedModel

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL")
if urlparse(REDIS_URL or "").scheme not in {"redis", "rediss"}:
    raise RuntimeError("REDIS_URL must use the redis:// or rediss:// scheme")

celery_app = Celery(
    "ml-via-api",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True
)

prediction_provider = InstrumentedModel(PredictionProvider())


@celery_app.task
def worker_contract_provider_task(company_description: str):
    return prediction_provider.get_contracts(company_description)


@celery_app.task
def worker_probability_provider_task(contract_name: str, budget: float):
    return prediction_provider.get_win_prediction(contract_name, budget)


class CeleryServices(CeleryWorkersService):
    def worker_contract_provider(self, company_description: str):
        return worker_contract_provider_task.delay(company_description)

    def worker_probability_provider(self, contract_name: str, budget: float):
        return worker_probability_provider_task.delay(contract_name=contract_name, budget=budget)