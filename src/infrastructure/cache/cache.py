import json
import redis
from typing import Any
from src.domain.interfaces import CacheServiceUsername


class CacheServices(CacheServiceUsername):
    
    def __init__(self, redis_client):
        self._client = redis_client
        self._local_fallback: dict[str, str] = {}

    def _get_client(self):
        return self._client

    def set_token_username(self, token: str, username: str, user_id: int, ttl_seconds: int = 1800) -> None:
        """Store a user session with a time-to-live."""
        client = self._get_client()
        data_store = json.dumps({"username": username, "user_id": user_id})
        try:
            if client:
                client.set(f"user:{token}", data_store,  ex=ttl_seconds)
            else:
                self._local_fallback[token] = data_store
        except redis.RedisError:
            self._local_fallback[token] = data_store
        return None

    def get_username(self, token: str) -> dict[str, Any] | None:
        """Return a cached user or use the local fallback when Redis fails."""
        client = self._get_client()
        try:
            raw_data = client.get(f"user:{token}") if client else None
        except redis.RedisError:
            raw_data = None

        cached_user = self._decode_user(raw_data)
        if cached_user is not None:
            return cached_user
        return self._decode_user(self._local_fallback.get(token))

    @staticmethod
    def _decode_user(raw_data: str | bytes | None) -> dict[str, Any] | None:
        if raw_data is None:
            return None
        try:
            value = json.loads(raw_data)
        except (json.JSONDecodeError, TypeError):
            return None
        if not isinstance(value, dict) or set(value) != {"username", "user_id"}:
            return None
        if not isinstance(value["username"], str) or type(value["user_id"]) is not int or value["user_id"] <= 0:
            return None
        return value

    def delete_username(self, token: str) -> None:
        """Delete a cached user session."""
        client = self._get_client()
        # Eliminar del respaldo local
        self._local_fallback.pop(token, None)
        # Eliminar de Redis
        try:
            if client:
                client.delete(f"user:{token}")
        except redis.RedisError:
            return None