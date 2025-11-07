from __future__ import annotations

from loguru import logger

from acce_backend.config.settings import get_settings


def configure_logging() -> None:
    settings = get_settings()
    logger.remove()
    logger.add(lambda msg: print(msg, end=""), level=settings.log_level)
