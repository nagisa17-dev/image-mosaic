# 회전 파일 로그(LOG_DIR/app.log, UTF-8)를 설정하고 로거를 제공하는 모듈
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app import paths

_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def setup_logging() -> Path:
    log_path = paths.LOG_DIR / "app.log"
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if any(getattr(h, "_image_mosaic", False) for h in root.handlers):
        return log_path
    try:
        paths.LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter(_FORMAT))
        handler._image_mosaic = True  # type: ignore[attr-defined]
        root.addHandler(handler)
    except OSError:
        pass  # 로그 파일을 못 만들어도 앱은 계속 동작해야 한다
    return log_path


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
