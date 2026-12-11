# 실행 환경(개발/PyInstaller)별 쓰기 경로와 리소스 경로를 결정하는 모듈
import sys
from pathlib import Path

_FROZEN = bool(getattr(sys, "frozen", False))

if _FROZEN:
    RUNTIME_ROOT: Path = Path(sys.executable).parent
else:
    RUNTIME_ROOT = Path(__file__).resolve().parent.parent

SETTINGS_PATH = RUNTIME_ROOT / "settings.json"
TEMPLATES_PATH = RUNTIME_ROOT / "templates.json"
LOG_DIR = RUNTIME_ROOT / "logs"
DEFAULT_OUTPUT_DIR = RUNTIME_ROOT / "output"


def resource_path(rel: str) -> Path:
    """읽기 전용 리소스 경로. frozen 이면 sys._MEIPASS 기준."""
    if _FROZEN:
        return Path(getattr(sys, "_MEIPASS", RUNTIME_ROOT)) / rel
    return RUNTIME_ROOT / rel
