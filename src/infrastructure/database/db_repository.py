from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.domain.entities import PredictionResult, User
from src.domain.interfaces import UserRepositoryInterface, PredictionRepositoryInterface
from src.infrastructure.database.models import PredictionsTable, UsersTable

class PredictionsRepository(PredictionRepositoryInterface):
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _to_entity(row: PredictionsTable) -> PredictionResult:
        return PredictionResult(
            prediction_id=row.id,
            owner_id=row.owner_id,
            model_used=row.model_used,
            prediction=row.prediction,
        )

    def save_prediction_db(self, model_used: str, prediction: str, user_id: int) -> PredictionResult:
        new_prediction = PredictionsTable(
            model_used=model_used,
            prediction=prediction,
            owner_id=user_id)
        self.db.add(new_prediction)
        self.db.commit()
        self.db.refresh(new_prediction)
        return self._to_entity(new_prediction)
    def get_prediction_db(self, user_id: int) -> list[PredictionResult]:
        rows = self.db.query(PredictionsTable).filter(PredictionsTable.owner_id == user_id).all()
        return [self._to_entity(row) for row in rows]
    def delete_prediction_db(self, prediction_id: int, owner_id: int) -> bool:
        prediction = self.db.query(PredictionsTable).filter(PredictionsTable.id == prediction_id, PredictionsTable.owner_id == owner_id).first()
        if prediction is None:
            return False
        self.db.delete(prediction)
        self.db.commit()
        return True
    
class UserRepository(UserRepositoryInterface):
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _to_entity(row: UsersTable) -> User:
        return User(
            id=row.id,
            username=row.username,
            email=row.email,
            hashed_password=row.hashed_password,
        )

    def get_by_username(self, username: str) -> User | None:
        user = self.db.query(UsersTable).filter(UsersTable.username == username).first()
        if user is None:
            return None
        return self._to_entity(user)
    def get_by_email(self, email: str) -> User | None:
        user = self.db.query(UsersTable).filter(UsersTable.email == email).first()
        return self._to_entity(user) if user is not None else None
        
    def create(self, username: str, email: str, hashed_password: str) -> User | None:
        new_user = UsersTable(
            username=username,
            email=email,
            hashed_password=hashed_password)
        try:
            self.db.add(new_user)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            return None
        self.db.refresh(new_user)
        return self._to_entity(new_user)