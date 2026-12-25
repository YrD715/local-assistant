"""App lifecycle logs only: no questions, target paths, settings or captures."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(folder: Path) -> logging.Logger:
    logger = logging.getLogger("local_assistant.lifecycle")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in tuple(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    handler = RotatingFileHandler(
        folder / "assistant.log", maxBytes=256_000, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def close_logging(logger: logging.Logger) -> None:
    for handler in tuple(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
