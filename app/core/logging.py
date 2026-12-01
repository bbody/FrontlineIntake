import logging


def setup_logging(level: int = logging.INFO) -> None:
    """Make app loggers visible when running under uvicorn (Celery configures its own)."""
    app_logger = logging.getLogger("app")
    if app_logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    app_logger.addHandler(handler)
    app_logger.setLevel(level)
