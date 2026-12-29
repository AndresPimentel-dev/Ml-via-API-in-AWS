import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from src.api.dependencies import get_current_user, get_prediction_case, get_use_case
from src.api.schemas import (
    ContractServiceInput,
    CurrentUser,
    PredictionListResponse,
    PredictionResponse,
    ProbabilityInput,
    StatusResponse,
    TokenResponse,
    UserCreate,
)
from src.domain.entities import ContractPredictionInput, ProbabilityPredictionInput
from src.use_cases.prediction_use_cases import PredictionService
from src.use_cases.user_cases import UserUseCases


router = APIRouter()


@router.get("/health/live", response_model=StatusResponse)
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/api/v1/auth/register", status_code=status.HTTP_201_CREATED, response_model=TokenResponse)
def register(user: UserCreate, user_case: UserUseCases = Depends(get_use_case)) -> TokenResponse:
    token = user_case.register_user(user.username, str(user.email), user.password)
    if token is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email already exists")
    return TokenResponse(access_token=token)


@router.post("/api/v1/auth/login", response_model=TokenResponse)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    use_case: UserUseCases = Depends(get_use_case),
) -> TokenResponse:
    token = use_case.login_user(form.username, form.password)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=token)


@router.post("/api/v1/predictions/contracts", status_code=status.HTTP_201_CREATED, response_model=StatusResponse)
def create_prediction(
    data: ContractServiceInput,
    current_user: CurrentUser = Depends(get_current_user),
    prediction_case: PredictionService = Depends(get_prediction_case),
) -> StatusResponse:
    prediction_case.get_contract(
        ContractPredictionInput(
            user_id=current_user.user_id,
            company_description=data.company_description,
            model_used="contract_provider:1.3.0",
        )
    )
    return StatusResponse(status="Prediction created and saved")


@router.post("/api/v1/predictions/probability", status_code=status.HTTP_201_CREATED, response_model=StatusResponse)
def get_probability(
    data: ProbabilityInput,
    current_user: CurrentUser = Depends(get_current_user),
    prediction_case: PredictionService = Depends(get_prediction_case),
) -> StatusResponse:
    prediction_case.get_probability_prediction(
        ProbabilityPredictionInput(
            user_id=current_user.user_id,
            contract_name=data.contract_name,
            budget=data.user_budget,
            model_used="probability_provider:1.3.0",
        )
    )
    return StatusResponse(status="Prediction created and saved")


@router.get("/api/v1/predictions", response_model=PredictionListResponse)
def get_predictions(
    current_user: CurrentUser = Depends(get_current_user),
    prediction_case: PredictionService = Depends(get_prediction_case),
) -> PredictionListResponse:
    records = prediction_case.consult_prediction(current_user.user_id)
    predictions = [
        PredictionResponse(
            id=record.prediction_id,
            model_used=record.model_used,
            prediction=json.loads(record.prediction),
        )
        for record in records
    ]
    return PredictionListResponse(user_creator=current_user.username, predictions=predictions)


@router.delete("/api/v1/predictions/{prediction_id}", response_model=StatusResponse)
def delete_prediction(
    prediction_id: int,
    current_user: CurrentUser = Depends(get_current_user),
    prediction_case: PredictionService = Depends(get_prediction_case),
) -> StatusResponse:
    deleted = prediction_case.delete_prediction(prediction_id, current_user.user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction not found")
    return StatusResponse(status="Prediction deleted")