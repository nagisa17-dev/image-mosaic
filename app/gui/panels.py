# 우측 패널: 영역 목록/속성 편집(RegionPanel)과 템플릿 저장/적용(TemplatePanel)
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QGridLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QRadioButton,
    QVBoxLayout,
)

from app import theme
from app.core.model import (
    EllipseShape, Fill, FillKind, PolygonShape, Region, TargetColor, Template, apply_template,
    hex_to_rgb, rgb_to_hex,
)
from app.core.store import load_templates, save_templates
from app.gui.doc_model import DocumentModel
from app.i18n import TextBinder, t
from app.i18n import t as tr  # 지역변수 t(Template) 와 겹치는 메서드용
from app.logging_setup import get_logger
from app.widgets import NoWheelComboBox, NoWheelDoubleSpinBox, NoWheelSpinBox

logger = get_logger(__name__)

_KIND_KEY = {FillKind.WHITE: "fill_white", FillKind.BLACK: "fill_black", FillKind.COLOR: "fill_color",
             FillKind.MOSAIC: "fill_mosaic", FillKind.BLUR: "fill_blur"}
_KINDS = (FillKind.WHITE, FillKind.BLACK, FillKind.COLOR, FillKind.MOSAIC, FillKind.BLUR)


def _muted() -> QLabel:
    lb = QLabel()
    lb.setWordWrap(True)
    lb.setStyleSheet(f"color:{theme.C_MUTED}; font-size:12px;")
    return lb


def _region_text(n: int, r: Region) -> str:
    shape = t("shape_polygon" if isinstance(r.shape, PolygonShape)
              else "shape_ellipse" if isinstance(r.shape, EllipseShape) else "shape_rect")
    f = r.fill
    if f.kind == FillKind.MOSAIC:
        fill = f"{t('fill_mosaic')} {f.block}"
    elif f.kind == FillKind.BLUR:
        fill = f"{t('fill_blur')} {f.blur_radius:g}"
    elif f.kind == FillKind.COLOR:
        fill = f"{t('fill_color')} {rgb_to_hex(f.color)}"
    else:
        fill = t(_KIND_KEY[f.kind])
    tail = t("color_only_tail") if f.target else ""
    return f"#{n} {shape} - {fill}{tail}"


class RegionPanel(QGroupBox):
    message = Signal(str)

    def __init__(self, model: DocumentModel, parent=None) -> None:
        super().__init__(parent)
        self._tx = TextBinder()
        self._tx.bind(self.setTitle, "regions")
        self._model = model
        self._loading = False
        self._shown: list[tuple[str, str]] = []

        self.list = QListWidget()
        self.list.setMinimumHeight(130)
        self.btn_up = QPushButton()
        self.btn_down = QPushButton()
        self.btn_del = QPushButton()
        for b, key in ((self.btn_up, "up"), (self.btn_down, "down"), (self.btn_del, "delete")):
            self._tx.bind(b.setText, key)
        self.btn_del.setObjectName("danger")
        for b in (self.btn_up, self.btn_down):
            b.setObjectName("secondary")
        row = QHBoxLayout()
        row.addWidget(self.btn_up)
        row.addWidget(self.btn_down)
        row.addWidget(self.btn_del)

        self.cmb_kind = NoWheelComboBox()
        for i, k in enumerate(_KINDS):
            self.cmb_kind.addItem("", k.value)
            self._tx.bind(lambda s, i=i: self.cmb_kind.setItemText(i, s), _KIND_KEY[k])
        self.edt_color = QLineEdit()
        self.edt_color.setMaxLength(7)
        self.btn_swatch = QPushButton()
        self.btn_swatch.setFixedSize(30, 28)
        self.spn_block = NoWheelSpinBox()
        self.spn_block.setRange(4, 256)
        self.spn_block.setSuffix(" px")
        self.spn_blur = NoWheelDoubleSpinBox()
        self.spn_blur.setRange(2.0, 100.0)
        self.spn_blur.setDecimals(1)
        self.note_blur = _muted()
        self._tx.bind(self.note_blur.setText, "blur_note")
        self.chk_target = QCheckBox()
        self._tx.bind(self.chk_target.setText, "color_only")
        self.edt_target = QLineEdit("#000000")
        self.edt_target.setMaxLength(7)
        self.spn_tol = NoWheelSpinBox()
        self.spn_tol.setRange(0, 255)
        self.spn_tol.setValue(50)
        self.spn_exp = NoWheelSpinBox()
        self.spn_exp.setRange(0, 10)
        self.spn_exp.setValue(2)
        self.spn_exp.setSuffix(" px")

        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.addWidget(self._label("fill"), 0, 0)
        g.addWidget(self.cmb_kind, 0, 1, 1, 2)
        g.addWidget(self._label("color"), 1, 0)
        g.addWidget(self.edt_color, 1, 1)
        g.addWidget(self.btn_swatch, 1, 2)
        g.addWidget(self._label("mosaic_block"), 2, 0)
        g.addWidget(self.spn_block, 2, 1, 1, 2)
        g.addWidget(self._label("blur_strength"), 3, 0)
        g.addWidget(self.spn_blur, 3, 1, 1, 2)
        g.addWidget(self.note_blur, 4, 0, 1, 3)
        g.addWidget(self.chk_target, 5, 0, 1, 3)
        g.addWidget(self._label("target_color"), 6, 0)
        g.addWidget(self.edt_target, 6, 1, 1, 2)
        g.addWidget(self._label("tolerance"), 7, 0)
        g.addWidget(self.spn_tol, 7, 1, 1, 2)
        g.addWidget(self._label("expand_edge"), 8, 0)
        g.addWidget(self.spn_exp, 8, 1, 1, 2)
        self.hint = _muted()
        self._tx.bind(self.hint.setText, "default_hint")

        lay = QVBoxLayout(self)
        lay.addWidget(self.list)
        lay.addLayout(row)
        lay.addLayout(g)
        lay.addWidget(self.hint)

        self.list.itemSelectionChanged.connect(self._on_list_selection)
        self.btn_up.clicked.connect(lambda: self._move_layer(+1))
        self.btn_down.clicked.connect(lambda: self._move_layer(-1))
        self.btn_del.clicked.connect(self._delete)
        self.cmb_kind.currentIndexChanged.connect(self._on_kind)
        self.edt_color.editingFinished.connect(self._on_color)
        self.btn_swatch.clicked.connect(self._pick_swatch)
        self.spn_block.editingFinished.connect(lambda: self._apply(block=self.spn_block.value()))
        self.spn_blur.editingFinished.connect(lambda: self._apply(blur_radius=self.spn_blur.value()))
        self.chk_target.toggled.connect(self._on_target_toggled)
        self.edt_target.editingFinished.connect(self._on_target_color)
        self.spn_tol.editingFinished.connect(self._on_target_params)
        self.spn_exp.editingFinished.connect(self._on_target_params)

        model.regions_changed.connect(lambda _i: self.refresh())
        model.current_changed.connect(lambda _i: self.refresh())
        model.selection_changed.connect(lambda _i: self.refresh())
        model.default_fill_changed.connect(self.refresh)
        self.refresh()

    def _label(self, key: str) -> QLabel:
        lb = QLabel()
        self._tx.bind(lb.setText, key)
        return lb

    def retranslate(self) -> None:
        self._loading = True
        try:
            self._tx.apply()
        finally:
            self._loading = False
        self._shown = []
        self.refresh()

    # ------------------------------------------------------------ 외부 노출
    def target_params(self) -> tuple[int, int]:
        return self.spn_tol.value(), self.spn_exp.value()

    def set_target_params(self, tol: int, exp: int) -> None:
        self.spn_tol.setValue(tol)
        self.spn_exp.setValue(exp)

    # ------------------------------------------------------------ 뷰 갱신
    def refresh(self) -> None:
        if self._loading:
            return
        self._loading = True
        try:
            cur = self._model.current
            regions = cur.history.current if cur else ()
            shown = [(r.id, _region_text(i + 1, r)) for i, r in reversed(list(enumerate(regions)))]
            if shown != self._shown:
                self.list.clear()
                for rid, text in shown:
                    it = QListWidgetItem(text)
                    it.setData(Qt.ItemDataRole.UserRole, rid)
                    self.list.addItem(it)
                self._shown = shown
            sel_id = self._model.selected_id
            row = next((i for i, (rid, _t) in enumerate(shown) if rid == sel_id), -1)
            self.list.setCurrentRow(row)
            reg = self._model.selected_region()
            f = reg.fill if reg else self._model.default_fill
            self._load_fill(f, reg is not None)
            idx = regions.index(reg) if reg else -1
            self.btn_del.setEnabled(reg is not None)
            self.btn_up.setEnabled(reg is not None and idx < len(regions) - 1)
            self.btn_down.setEnabled(reg is not None and idx > 0)
        finally:
            self._loading = False

    def _load_fill(self, f: Fill, has_region: bool) -> None:
        self.cmb_kind.setCurrentIndex(self.cmb_kind.findData(f.kind.value))
        self.edt_color.setText(rgb_to_hex(f.color))
        self.btn_swatch.setStyleSheet(
            f"background:{rgb_to_hex(f.color)}; border:1px solid {theme.C_BORDER}; border-radius:4px;")
        self.spn_block.setValue(f.block)
        self.spn_blur.setValue(f.blur_radius)
        self.chk_target.setChecked(f.target is not None)
        if f.target is not None:
            self.edt_target.setText(rgb_to_hex(f.target.rgb))
            self.spn_tol.setValue(f.target.tolerance)
            self.spn_exp.setValue(f.target.expand)
        k = f.kind
        self.edt_color.setEnabled(k == FillKind.COLOR)
        self.btn_swatch.setEnabled(k == FillKind.COLOR)
        self.spn_block.setEnabled(k == FillKind.MOSAIC)
        self.spn_blur.setEnabled(k == FillKind.BLUR)
        self.note_blur.setVisible(k == FillKind.BLUR)
        self.chk_target.setEnabled(has_region)
        t_on = has_region and f.target is not None
        self.edt_target.setEnabled(t_on)
        self.spn_tol.setEnabled(t_on)
        self.spn_exp.setEnabled(t_on)
        self.hint.setVisible(not has_region)

    # ------------------------------------------------------------ 편집
    def _base_fill(self) -> Fill:
        reg = self._model.selected_region()
        return reg.fill if reg else self._model.default_fill

    def _apply(self, **changes) -> None:
        if self._loading:
            return
        new = replace(self._base_fill(), **changes)
        reg = self._model.selected_region()
        if reg:
            self._model.set_region_fill(reg.id, new)
        else:
            self._model.set_default_fill(new)

    def _on_kind(self, _i: int) -> None:
        if self._loading:
            return
        self._apply(kind=FillKind(self.cmb_kind.currentData()))

    def _parse(self, edit: QLineEdit, fallback: tuple[int, int, int]) -> tuple[int, int, int] | None:
        try:
            return hex_to_rgb(edit.text())
        except ValueError:
            self.message.emit(t("bad_color"))
            edit.setText(rgb_to_hex(fallback))
            return None

    def _on_color(self) -> None:
        if self._loading:
            return
        rgb = self._parse(self.edt_color, self._base_fill().color)
        if rgb is not None:
            self._apply(color=rgb)

    def _pick_swatch(self) -> None:
        c = QColorDialog.getColor(QColor(*self._base_fill().color), self, t("pick_color_title"))
        if c.isValid():
            self._apply(color=(c.red(), c.green(), c.blue()))

    def _on_target_toggled(self, on: bool) -> None:
        if self._loading:
            return
        if not on:
            self._apply(target=None)
            return
        try:
            rgb = hex_to_rgb(self.edt_target.text())
        except ValueError:
            rgb = (0, 0, 0)
        self._apply(target=TargetColor(rgb, self.spn_tol.value(), self.spn_exp.value()))

    def _on_target_color(self) -> None:
        t = self._base_fill().target
        if self._loading or t is None:
            return
        rgb = self._parse(self.edt_target, t.rgb)
        if rgb is not None:
            self._apply(target=replace(t, rgb=rgb))

    def _on_target_params(self) -> None:
        t = self._base_fill().target
        if self._loading or t is None:
            return
        self._apply(target=replace(t, tolerance=self.spn_tol.value(), expand=self.spn_exp.value()))

    # ------------------------------------------------------------ 목록 동작
    def _on_list_selection(self) -> None:
        if self._loading:
            return
        items = self.list.selectedItems()
        self._model.select(items[0].data(Qt.ItemDataRole.UserRole) if items else "")

    def _move_layer(self, d: int) -> None:
        cur = self._model.current
        reg = self._model.selected_region()
        if not cur or not reg:
            return
        regs = list(cur.history.current)
        i = regs.index(reg)
        j = i + d
        if 0 <= j < len(regs):
            regs[i], regs[j] = regs[j], regs[i]
            self._model.commit(cur.id, tuple(regs))

    def _delete(self) -> None:
        cur = self._model.current
        reg = self._model.selected_region()
        if cur and reg:
            self._model.commit(cur.id, tuple(r for r in cur.history.current if r.id != reg.id))


class TemplatePanel(QGroupBox):
    message = Signal(str)

    def __init__(self, model: DocumentModel, templates_path: Path, parent=None) -> None:
        super().__init__(parent)
        self._tx = TextBinder()
        self._tx.bind(self.setTitle, "templates")
        self._model = model
        self._path = Path(templates_path)
        self._loading = False
        self.templates: list[Template] = load_templates(self._path)

        self.cmb = NoWheelComboBox()
        self.rb_px = QRadioButton()
        self.rb_ratio = QRadioButton()
        self.rb_ratio.setChecked(True)
        self.btn_save = QPushButton()
        self.btn_rename = QPushButton()
        self.btn_delete = QPushButton()
        self.btn_delete.setObjectName("danger")
        self.btn_rename.setObjectName("secondary")
        self.btn_cur = QPushButton()
        self.btn_checked = QPushButton()
        self.btn_all = QPushButton()
        for w, key in ((self.rb_px, "pixel"), (self.rb_ratio, "ratio"), (self.btn_save, "save_template"),
                       (self.btn_rename, "rename"), (self.btn_delete, "delete"), (self.btn_cur, "cur_image"),
                       (self.btn_checked, "checked_images"), (self.btn_all, "all_images")):
            self._tx.bind(w.setText, key)
        for b in (self.btn_cur, self.btn_checked, self.btn_all):
            b.setObjectName("secondary")

        modes = QHBoxLayout()
        lb_modes = QLabel()
        self._tx.bind(lb_modes.setText, "coord_mode")
        modes.addWidget(lb_modes)
        modes.addWidget(self.rb_px)
        modes.addWidget(self.rb_ratio)
        modes.addStretch(1)
        mgmt = QHBoxLayout()
        mgmt.addWidget(self.btn_rename)
        mgmt.addWidget(self.btn_delete)
        app_row = QHBoxLayout()
        lb_apply = QLabel()
        self._tx.bind(lb_apply.setText, "apply_to")
        app_row.addWidget(lb_apply)
        app_row.addWidget(self.btn_cur)
        app_row.addWidget(self.btn_checked)
        app_row.addWidget(self.btn_all)

        lay = QVBoxLayout(self)
        lay.addWidget(self.cmb)
        lay.addLayout(modes)
        lay.addWidget(self.btn_save)
        lay.addLayout(mgmt)
        lay.addLayout(app_row)

        self.btn_save.clicked.connect(self.save_template)
        self.btn_rename.clicked.connect(self.rename_template)
        self.btn_delete.clicked.connect(self.delete_template)
        self.btn_cur.clicked.connect(lambda: self.apply_template("current"))
        self.btn_checked.clicked.connect(lambda: self.apply_template("checked"))
        self.btn_all.clicked.connect(lambda: self.apply_template("all"))
        self._reload_combo()

    def retranslate(self) -> None:
        self._tx.apply()

    def coord_mode(self) -> str:
        return "px" if self.rb_px.isChecked() else "ratio"

    def set_coord_mode(self, mode: str) -> None:
        (self.rb_px if mode == "px" else self.rb_ratio).setChecked(True)

    def selected_template(self) -> Template | None:
        name = self.cmb.currentData()
        return next((t for t in self.templates if t.name == name), None)

    def _reload_combo(self, select: str = "") -> None:
        self.cmb.clear()
        for t in self.templates:
            self.cmb.addItem(t.name, t.name)
        if select:
            self.cmb.setCurrentIndex(max(0, self.cmb.findData(select)))
        has = bool(self.templates)
        for b in (self.btn_rename, self.btn_delete, self.btn_cur, self.btn_checked, self.btn_all):
            b.setEnabled(has)

    def _persist(self) -> bool:
        try:
            save_templates(self.templates, self._path)
            return True
        except OSError as e:
            logger.warning("템플릿 저장 실패", exc_info=True)
            QMessageBox.warning(self, t("tpl_save_fail_title"), t("tpl_save_fail", e=e))
            return False

    def save_template(self) -> None:
        cur = self._model.current
        if cur is None or not cur.history.current:
            self.message.emit(tr("no_regions"))
            return
        name, ok = QInputDialog.getText(self, tr("tpl_save_title"), tr("tpl_name"))
        name = name.strip()
        if not ok or not name:
            return
        existing = next((t for t in self.templates if t.name == name), None)
        if existing is not None:
            ans = QMessageBox.question(self, tr("overwrite"), tr("tpl_exists", name=name))
            if ans != QMessageBox.StandardButton.Yes:
                return
        t = Template(name, self.coord_mode(), cur.size, cur.history.current)  # type: ignore[arg-type]
        if existing is not None:
            self.templates[self.templates.index(existing)] = t
        else:
            self.templates.append(t)
        if self._persist():
            self._reload_combo(name)
            self.message.emit(tr("tpl_saved", name=name))

    def rename_template(self) -> None:
        t = self.selected_template()
        if t is None:
            return
        name, ok = QInputDialog.getText(self, tr("rename"), tr("new_name"), text=t.name)
        name = name.strip()
        if not ok or not name or name == t.name:
            return
        if any(o.name == name for o in self.templates):
            self.message.emit(tr("tpl_dup"))
            return
        self.templates[self.templates.index(t)] = replace(t, name=name)
        if self._persist():
            self._reload_combo(name)

    def delete_template(self) -> None:
        t = self.selected_template()
        if t is None:
            return
        ans = QMessageBox.question(self, tr("delete"), tr("tpl_delete_q", name=t.name))
        if ans != QMessageBox.StandardButton.Yes:
            return
        self.templates.remove(t)
        if self._persist():
            self._reload_combo()

    def apply_template(self, scope: str) -> None:
        t = self.selected_template()
        if t is None:
            self.message.emit(tr("tpl_select"))
            return
        if scope == "current":
            targets = [self._model.current] if self._model.current else []
        elif scope == "checked":
            targets = [e for e in self._model.entries if e.checked]
        else:
            targets = list(self._model.entries)
        if not targets:
            self.message.emit(tr("tpl_no_images"))
            return
        for e in targets:
            self._model.commit(e.id, apply_template(t, *e.size))
        self.message.emit(tr("tpl_applied", name=t.name, n=len(targets)))
