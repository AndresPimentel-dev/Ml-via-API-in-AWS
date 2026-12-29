from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator
from typing import Annotated, Any


Username = Annotated[
    str,
    StringConstraints(
        min_length=3,
        max_length=30,
        pattern=r"^[A-Za-z0-9_.-]+$",
        strip_whitespace=True,
    ),
]
Password = Annotated[str, StringConstraints(min_length=12, max_length=72)]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    email: EmailStr = Field(max_length=254)
    password: Password

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return value


class TokenResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str
    token_type: str = "bearer"


class ContractServiceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    company_description: str = Field(min_length=3, max_length=5000)


class ProbabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    contract_name: str = Field(min_length=2, max_length=300)
    user_budget: float = Field(gt=0, allow_inf_nan=False, strict=True)


class StatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(min_length=1, max_length=100)


class PredictionResponse(BaseModel):
    id: int = Field(gt=0)
    model_used: str = Field(min_length=1, max_length=100)
    prediction: list[dict[str, Any]] | dict[str, Any]

    model_config = ConfigDict(from_attributes=True, extra="forbid")


class PredictionListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_creator: Username
    predictions: list[PredictionResponse]


class CurrentUser(BaseModel):
    username: Username
    user_id: int = Field(gt=0)

    model_config = ConfigDict(extra="forbid")