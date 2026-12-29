from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.infrastructure.database.connection import Base


class UsersTable(Base):
    __tablename__ = "UsersTable"
    __table_args__ = (
        CheckConstraint("length(username) BETWEEN 3 AND 30", name="ck_users_username_length"),
        CheckConstraint("length(email) BETWEEN 3 AND 254", name="ck_users_email_length"),
        CheckConstraint("length(hashed_password) BETWEEN 1 AND 255", name="ck_users_password_hash_length"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    predictions: Mapped[list["PredictionsTable"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class PredictionsTable(Base):
    __tablename__ = "PredictionsTable"
    __table_args__ = (CheckConstraint("length(modelused) BETWEEN 1 AND 100", name="ck_predictions_model_length"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    model_used: Mapped[str] = mapped_column("modelused", String(100), nullable=False)
    prediction: Mapped[str] = mapped_column(String, nullable=False)
    owner_id: Mapped[int] = mapped_column(ForeignKey("UsersTable.id"), nullable=False, index=True)
    owner: Mapped[UsersTable] = relationship(back_populates="predictions")