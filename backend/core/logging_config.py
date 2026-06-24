"""
Centralized logging configuration using loguru.

All modules should `from loguru import logger` and import this module once
(it is imported in backend.main on startup) so every log line - request
logs, agent invocations, errors - shares the same format and sink.
"""
import sys
import os
from loguru import logger

os.makedirs("logs", exist_ok=True)

logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
           "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO",
    colorize=True,
)
logger.add(
    "logs/app.log",
    rotation="5 MB",
    retention="10 days",
    level="DEBUG",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
)

__all__ = ["logger"]
