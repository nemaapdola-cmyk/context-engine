"""Logging configuration using Loguru."""

import sys
from pathlib import Path
from typing import Optional

from loguru import logger

from src.core.config import get_settings

settings = get_settings()


def setup_logger(
    log_file: Optional[Path] = None,
    level: Optional[str] = None,
) -> None:
    """
    Configure logger with custom settings.

    Args:
        log_file: Optional path to log file
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    # Remove default handler
    logger.remove()

    # Set log level
    log_level = level or settings.log_level

    # Add console handler with colors
    logger.add(
        sys.stderr,
        format=settings.log_format,
        level=log_level,
        colorize=True,
        backtrace=True,
        diagnose=True,
    )

    # Add file handler if specified
    if log_file:
        logger.add(
            log_file,
            rotation="100 MB",
            retention="30 days",
            compression="zip",
            format=settings.log_format,
            level=log_level,
            backtrace=True,
            diagnose=True,
        )

    logger.info(f"Logger initialized with level: {log_level}")


# Initialize logger on import
setup_logger()


def get_logger() -> logger:
    """Get logger instance."""
    return logger
