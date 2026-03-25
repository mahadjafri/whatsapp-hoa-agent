"""
Centralized logging configuration
"""
import logging
import sys
from src.config import Config


def setup_logging():
    """
    Configure root logger with appropriate format and level.
    JSON-style format in production, human-readable in development.
    """
    level = getattr(logging, Config.LOG_LEVEL.upper(), logging.INFO)

    if Config.FLASK_ENV == 'production':
        fmt = '{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}'
    else:
        fmt = '%(asctime)s [%(levelname)s] %(name)s: %(message)s'

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(fmt))

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)

    # Silence noisy third-party loggers
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
