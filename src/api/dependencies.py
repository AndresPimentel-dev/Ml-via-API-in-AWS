import os
from urllib.parse import urlparse

import redis
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from src.api.schemas import CurrentUser
from src.domain.interfaces import CacheServiceUsername
from src.infrastructure.cache.cache import CacheServices
from src.infrastructure.celery.celery_app import CeleryServices
from src.infrastructure.database.connection import get_db
from src.infrastructure.database.db_repository import PredictionsRepository, UserRepository
from src.infrastructure.logs.logging import StructuredLogger
from src.infrastructure.metrics.aws_emf import (
    InstrumentedCache,
    InstrumentedCelery,
    InstrumentedPredictionRepo,
    InstrumentedUserRepo,
)
from src.infrastructure.security.security_repository import SecurityServicesRepo, TokenService
from src.use_cases.prediction_use_cases import PredictionService
from src.use_cases.user_cases import UserUseCases


load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY.encode("utf-8")) < 32:
    raise RuntimeError("SECRET_KEY must contain at least 32 bytes")

REDIS_URL = os.getenv("REDIS_URL", "")
if urlparse(REDIS_URL).scheme not in {"redis", "rediss"}:
    raise RuntimeError("REDIS_URL must use the redis:// or rediss:// scheme")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
logger = StructuredLogger()


def get_cache_service() -> CacheServiceUsername:
    client = redis.from_url(REDIS_URL, decode_responses=True)
    return InstrumentedCache(CacheServices(redis_client=client))


def get_use_case(
    db: Session = Depends(get_db),
    cache_service: CacheServiceUsername = Depends(get_cache_service),
) -> UserUseCases:
    return UserUseCases(
        InstrumentedUserRepo(UserRepository(db=db)),
        SecurityServicesRepo(),
        TokenService(SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES),
        cache_service,
        logger,
    )


def get_prediction_case(db: Session = Depends(get_db)) -> PredictionService:
    return PredictionService(
        InstrumentedCelery(CeleryServices()),
        InstrumentedPredictionRepo(PredictionsRepository(db=db)),
        logger,
    )


def get_token_case() -> TokenService:
    return TokenService(SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
    cache_service: CacheServiceUsername = Depends(get_cache_service),
) -> CurrentUser:
    token_service = get_token_case()
    username = token_service.decode_token(token)
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_data = cache_service.get_username(token)
    if user_data is not None and user_data.get("username") != username:
        user_data = None
    if user_data is None:
        user = InstrumentedUserRepo(UserRepository(db=db)).get_by_username(username)
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer exists")
        user_data = {"username": user.username, "user_id": user.id}

    return CurrentUser(**user_data)