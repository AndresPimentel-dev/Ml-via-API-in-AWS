import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from src.domain.interfaces import ILogger


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        payload.update(getattr(record, "context", {}))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class StructuredLogger(ILogger):
    def __init__(self, name: str = "ml-via-api") -> None:
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        if not any(getattr(handler, "_ml_api_handler", False) for handler in self.logger.handlers):
            handler = logging.StreamHandler(sys.stdout)
            handler.setFormatter(JsonFormatter())
            handler._ml_api_handler = True
            self.logger.addHandler(handler)

    def info(self, message: str, **kwargs: Any) -> None:
        self.logger.info(message, extra={"context": kwargs})

    def error(self, message: str, **kwargs: Any) -> None:
        self.logger.error(message, extra={"context": kwargs})