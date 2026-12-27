import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(config: dict) -> None:
    path = Path(config["logging"]["file"])
    path.parent.mkdir(parents=True, exist_ok=True)
    handlers = [RotatingFileHandler(path, maxBytes=2_000_000, backupCount=3, encoding="utf-8")]
    logging.basicConfig(level=config["logging"]["level"], handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
