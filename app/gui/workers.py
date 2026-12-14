# 일괄 저장을 백그라운드에서 수행하는 QThread 워커 (QPixmap 사용 금지)
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from app.core.imageio import SaveOptions, export_one, load_image
from app.i18n import t
from app.logging_setup import get_logger

logger = get_logger(__name__)


class SaveWorker(QThread):
    log_signal = Signal(str, str)
    progress_signal = Signal(int)
    status_signal = Signal(str)
    item_signal = Signal(dict)
    finished_signal = Signal(dict)
    error_signal = Signal(str)

    def __init__(self, jobs: list[dict], opts: SaveOptions, parent=None) -> None:
        super().__init__(parent)
        self._jobs = jobs
        self._opts = opts
        self._stop = False

    def request_stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        ok = fail = skipped = 0
        stopped = False
        total = max(1, len(self._jobs))
        try:
            for i, job in enumerate(self._jobs):
                if self._stop:
                    stopped = True
                    break
                name = job["fallback_stem"]
                self.status_signal.emit(t("saving", i=i + 1, n=len(self._jobs), name=name))
                if not job["regions"]:
                    skipped += 1
                    self.log_signal.emit("INFO", t("skipped_log", name=name))
                else:
                    try:
                        img, icc = job["pil"], None
                        if img is None:
                            loaded = load_image(Path(job["source"]))
                            img, icc = loaded.image, loaded.icc
                        out = export_one(img, icc, job["source"], job["regions"], self._opts, name)
                        ok += 1
                        self.item_signal.emit({"entry_id": job["entry_id"], "ok": True,
                                               "out_path": str(out), "error": ""})
                    except Exception as e:  # 장별 실패는 기록하고 계속 진행
                        fail += 1
                        logger.warning("저장 실패: %s", name, exc_info=True)
                        self.item_signal.emit({"entry_id": job["entry_id"], "ok": False,
                                               "out_path": "", "error": str(e)})
                self.progress_signal.emit(int((i + 1) * 100 / total))
        except Exception as e:  # 워커 최상위 루프
            logger.exception("저장 워커 오류")
            self.error_signal.emit(str(e))
        self.finished_signal.emit({"ok": ok, "fail": fail, "skipped": skipped, "stopped": stopped})
