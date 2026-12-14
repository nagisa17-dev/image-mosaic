# 좌측 이미지 목록 패널: 체크박스 + 썸네일 지연 로드 + 추가/제거/전체 체크
from PIL import Image, ImageOps
from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QGridLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QStackedWidget,
    QVBoxLayout, QWidget,
)

from app.core.imageio import normalize_mode
from app.gui.doc_model import DocumentModel, ImageEntry
from app.gui.qt_convert import pil_to_qimage
from app.i18n import TextBinder, t
from app.logging_setup import get_logger

logger = get_logger(__name__)

THUMB = 64


def _make_icon(entry: ImageEntry) -> QIcon:
    if entry.pil is not None:
        im = entry.pil.copy()
    else:
        with Image.open(entry.source) as src:
            src.draft("RGB", (THUMB * 4, THUMB * 4))
            im = ImageOps.exif_transpose(src)
    im.thumbnail((THUMB * 2, THUMB * 2))
    pix = QPixmap.fromImage(pil_to_qimage(normalize_mode(im)))
    return QIcon(pix.scaled(THUMB, THUMB, Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation))


class ImageListPanel(QWidget):
    add_requested = Signal()

    def __init__(self, model: DocumentModel, parent=None) -> None:
        super().__init__(parent)
        self._model = model
        self._updating = False
        self._icons: dict[str, QIcon] = {}
        self._items: dict[str, QListWidgetItem] = {}
        self._queue: list[str] = []
        self._thumb_scheduled = False

        self._tx = TextBinder()
        self._stack = QStackedWidget()
        empty = QLabel()
        self._tx.bind(empty.setText, "drop_hint")
        empty.setObjectName("emptyState")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setWordWrap(True)
        self._stack.addWidget(empty)
        self.list = QListWidget()
        self.list.setIconSize(QSize(THUMB, THUMB))
        self.list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self._stack.addWidget(self.list)

        self.btn_add = QPushButton()
        self.btn_remove = QPushButton()
        self.btn_all = QPushButton()
        self.btn_none = QPushButton()
        for b, key in ((self.btn_add, "add"), (self.btn_remove, "remove"),
                       (self.btn_all, "check_all"), (self.btn_none, "uncheck_all")):
            self._tx.bind(b.setText, key)
        for b in (self.btn_add, self.btn_remove, self.btn_all, self.btn_none):
            b.setObjectName("secondary")
        grid = QGridLayout()
        grid.setSpacing(6)
        grid.addWidget(self.btn_add, 0, 0)
        grid.addWidget(self.btn_remove, 0, 1)
        grid.addWidget(self.btn_all, 1, 0)
        grid.addWidget(self.btn_none, 1, 1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._stack, 1)
        lay.addLayout(grid)

        self.btn_add.clicked.connect(self.add_requested.emit)
        self.btn_remove.clicked.connect(self._remove)
        self.btn_all.clicked.connect(lambda: model.set_all_checked(True))
        self.btn_none.clicked.connect(lambda: model.set_all_checked(False))
        self.list.currentRowChanged.connect(self._on_row)
        self.list.itemChanged.connect(self._on_item_changed)
        model.entries_changed.connect(self._sync)
        model.current_changed.connect(lambda _i: self._select_current())
        self._sync()

    def _label(self, e: ImageEntry) -> str:
        return e.name + (t("first_frame_only") if e.animated else "")

    def retranslate(self) -> None:
        self._tx.apply()
        self._sync()

    def _sync(self) -> None:
        self._updating = True
        try:
            entries = self._model.entries
            ids = [e.id for e in entries]
            shown = [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]
            if ids != shown:
                self.list.clear()
                self._items.clear()
                for e in entries:
                    it = QListWidgetItem()
                    it.setData(Qt.ItemDataRole.UserRole, e.id)
                    it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    it.setSizeHint(QSize(0, THUMB + 8))
                    self.list.addItem(it)
                    self._items[e.id] = it
            for e in entries:
                it = self._items[e.id]
                it.setText(self._label(e))
                it.setToolTip(str(e.source) if e.source else e.name)
                it.setCheckState(Qt.CheckState.Checked if e.checked else Qt.CheckState.Unchecked)
                icon = self._icons.get(e.id)
                if icon is not None:
                    it.setIcon(icon)
                elif e.id not in self._queue:
                    self._queue.append(e.id)
            self._stack.setCurrentIndex(1 if entries else 0)
            self._select_current_inner()
        finally:
            self._updating = False
        self._schedule_thumb()

    def _select_current(self) -> None:
        self._updating = True
        try:
            self._select_current_inner()
        finally:
            self._updating = False

    def _select_current_inner(self) -> None:
        cur = self._model.current
        row = -1
        if cur:
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.ItemDataRole.UserRole) == cur.id:
                    row = i
                    break
        self.list.setCurrentRow(row)

    def _on_row(self, row: int) -> None:
        if self._updating:
            return
        it = self.list.item(row) if row >= 0 else None
        self._model.set_current(it.data(Qt.ItemDataRole.UserRole) if it else "")

    def _on_item_changed(self, it: QListWidgetItem) -> None:
        if self._updating:
            return
        self._model.set_checked(it.data(Qt.ItemDataRole.UserRole),
                                it.checkState() == Qt.CheckState.Checked)

    def _remove(self) -> None:
        ids = [e.id for e in self._model.entries if e.checked]
        if not ids and self._model.current:
            ids = [self._model.current.id]
        self._model.remove(ids)

    # ------------------------------------------------------------ 썸네일(메인 스레드, 한 장씩)
    def _schedule_thumb(self) -> None:
        if self._queue and not self._thumb_scheduled:
            self._thumb_scheduled = True
            QTimer.singleShot(0, self._next_thumb)

    def _next_thumb(self) -> None:
        self._thumb_scheduled = False
        while self._queue:
            eid = self._queue.pop(0)
            e = self._model.entry(eid)
            if e is None or eid in self._icons:
                continue
            try:
                icon = _make_icon(e)
            except Exception:  # 파일 경계: 썸네일 실패는 아이콘 없이 진행
                logger.warning("썸네일 생성 실패: %s", e.name, exc_info=True)
                self._icons[eid] = QIcon()
                break
            self._icons[eid] = icon
            it = self._items.get(eid)
            if it is not None:
                it.setIcon(icon)
            break
        self._schedule_thumb()
