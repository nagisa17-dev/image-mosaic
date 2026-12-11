# 메인 윈도우: 헤더/툴바/3분할/하단 액션, 단축키, 클립보드, 드래그앤드롭, 일괄 저장 제어
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QFontMetrics, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QAbstractSpinBox, QApplication, QButtonGroup, QCheckBox, QComboBox,
    QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSplitter, QTextEdit, QVBoxLayout,
    QWidget,
)

from app import paths, theme
from app._version import __version__
from app.core.imageio import SUPPORTED_EXTS, ImageLoadError, normalize_mode
from app.core.render import render
from app.core.store import Settings, load_settings, save_settings
from app.gui.canvas import Canvas, Tool
from app.gui.doc_model import DocumentModel
from app.gui.image_list import ImageListPanel
from app.gui.panels import RegionPanel, TemplatePanel
from app.gui.qt_convert import pil_to_qimage, qimage_to_pil
from app.gui.workers import SaveWorker
from app.logging_setup import get_logger
from app.widgets import NoWheelComboBox

logger = get_logger(__name__)

_TOOL_QSS = (f"QPushButton:checked {{ background:{theme.C_ACCENT}; color:#ffffff; "
             f"border-color:{theme.C_ACCENT}; }}")
_TEXT_WIDGETS = (QLineEdit, QAbstractSpinBox, QTextEdit, QPlainTextEdit)
_KEY_TOOLS = {Qt.Key.Key_V: Tool.SELECT, Qt.Key.Key_R: Tool.RECT, Qt.Key.Key_O: Tool.ELLIPSE,
              Qt.Key.Key_P: Tool.POLYGON, Qt.Key.Key_E: Tool.ERASE, Qt.Key.Key_I: Tool.PICK_FILL,
              Qt.Key.Key_T: Tool.PICK_TARGET}


def _expand(paths_in) -> list[Path]:
    """파일은 그대로, 폴더는 1단계 하위의 지원 확장자 파일만 펼친다."""
    out: list[Path] = []
    for p in paths_in:
        p = Path(p)
        if p.is_dir():
            try:
                out.extend(sorted(c for c in p.iterdir()
                                  if c.is_file() and c.suffix.lower() in SUPPORTED_EXTS))
            except OSError:
                logger.warning("폴더를 읽지 못했습니다: %s", p, exc_info=True)
        else:
            out.append(p)
    return out


class MainWindow(QMainWindow):
    def __init__(self, settings_path: Path = paths.SETTINGS_PATH,
                 templates_path: Path = paths.TEMPLATES_PATH) -> None:
        super().__init__()
        self.settings_path = Path(settings_path)
        self.templates_path = Path(templates_path)
        self.settings: Settings = load_settings(self.settings_path)
        self._worker: SaveWorker | None = None
        self._busy = False
        self._save_fails: list[str] = []
        self.save_worker: SaveWorker | None = None

        self.setWindowTitle(f"이미지 모자이크 v{__version__}")
        self.setMinimumSize(1380, 820)
        w, h = self.settings.window
        self.resize(max(w, 1380), max(h, 820))
        self.setAcceptDrops(True)

        self.model = DocumentModel(self.settings.default_fill)
        self.canvas = Canvas(self.model)
        self.image_list = ImageListPanel(self.model)
        self.region_panel = RegionPanel(self.model)
        self.template_panel = TemplatePanel(self.model, self.templates_path)
        self.region_panel.set_target_params(self.settings.tolerance, self.settings.expand)
        self.template_panel.set_coord_mode(self.settings.template_coord_mode)
        self.canvas.target_params = self.region_panel.target_params

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 6)
        root.setSpacing(8)
        root.addWidget(self._build_header())
        root.addLayout(self._build_toolbar())
        root.addWidget(self._build_splitter(), 1)
        root.addLayout(self._build_bottom())
        self.setCentralWidget(central)
        self._build_status_bar()
        self._build_actions()

        self.image_list.add_requested.connect(self.add_dialog)
        self.canvas.message.connect(self._status)
        self.region_panel.message.connect(self._status)
        self.template_panel.message.connect(self._status)
        self.canvas.cursor_info.connect(self._on_cursor_info)
        self.canvas.zoom_changed.connect(lambda z: self.lbl_zoom.setText(f"{z * 100:.0f}%"))
        self.canvas.tool_changed.connect(self._on_tool_changed)
        self.model.history_changed.connect(self._update_undo_buttons)
        self.model.entries_changed.connect(self._update_undo_buttons)

        self._load_settings_to_ui()
        self._update_undo_buttons()
        QApplication.instance().installEventFilter(self)

    # ------------------------------------------------------------ 빌드
    def _build_header(self) -> QWidget:
        frame = QFrame()
        frame.setObjectName("header")
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(12, 8, 12, 8)
        title = QLabel(f"이미지 모자이크 v{__version__}")
        title.setStyleSheet("font-size:17px; font-weight:700;")
        sub = QLabel("영역을 흰색/검정/색상/모자이크/블러로 가립니다")
        sub.setStyleSheet(f"color:{theme.C_MUTED}; font-size:12px;")
        lay.addWidget(title)
        lay.addWidget(sub)
        lay.addStretch(1)

        self.chk_input_folder = QCheckBox("입력 이미지 폴더에 저장")
        self.lbl_dir = QLabel()
        self.lbl_dir.setMinimumWidth(240)
        self.btn_pick_dir = QPushButton("폴더 선택")
        self.btn_open_dir = QPushButton("폴더 열기")
        for b in (self.btn_pick_dir, self.btn_open_dir):
            b.setObjectName("secondary")
        self.edt_suffix = QLineEdit()
        self.edt_suffix.setFixedWidth(110)
        self.cmb_format = NoWheelComboBox()
        for text, data in (("원본 유지", "keep"), ("PNG", "png"), ("JPG", "jpg")):
            self.cmb_format.addItem(text, data)
        lay.addWidget(self.chk_input_folder)
        lay.addWidget(self.lbl_dir)
        lay.addWidget(self.btn_pick_dir)
        lay.addWidget(self.btn_open_dir)
        lay.addSpacing(10)
        lay.addWidget(QLabel("접미사"))
        lay.addWidget(self.edt_suffix)
        lay.addWidget(QLabel("포맷"))
        lay.addWidget(self.cmb_format)

        self.chk_input_folder.toggled.connect(self._on_options_changed)
        self.edt_suffix.editingFinished.connect(self._on_options_changed)
        self.cmb_format.currentIndexChanged.connect(self._on_options_changed)
        self.btn_pick_dir.clicked.connect(self._pick_dir)
        self.btn_open_dir.clicked.connect(self._open_dir)
        return frame

    def _build_toolbar(self) -> QHBoxLayout:
        lay = QHBoxLayout()
        self.tool_group = QButtonGroup(self)
        self.tool_group.setExclusive(True)
        self.tool_buttons: dict[Tool, QPushButton] = {}
        defs = [(Tool.SELECT, "선택 (V)"), (Tool.RECT, "사각형 (R)"), (Tool.ELLIPSE, "타원 (O)"),
                (Tool.POLYGON, "다각형 (P)"), (Tool.ERASE, "지우기 (E)"),
                (Tool.PICK_FILL, "스포이트 채우기색 (I)"), (Tool.PICK_TARGET, "스포이트 대상색 (T)")]
        for tool, text in defs:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setStyleSheet(_TOOL_QSS)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _c=False, t=tool: self.canvas.set_tool(t))
            self.tool_group.addButton(b)
            self.tool_buttons[tool] = b
            lay.addWidget(b)
        self.tool_buttons[Tool.SELECT].setChecked(True)
        lay.addSpacing(12)
        self.btn_undo = QPushButton("실행취소")
        self.btn_redo = QPushButton("다시실행")
        self.btn_fit = QPushButton("화면맞춤")
        self.btn_100 = QPushButton("100%")
        self.btn_orig = QPushButton("원본 보기")
        for b in (self.btn_undo, self.btn_redo, self.btn_fit, self.btn_100, self.btn_orig):
            b.setObjectName("secondary")
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_undo.clicked.connect(lambda: self.model.undo())
        self.btn_redo.clicked.connect(lambda: self.model.redo())
        self.btn_fit.clicked.connect(self.canvas.fit)
        self.btn_100.clicked.connect(lambda: self.canvas.set_zoom(1.0))
        self.btn_orig.pressed.connect(lambda: self.canvas.set_original_view(True))
        self.btn_orig.released.connect(lambda: self.canvas.set_original_view(False))
        for b in (self.btn_undo, self.btn_redo):
            lay.addWidget(b)
        lay.addSpacing(12)
        for b in (self.btn_fit, self.btn_100):
            lay.addWidget(b)
        lay.addSpacing(12)
        lay.addWidget(self.btn_orig)
        lay.addStretch(1)
        return lay

    def _build_splitter(self) -> QSplitter:
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.image_list.setMinimumWidth(200)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 6, 0)
        rl.addWidget(self.region_panel)
        rl.addWidget(self.template_panel)
        rl.addStretch(1)
        scroll.setWidget(right)
        scroll.setMinimumWidth(320)
        self.canvas.setMinimumWidth(300)
        self.splitter.addWidget(self.image_list)
        self.splitter.addWidget(self.canvas)
        self.splitter.addWidget(scroll)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes(self.settings.splitter)
        return self.splitter

    def _build_bottom(self) -> QHBoxLayout:
        lay = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFixedWidth(260)
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet(f"color:{theme.C_MUTED};")
        self.btn_save_cur = QPushButton("현재 저장")
        self.btn_save_checked = QPushButton("체크 저장")
        self.btn_save_all = QPushButton("전체 저장")
        self.btn_save_all.setObjectName("primary")
        self.btn_stop = QPushButton("중단")
        self.btn_stop.setObjectName("danger")
        self.btn_stop.setEnabled(False)
        self.btn_save_cur.clicked.connect(lambda: self.save("current"))
        self.btn_save_checked.clicked.connect(lambda: self.save("checked"))
        self.btn_save_all.clicked.connect(lambda: self.save("all"))
        self.btn_stop.clicked.connect(self._request_stop)
        lay.addWidget(self.progress)
        lay.addWidget(self.lbl_status, 1)
        for b in (self.btn_save_cur, self.btn_save_checked, self.btn_save_all, self.btn_stop):
            lay.addWidget(b)
        return lay

    def _build_status_bar(self) -> None:
        sb = self.statusBar()
        self.lbl_pos = QLabel("")
        self.lbl_pix = QLabel("")
        self.lbl_zoom = QLabel("")
        for lb in (self.lbl_pos, self.lbl_pix, self.lbl_zoom):
            lb.setMinimumWidth(110)
            sb.addPermanentWidget(lb)

    def _build_actions(self) -> None:
        def act(text: str, keys, slot) -> QAction:
            a = QAction(text, self)
            a.setShortcuts([QKeySequence(k) for k in keys])
            a.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            a.triggered.connect(slot)
            self.addAction(a)
            return a

        self.act_undo = act("실행취소", ["Ctrl+Z"], lambda: self.model.undo())
        self.act_redo = act("다시실행", ["Ctrl+Y", "Ctrl+Shift+Z"], lambda: self.model.redo())
        self.act_paste = act("붙여넣기", ["Ctrl+V"], self.paste_from_clipboard)
        self.act_copy = act("결과 복사", ["Ctrl+C"], self.copy_result)
        self.act_fit = act("화면 맞춤", ["Ctrl+0"], self.canvas.fit)
        self.act_100 = act("100%", ["Ctrl+1"], lambda: self.canvas.set_zoom(1.0))
        self.act_add = act("이미지 추가", ["Ctrl+O"], self.add_dialog)
        self.act_save = act("현재 저장", ["Ctrl+S"], lambda: self.save("current"))
        self.act_save_all = act("전체 저장", ["Ctrl+Shift+S"], lambda: self.save("all"))

    # ------------------------------------------------------------ 설정
    def _load_settings_to_ui(self) -> None:
        s = self.settings
        self.chk_input_folder.blockSignals(True)
        self.edt_suffix.blockSignals(True)
        self.cmb_format.blockSignals(True)
        self.chk_input_folder.setChecked(s.use_input_folder)
        self.edt_suffix.setText(s.suffix)
        self.cmb_format.setCurrentIndex(max(0, self.cmb_format.findData(s.out_format)))
        self.chk_input_folder.blockSignals(False)
        self.edt_suffix.blockSignals(False)
        self.cmb_format.blockSignals(False)
        self._update_dir_ui()

    def _update_dir_ui(self) -> None:
        text = str(self.settings.resolved_output_dir())
        fm = QFontMetrics(self.lbl_dir.font())
        self.lbl_dir.setText(fm.elidedText(text, Qt.TextElideMode.ElideMiddle, 300))
        self.lbl_dir.setToolTip(text)
        use = self.chk_input_folder.isChecked()
        self.lbl_dir.setEnabled(not use)
        self.btn_pick_dir.setEnabled(not use)

    def _sync_from_ui(self) -> None:
        s = self.settings
        s.use_input_folder = self.chk_input_folder.isChecked()
        s.suffix = self.edt_suffix.text()
        s.out_format = self.cmb_format.currentData() or "keep"
        s.default_fill = self.model.default_fill
        self.settings = s.clamp()
        if self.edt_suffix.text() != self.settings.suffix:
            self.edt_suffix.setText(self.settings.suffix)
            self._status("접미사가 비었거나 사용할 수 없는 문자가 있어 기본값으로 되돌렸습니다.")

    def _on_options_changed(self, *_a) -> None:
        self._sync_from_ui()
        self._update_dir_ui()

    def set_output_dir(self, path: Path) -> None:
        self.settings.output_dir = str(path)
        self._update_dir_ui()

    def _pick_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "저장 폴더 선택", str(self.settings.resolved_output_dir()))
        if d:
            self.set_output_dir(Path(d))

    def _open_dir(self) -> None:
        target = self.settings.resolved_output_dir()
        cur = self.model.current
        if self.chk_input_folder.isChecked() and cur and cur.source:
            target = cur.source.parent
        target.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    # ------------------------------------------------------------ 상태 표시
    def _status(self, msg: str) -> None:
        self.lbl_status.setText(msg)

    def _on_cursor_info(self, x: float, y: float, hexc: str) -> None:
        self.lbl_pos.setText(f"X {x:.0f}  Y {y:.0f}")
        self.lbl_pix.setText(hexc)

    def _on_tool_changed(self, value: str) -> None:
        b = self.tool_buttons.get(Tool(value))
        if b is not None:
            b.setChecked(True)

    def _update_undo_buttons(self) -> None:
        cur = self.model.current
        can_u = bool(cur and cur.history.can_undo) and not self._busy
        can_r = bool(cur and cur.history.can_redo) and not self._busy
        self.btn_undo.setEnabled(can_u)
        self.btn_redo.setEnabled(can_r)

    # ------------------------------------------------------------ 등록
    def add_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in sorted(SUPPORTED_EXTS))
        files, _ = QFileDialog.getOpenFileNames(self, "이미지 추가", self.settings.last_open_dir,
                                                f"이미지 ({exts})")
        if files:
            self.add_paths([Path(f) for f in files])

    def add_paths(self, paths_in) -> None:
        files = _expand(paths_in)
        if not files:
            return
        n, errors = self.model.add_paths(files)
        self.settings.last_open_dir = str(files[0].parent)
        self._status(f"{n}장을 추가했습니다.")
        if errors:
            QMessageBox.warning(self, "일부 이미지를 열 수 없습니다", "\n".join(errors[:10]))

    def paste_from_clipboard(self) -> None:
        if self._busy:
            return
        cb = QApplication.clipboard()
        md = cb.mimeData()
        if md is None:
            return
        if md.hasUrls():
            local = [Path(u.toLocalFile()) for u in md.urls() if u.isLocalFile()]
            if local:
                self.add_paths(local)
                return
        if md.hasImage():
            q = cb.image()
            if q.isNull():
                self._status("클립보드 이미지를 읽지 못했습니다.")
                return
            pil = normalize_mode(qimage_to_pil(q))
            if pil.mode == "RGBA" and pil.getchannel("A").getextrema()[0] == 255:
                pil = pil.convert("RGB")
            eid = self.model.add_pil(pil, f"clipboard_{datetime.now():%Y%m%d_%H%M%S}")
            self.model.set_current(eid)
            self._status("클립보드 이미지를 추가했습니다.")
        else:
            self._status("붙여넣을 이미지가 없습니다.")

    def copy_result(self) -> None:
        cur = self.model.current
        if cur is None:
            self._status("복사할 이미지가 없습니다.")
            return
        try:
            loaded = self.model.loaded_for(cur.id)
            out = render(loaded.image, cur.history.current)
        except (ImageLoadError, ValueError, MemoryError) as e:
            self._status(f"결과를 복사하지 못했습니다. {e}")
            return
        QApplication.clipboard().setImage(pil_to_qimage(out))
        self._status("결과 이미지를 클립보드에 복사했습니다.")

    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        if self._busy:
            return
        local = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
        if local:
            self.add_paths(local)
            e.acceptProposedAction()

    # ------------------------------------------------------------ 키
    def eventFilter(self, obj, ev) -> bool:
        t = ev.type()
        if t not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            return False
        if not isinstance(obj, QWidget) or obj.window() is not self:
            return False
        return self._handle_key(obj, ev, t == QEvent.Type.KeyPress)

    def _handle_key(self, obj: QWidget, ev, press: bool) -> bool:
        if ev.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                             | Qt.KeyboardModifier.MetaModifier):
            return False
        if isinstance(obj, _TEXT_WIDGETS) or (isinstance(obj, QComboBox) and obj.isEditable()):
            return False
        key = ev.key()
        in_image_list = isinstance(obj, QAbstractItemView) and self.image_list.isAncestorOf(obj)
        if key == Qt.Key.Key_B:
            if not ev.isAutoRepeat():
                self.canvas.set_original_view(press)
            return True
        if not press:
            return False
        if key in _KEY_TOOLS:
            if not self._busy:
                self.canvas.set_tool(_KEY_TOOLS[key])
            return True
        if key == Qt.Key.Key_Delete and not in_image_list:
            return self.canvas.key_action("delete")
        if key == Qt.Key.Key_Backspace:
            return self.canvas.key_action("backspace")
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            return self.canvas.key_action("enter")
        if key == Qt.Key.Key_Escape:
            return self.canvas.key_action("escape")
        if key in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown) and not isinstance(obj, QAbstractItemView):
            if not self._busy:
                self._step_image(-1 if key == Qt.Key.Key_PageUp else 1)
            return True
        return False

    def _step_image(self, d: int) -> None:
        ents = self.model.entries
        cur = self.model.current
        if not ents or cur is None:
            return
        i = ents.index(cur) + d
        if 0 <= i < len(ents):
            self.model.set_current(ents[i].id)

    # ------------------------------------------------------------ 저장
    @property
    def is_busy(self) -> bool:
        return self._busy

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.canvas.set_busy(busy)
        for w in (self.image_list, self.region_panel, self.template_panel,
                  self.btn_save_cur, self.btn_save_checked, self.btn_save_all,
                  self.chk_input_folder, self.edt_suffix, self.cmb_format,
                  self.btn_pick_dir, self.btn_open_dir):
            w.setEnabled(not busy)
        for b in self.tool_buttons.values():
            b.setEnabled(not busy)
        self.btn_stop.setEnabled(busy)
        if not busy:
            self._update_dir_ui()
            self.region_panel.refresh()
        self._update_undo_buttons()

    def save(self, scope: str) -> None:
        if self._worker is not None or self._busy:
            return
        if scope == "current":
            ents = [self.model.current] if self.model.current else []
        elif scope == "checked":
            ents = [e for e in self.model.entries if e.checked]
        else:
            ents = list(self.model.entries)
        if not ents:
            self._status("저장할 이미지가 없습니다. (체크 저장은 체크한 이미지만 저장합니다)")
            return
        self._sync_from_ui()
        self._update_dir_ui()
        jobs = [dict(entry_id=e.id, source=e.source, pil=e.pil, regions=e.history.current,
                     fallback_stem=Path(e.name).stem) for e in ents]
        w = SaveWorker(jobs, self.settings.save_options(), self)
        w.status_signal.connect(self._status)
        w.progress_signal.connect(self.progress.setValue)
        w.item_signal.connect(self._on_save_item)
        w.finished_signal.connect(self._on_save_finished)
        w.error_signal.connect(lambda m: self._status(f"저장 중 오류가 발생했습니다. {m}"))
        w.log_signal.connect(lambda lv, m: logger.info("%s %s", lv, m))
        self._save_fails = []
        self._worker = w
        self.save_worker = w
        self.progress.setValue(0)
        self._set_busy(True)
        w.start()

    def _request_stop(self) -> None:
        if self._worker is not None:
            self._worker.request_stop()
            self._status("중단하는 중입니다.")

    def _on_save_item(self, d: dict) -> None:
        if not d.get("ok"):
            e = self.model.entry(d.get("entry_id", ""))
            self._save_fails.append(f"{e.name if e else '?'}: {d.get('error', '')}")

    def _on_save_finished(self, d: dict) -> None:
        w = self._worker
        if w is not None:
            w.wait(5000)
            self._worker = None
            w.deleteLater()
        self._set_busy(False)
        msg = f"성공 {d['ok']} / 실패 {d['fail']} / 건너뜀 {d['skipped']}"
        if d.get("stopped"):
            msg += " (중단됨)"
        self._status(msg)
        if self._save_fails:
            QMessageBox.warning(self, "저장 실패 목록", "\n".join(self._save_fails[:20]))

    # ------------------------------------------------------------ 종료
    def closeEvent(self, e) -> None:
        if self._worker is not None:
            self._worker.request_stop()
            self._worker.wait(5000)
        QApplication.instance().removeEventFilter(self)
        self._sync_from_ui()
        s = self.settings
        s.window = [self.width(), self.height()]
        s.splitter = list(self.splitter.sizes())
        s.tolerance, s.expand = self.region_panel.target_params()
        s.template_coord_mode = self.template_panel.coord_mode()
        try:
            save_settings(s, self.settings_path)
        except OSError:
            logger.warning("설정 저장 실패", exc_info=True)
        super().closeEvent(e)
