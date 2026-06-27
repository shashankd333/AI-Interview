import logging
import sys
from app.core.config import settings

# Try to import pythonjsonlogger, but make it optional
try:
    from pythonjsonlogger import jsonlogger
    JSON_LOGGER_AVAILABLE = True
except ImportError:
    JSON_LOGGER_AVAILABLE = False
    logging.warning("pythonjsonlogger not installed. Using standard logging format.")

def setup_logging():
    """
    Sets up structured logging for the application.
    """
    log_level = settings.LOG_LEVEL.upper()

    # Get the root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Remove any existing handlers to prevent duplicate logs
    if root_logger.handlers:
        for handler in root_logger.handlers:
            root_logger.removeHandler(handler)

    # Create a formatter
    if JSON_LOGGER_AVAILABLE:
        # Use JSON formatter if available
        formatter = jsonlogger.JsonFormatter(
            fmt='%(levelname)s %(asctime)s %(filename)s %(lineno)d %(message)s',
            json_ensure_ascii=False
        )
    else:
        # Use standard formatter as fallback
        formatter = logging.Formatter(
            '%(levelname)s - %(asctime)s - %(name)s - %(filename)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

    # Create a console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)

    # Configure uvicorn loggers to use our setup
    # Uvicorn's default loggers might interfere, so we disable their propagation
    # and ensure they use our root logger configuration.
    logging.getLogger("uvicorn.access").handlers = []
    logging.getLogger("uvicorn.access").propagate = False
    logging.getLogger("uvicorn.error").handlers = []
    logging.getLogger("uvicorn.error").propagate = False
    logging.getLogger("uvicorn").handlers = []
    logging.getLogger("uvicorn").propagate = False

    # Example of how to use it:
    # logger = logging.getLogger(__name__)
    # logger.info("Application started", extra={"context": "startup"})

    print(f"Logging configured with level: {log_level} (JSON: {JSON_LOGGER_AVAILABLE})")

# Call setup_logging when this module is imported
setup_logging()
