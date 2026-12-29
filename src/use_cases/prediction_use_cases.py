import json
from typing import Any

from src.domain.entities import ContractPredictionInput, PredictionResult, ProbabilityPredictionInput

from src.domain.interfaces import CeleryWorkersService, ILogger, PredictionRepositoryInterface


class PredictionService:
    def __init__(
        self,
        celery_service: CeleryWorkersService,
        predict_repo: PredictionRepositoryInterface,
        logger: ILogger,
    ) -> None:
        self.predict_repo = predict_repo
        self.celery_service = celery_service
        self.logger = logger

    @staticmethod
    def _serialize_result(result: Any) -> str:
        if not isinstance(result, (dict, list)):
            raise ValueError("The prediction provider must return a JSON object or list")
        if isinstance(result, list) and not all(isinstance(item, dict) for item in result):
            raise ValueError("Contract predictions must be a list of JSON objects")
        return json.dumps(result, allow_nan=False)

    def get_contract(self, data: ContractPredictionInput) -> PredictionResult:
        try:
            self.logger.info("Requesting contract recommendations", model_used=data.model_used, user_id=data.user_id)
            task = self.celery_service.worker_contract_provider(data.company_description)
            result = self._serialize_result(task.get())
            return self.predict_repo.save_prediction_db(data.model_used, result, data.user_id)
        except Exception as error:
            self.logger.error("Contract prediction failed", error=str(error), user_id=data.user_id)
            raise

    def get_probability_prediction(self, data: ProbabilityPredictionInput) -> PredictionResult:
        try:
            self.logger.info("Requesting contract probability", model_used=data.model_used, user_id=data.user_id)
            task = self.celery_service.worker_probability_provider(data.contract_name, data.budget)
            result = self._serialize_result(task.get())
            return self.predict_repo.save_prediction_db(data.model_used, result, data.user_id)
        except Exception as error:
            self.logger.error("Probability prediction failed", error=str(error), user_id=data.user_id)
            raise

    def consult_prediction(self, user_id: int) -> list[PredictionResult]:
        try:
            self.logger.info("Loading user predictions", user_id=user_id)
            return self.predict_repo.get_prediction_db(user_id)
        except Exception as error:
            self.logger.error("Loading predictions failed", error=str(error), user_id=user_id)
            raise

    def delete_prediction(self, prediction_id: int, owner_id: int) -> bool:
        try:
            self.logger.info("Deleting prediction", prediction_id=prediction_id, user_id=owner_id)
            return self.predict_repo.delete_prediction_db(prediction_id, owner_id)
        except Exception as error:
            self.logger.error("Deleting prediction failed", error=str(error), prediction_id=prediction_id)
            raise