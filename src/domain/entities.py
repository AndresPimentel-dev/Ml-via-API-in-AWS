from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    username: str
    email: str
    hashed_password: str


@dataclass(frozen=True)
class ContractPredictionInput:
    user_id: int
    company_description: str
    model_used: str


@dataclass(frozen=True)
class ProbabilityPredictionInput:
    user_id: int
    contract_name: str
    budget: float
    model_used: str


@dataclass(frozen=True)
class PredictionResult:
    prediction_id: int
    owner_id: int
    model_used: str
    prediction: str