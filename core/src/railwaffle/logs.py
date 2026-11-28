import json
import logging
import os
import sys
import time
from pathlib import Path

from railwaffle import REPO_ROOT


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + "Z",
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        payload.update(getattr(record, "fields", {}))
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


_configured = False


def _configure() -> None:
    global _configured
    if _configured:
        return
    root = logging.getLogger("railwaffle")
    root.setLevel(os.environ.get("RW_LOG_LEVEL", "INFO"))
    log_dir = Path(os.environ.get("RW_LOG_DIR", REPO_ROOT / "logs"))
    log_dir.mkdir(parents=True, exist_ok=True)
    for handler in (logging.FileHandler(log_dir / "railwaffle.log", encoding="utf-8"),
                    logging.StreamHandler(sys.stderr)):
        handler.setFormatter(_JsonFormatter())
        root.addHandler(handler)
    _configured = True


def get_logger(name: str) -> logging.Logger:
    _configure()
    return logging.getLogger(f"railwaffle.{name}")


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO, **fields) -> None:
    logger.log(level, event, extra={"fields": fields})
