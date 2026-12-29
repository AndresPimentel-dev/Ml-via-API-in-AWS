from src.domain.interfaces import (
    CacheServiceUsername,
    ILogger,
    SecurityService,
    TokenServiceInterface,
    UserRepositoryInterface,
)


class UserUseCases:
    def __init__(
        self,
        user_repo: UserRepositoryInterface,
        password: SecurityService,
        token_service: TokenServiceInterface,
        cache_service: CacheServiceUsername,
        logger: ILogger,
    ) -> None:
        self.user_repo = user_repo
        self.password_service = password
        self.token_service = token_service
        self.cache_service = cache_service
        self.logger = logger

    def register_user(self, username: str, email: str, plain_password: str) -> str | None:
        try:
            if self.user_repo.get_by_username(username) or self.user_repo.get_by_email(email):
                return None

            hashed_password = self.password_service.hash_password(plain_password)
            user = self.user_repo.create(username, email, hashed_password)
            if user is None:
                return None

            token = self.token_service.create_token({"sub": username})
            self.cache_service.set_token_username(token, username, user.id)
            return token
        except Exception as error:
            self.logger.error("User registration failed", username=username, error=str(error))
            raise

    def login_user(self, username: str, plain_password: str) -> str | None:
        try:
            user = self.user_repo.get_by_username(username)
            if user is None or not self.password_service.verify_password(plain_password, user.hashed_password):
                return None

            token = self.token_service.create_token({"sub": username})
            self.cache_service.set_token_username(token, username, user.id)
            return token
        except Exception as error:
            self.logger.error("User login failed", username=username, error=str(error))
            raise