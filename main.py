# 이미지 모자이크 앱 진입점: stdout 가드, 로깅, excepthook, 전역 테마 적용
import os
import sys

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app import paths  # noqa: E402
from app.gui.style import app_stylesheet  # noqa: E402
from app.i18n import t  # noqa: E402
from app.logging_setup import get_logger, setup_logging  # noqa: E402

logger = get_logger(__name__)


def _excepthook(exc_type, exc, tb) -> None:
    logger.error("처리되지 않은 예외", exc_info=(exc_type, exc, tb))
    if QApplication.instance() is not None:
        QMessageBox.critical(None, t("error_title"), t("crash_msg", e=exc))


def main() -> int:
    setup_logging()
    sys.excepthook = _excepthook
    app = QApplication(sys.argv)
    icon = paths.resource_path("assets/icon.ico")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    app.setStyleSheet(app_stylesheet())
    from app.gui.main_window import MainWindow
    win = MainWindow(settings_path=paths.SETTINGS_PATH, templates_path=paths.TEMPLATES_PATH)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
