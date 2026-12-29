import hashlib
import hmac
import json
import math
import os
import threading
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from src.domain.interfaces import PredictionModelService


BASE_DIR = Path(__file__).resolve().parent
PICKLE_ARTIFACTS = (
    "vectorizador_tfidf.pkl",
    "matriz_secop.pkl",
    "modelo_prediccion_adjudicacion.pkl",
    "preprocesador_prediccion.pkl",
)


def _load_verified_pickle(filename: str) -> Any:
    manifest_value = os.getenv("MODEL_ARTIFACT_SHA256", "")
    try:
        manifest = json.loads(manifest_value)
    except json.JSONDecodeError as error:
        raise RuntimeError("MODEL_ARTIFACT_SHA256 must be a JSON object") from error

    expected_digest = manifest.get(filename) if isinstance(manifest, dict) else None
    if not isinstance(expected_digest, str) or len(expected_digest) != 64:
        raise RuntimeError(f"A SHA-256 digest must be configured for {filename}")

    artifact_path = BASE_DIR / filename
    digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    if not hmac.compare_digest(digest, expected_digest.lower()):
        raise RuntimeError(f"SHA-256 verification failed for {filename}")
    return joblib.load(artifact_path)


def _load_artifacts() -> tuple[Any, Any, pd.DataFrame, Any, Any, pd.DataFrame]:
    return (
        _load_verified_pickle("vectorizador_tfidf.pkl"),
        _load_verified_pickle("matriz_secop.pkl"),
        pd.read_csv(BASE_DIR / "dataset_final.csv"),
        _load_verified_pickle("modelo_prediccion_adjudicacion.pkl"),
        _load_verified_pickle("preprocesador_prediccion.pkl"),
        pd.read_csv(
            BASE_DIR / "datosNLPlimp.csv",
            usecols=[
                "nombre_del_procedimiento",
                "precio_base",
                "valor_total_adjudicacion",
                "tipo_de_contrato",
                "subtipo_de_contrato",
                "duracion",
                "unidad_de_duracion",
                "conteo_de_respuestas_a_ofertas",
                "adjudicado",
            ],
        ),
    )


class PredictionProvider(PredictionModelService):
    def __init__(self) -> None:
        self._assets: tuple[Any, Any, pd.DataFrame, Any, Any, pd.DataFrame] | None = None
        self._assets_lock = threading.Lock()

    def _get_assets(self) -> tuple[Any, Any, pd.DataFrame, Any, Any, pd.DataFrame]:
        if self._assets is None:
            with self._assets_lock:
                if self._assets is None:
                    self._assets = _load_artifacts()
        return self._assets

    def get_contracts(self, company_description: str) -> list[dict[str, Any]]:
        if not isinstance(company_description, str) or len(company_description.strip()) < 3:
            raise ValueError("Company description must contain at least 3 characters")

        preprocessor, model_matrix, contracts, _, _, _ = self._get_assets()
        transformed = preprocessor.transform([company_description.strip()])
        similarities = cosine_similarity(transformed, model_matrix).flatten()
        if len(similarities) != len(contracts) or not all(math.isfinite(float(value)) for value in similarities):
            raise ValueError("The contract model returned invalid similarity scores")

        results = contracts.assign(similarity=similarities).nlargest(5, "similarity")
        return json.loads(results.to_json(orient="records"))

    def get_win_prediction(self, contract_name: str, budget: float) -> dict[str, Any]:
        if not isinstance(contract_name, str) or len(contract_name.strip()) < 2:
            raise ValueError("Contract name must contain at least 2 characters")
        if not math.isfinite(budget) or budget <= 0:
            raise ValueError("Budget must be a positive finite number")

        _, _, _, model, preprocessor, contracts = self._get_assets()
        matches = contracts[
            contracts["nombre_del_procedimiento"].str.contains(contract_name.strip(), case=False, na=False, regex=False)
        ]
        if matches.empty:
            return {"status": "error", "message": "No contract matched the supplied name"}

        contract = matches.iloc[0]
        base_price = float(contract["precio_base"])
        if not math.isfinite(base_price) or base_price <= 0:
            raise ValueError("The matched contract has an invalid reference price")
        if budget > base_price:
            return {
                "status": "error",
                "message": "The proposed budget exceeds the contract reference price",
            }

        simulated_data = pd.DataFrame(
            [
                {
                    "precio_base": budget,
                    "duracion_dias": contract["duracion"],
                    "tipo_de_contrato": contract["tipo_de_contrato"],
                    "subtipo_de_contrato": contract["subtipo_de_contrato"],
                    "conteo_de_respuestas_a_ofertas": contract["conteo_de_respuestas_a_ofertas"],
                }
            ]
        )
        probabilities = model.predict_proba(preprocessor.transform(simulated_data))
        if len(probabilities) != 1 or len(probabilities[0]) < 2:
            raise ValueError("The probability model returned an invalid result")

        probability = float(probabilities[0][1])
        if not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("The probability model returned a value outside [0, 1]")

        return {
            "data": {
                "probability": probability,
                "base_price": base_price,
                "user_budget": float(budget),
                "ratio": float(budget / base_price),
            }
        }