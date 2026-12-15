# QGraphicsView 기반 편집 캔버스: 도구 상태기계, 줌/팬, 외곽선/핸들 오버레이, 디바운스 미리보기
from collections.abc import Callable
from dataclasses import replace
from enum import StrEnum

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from app import theme
from app.core.geometry import hit_test
from app.core.imageio import ImageLoadError
from app.core.model import (
    EllipseShape, PolygonShape, RectShape, Region, TargetColor, FillKind, add_erase,
    move_region, new_region_id, region_bbox, set_region_bbox, shape_bbox,
)
from app.core.render import pick_color, render_preview
from app.gui.doc_model import DocumentModel
from app.gui.qt_convert import pil_to_qimage
from app.core.model import rgb_to_hex
from app.i18n import t
from app.logging_setup import get_logger

logger = get_logger(__name__)

PREVIEW_MAX_SIDE = 2048
MIN_DRAW = 3.0
HANDLE_PX = 8


class Tool(StrEnum):
    SELECT = "select"
    RECT = "rect"
    ELLIPSE = "ellipse"
    POLYGON = "polygon"
    ERASE = "erase"
    PICK_FILL = "pick_fill"
    PICK_TARGET = "pick_target"


def _shape_path(shape) -> QPainterPath:
    path = QPainterPath()
    if isinstance(shape, PolygonShape):
        pts = shape.points
        path.setFillRule(Qt.FillRule.WindingFill)
        path.moveTo(pts[0][0], pts[0][1])
        for x, y in pts[1:]:
            path.lineTo(x, y)
        path.closeSubpath()
        return path
    rect = QRectF(shape.x0, shape.y0, shape.x1 - shape.x0, shape.y1 - shape.y0)
    if isinstance(shape, EllipseShape):
        path.addEllipse(rect)
    else:
        path.addRect(rect)
    return path


def _handle_points(bbox) -> list[tuple[float, float]]:
    x0, y0, x1, y1 = bbox
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    return [(x0, y0), (xm, y0), (x1, y0), (x1, ym), (x1, y1), (xm, y1), (x0, y1), (x0, ym)]


class Canvas(QGraphicsView):
    cursor_info = Signal(float, float, str)
    zoom_changed = Signal(float)
    tool_changed = Signal(str)
    message = Signal(str)

    def __init__(self, model: DocumentModel, parent=None) -> None:
        super().__init__(parent)
        self._model = model
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.pixmap_item = QGraphicsPixmapItem()
        self._scene.addItem(self.pixmap_item)
        self.setBackgroundBrush(QColor("#e6e6e6"))
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(False)
        self.viewport().setAcceptDrops(False)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)

        self.tool = Tool.SELECT
        self.target_params: Callable[[], tuple[int, int]] = lambda: (50, 2)
        self._busy = False
        self._eid = ""
        self._orig = None
        self._scale = 1.0
        self._result_pix: QPixmap | None = None
        self._orig_pix: QPixmap | None = None
        self._orig_view = False
        self._fit_mode = True
        self._space = False
        # 드래그 임시 상태(캔버스 로컬)
        self._mode: str | None = None
        self._drag_btn = Qt.MouseButton.NoButton   # 진행 중 드래그를 시작한 버튼
        self._start = QPointF()
        self._cur = QPointF()
        self._handle = -1
        self._orig_region: Region | None = None
        self._drag_region: Region | None = None
        self._press_vp = QPoint()
        self._moved = False
        self._pan_last = QPoint()
        self._poly: list[tuple[float, float]] = []

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._refresh_preview)

        model.current_changed.connect(self._on_current)
        model.regions_changed.connect(self._on_regions)
        model.selection_changed.connect(lambda _id: self.viewport().update())
        self._update_cursor()

    # ------------------------------------------------------------ 상태
    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        if busy:
            self._reset_drag()

    def set_tool(self, tool: Tool) -> None:
        tool = Tool(tool)
        self._reset_drag()
        self._poly = []
        if tool == self.tool:
            self.viewport().update()
            return
        self.tool = tool
        self._update_cursor()
        self.tool_changed.emit(tool.value)
        self.viewport().update()

    def _reset_drag(self) -> None:
        self._mode = None
        self._drag_region = None
        self._orig_region = None
        self.viewport().update()

    def cancel_op(self) -> bool:
        active = self._mode is not None or bool(self._poly)
        self._reset_drag()
        self._poly = []
        return active

    def has_image(self) -> bool:
        return self._orig is not None

    # ------------------------------------------------------------ 이미지/미리보기
    def _on_current(self, eid: str) -> None:
        self._reset_drag()
        self._poly = []
        self._eid = eid
        self._orig = None
        self._result_pix = None
        self._orig_pix = None
        self._timer.stop()
        if not eid:
            self.pixmap_item.setPixmap(QPixmap())
            self._scene.setSceneRect(QRectF())
            self.viewport().update()
            return
        try:
            loaded = self._model.loaded_for(eid)
        except ImageLoadError as e:
            self.message.emit(str(e))
            self.pixmap_item.setPixmap(QPixmap())
            self._scene.setSceneRect(QRectF())
            self.viewport().update()
            return
        self._orig = loaded.image
        w, h = self._orig.size
        self._scene.setSceneRect(QRectF(0, 0, w, h))
        self.flush_preview()
        self.fit()

    def _on_regions(self, eid: str) -> None:
        if eid == self._eid:
            self._timer.start()
            self.viewport().update()

    def flush_preview(self) -> None:
        self._timer.stop()
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        if self._orig is None:
            return
        try:
            img, s = render_preview(self._orig, self._model.regions(self._eid), PREVIEW_MAX_SIDE)
        except (ValueError, MemoryError):
            logger.exception("미리보기 렌더 실패")
            self.message.emit(t("preview_fail"))
            return
        self._scale = s
        self._result_pix = QPixmap.fromImage(pil_to_qimage(img))
        self._apply_pixmap()

    def _apply_pixmap(self) -> None:
        if self._orig_view:
            if self._orig_pix is None and self._orig is not None:
                img, s = render_preview(self._orig, (), PREVIEW_MAX_SIDE)
                self._scale = s
                self._orig_pix = QPixmap.fromImage(pil_to_qimage(img))
            pix = self._orig_pix
        else:
            pix = self._result_pix
        if pix is None:
            return
        self.pixmap_item.setPixmap(pix)
        self.pixmap_item.setScale(1.0 / self._scale)
        self.viewport().update()

    def set_original_view(self, on: bool) -> None:
        if on == self._orig_view:
            return
        self._orig_view = on
        self._apply_pixmap()

    def result_pixmap(self) -> QPixmap | None:
        return self._result_pix

    # ------------------------------------------------------------ 줌
    def zoom(self) -> float:
        return self.transform().m11()

    def _emit_zoom(self) -> None:
        z = self.zoom()
        mode = (Qt.TransformationMode.SmoothTransformation if z < 1.0
                else Qt.TransformationMode.FastTransformation)
        self.pixmap_item.setTransformationMode(mode)
        self.zoom_changed.emit(z)

    def fit(self) -> None:
        self._fit_mode = True
        if self._orig is None:
            return
        self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        if self.zoom() > 4.0:
            self.resetTransform()
            self.scale(4.0, 4.0)
        self._emit_zoom()

    def set_zoom(self, z: float) -> None:
        self._fit_mode = False
        self.resetTransform()
        self.scale(z, z)
        self._emit_zoom()

    def _zoom_by(self, f: float) -> None:
        cur = self.zoom()
        new = min(32.0, max(0.05, cur * f))
        if abs(new - cur) < 1e-12:
            return
        self._fit_mode = False
        self.scale(new / cur, new / cur)
        self._emit_zoom()

    def wheelEvent(self, e) -> None:
        if self._orig is None:
            return
        dy = e.angleDelta().y()
        if dy:
            self._zoom_by(1.15 ** (dy / 120.0))
        e.accept()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self._fit_mode and self._orig is not None:
            self.fit()

    # ------------------------------------------------------------ 커서
    def _update_cursor(self, handle: int = -1) -> None:
        if self._space or self._mode == "pan":
            return
        if self.tool == Tool.SELECT:
            shapes = {0: Qt.CursorShape.SizeFDiagCursor, 4: Qt.CursorShape.SizeFDiagCursor,
                      2: Qt.CursorShape.SizeBDiagCursor, 6: Qt.CursorShape.SizeBDiagCursor,
                      1: Qt.CursorShape.SizeVerCursor, 5: Qt.CursorShape.SizeVerCursor,
                      3: Qt.CursorShape.SizeHorCursor, 7: Qt.CursorShape.SizeHorCursor}
            self.viewport().setCursor(shapes.get(handle, Qt.CursorShape.ArrowCursor))
        else:
            self.viewport().setCursor(Qt.CursorShape.CrossCursor)

    def _handle_at(self, vp: QPoint, region: Region) -> int:
        for i, (x, y) in enumerate(_handle_points(region_bbox(region))):
            c = self.mapFromScene(QPointF(x, y))
            if abs(c.x() - vp.x()) <= HANDLE_PX and abs(c.y() - vp.y()) <= HANDLE_PX:
                return i
        return -1

    # ------------------------------------------------------------ 마우스
    def _emit_info(self, p: QPointF) -> None:
        hexc = ""
        if self._orig is not None and 0 <= p.x() < self._orig.width and 0 <= p.y() < self._orig.height:
            hexc = rgb_to_hex(pick_color(self._orig, p.x(), p.y()))
        self.cursor_info.emit(p.x(), p.y(), hexc)

    def mousePressEvent(self, e) -> None:
        if self._orig is None:
            return
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        pos = e.position().toPoint()
        btn = e.button()
        if self._mode is not None and e.buttons() != btn:
            return   # 다른 버튼으로 드래그 중이면 추가 버튼 입력은 무시
        self._drag_btn = btn
        if btn == Qt.MouseButton.MiddleButton or (btn == Qt.MouseButton.LeftButton and self._space):
            self._mode = "pan"
            self._pan_last = pos
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            e.accept()
            return
        right = btn == Qt.MouseButton.RightButton
        if not (right or btn == Qt.MouseButton.LeftButton) or self._busy or self._orig_view:
            return
        p = self.mapToScene(pos)
        self._start = p
        self._cur = p
        self._press_vp = pos
        self._moved = False
        if right:   # 우클릭 드래그는 어떤 도구에서든 사각형 지우기
            self._mode = "erase"
            self.viewport().update()
            e.accept()
            return
        t = self.tool
        if t == Tool.SELECT:
            self._press_select(p, pos)
        elif t in (Tool.RECT, Tool.ELLIPSE):
            self._mode = "create"
        elif t == Tool.ERASE:
            self._mode = "erase"
        elif t == Tool.POLYGON:
            self._poly_add(p)
        elif t == Tool.PICK_FILL:
            self._pick_fill(p)
        elif t == Tool.PICK_TARGET:
            self._pick_target(p)
        self.viewport().update()
        e.accept()

    def _press_select(self, p: QPointF, pos: QPoint) -> None:
        sel = self._model.selected_region()
        if sel is not None:
            h = self._handle_at(pos, sel)
            if h >= 0:
                self._mode = "resize"
                self._handle = h
                self._orig_region = sel
                self._drag_region = sel
                return
        regions = self._model.regions(self._eid)
        rid = hit_test(regions, p.x(), p.y())
        if rid:
            self._model.select(rid)
            reg = self._model.selected_region()
            self._mode = "move"
            self._orig_region = reg
            self._drag_region = reg
        else:
            self._model.select("")

    def mouseMoveEvent(self, e) -> None:
        pos = e.position().toPoint()
        p = self.mapToScene(pos)
        self._emit_info(p)
        m = self._mode
        if m == "pan":
            d = pos - self._pan_last
            self._pan_last = pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            return
        self._cur = p
        if m in ("create", "erase"):
            self.viewport().update()
        elif m in ("move", "resize"):
            if (pos - self._press_vp).manhattanLength() >= 3:
                self._moved = True
            if self._moved:
                self._drag_region = self._compute_drag(p)
            self.viewport().update()
        else:
            if self.tool == Tool.POLYGON and self._poly:
                self.viewport().update()
            elif self.tool == Tool.SELECT and not self._busy:
                sel = self._model.selected_region()
                self._update_cursor(self._handle_at(pos, sel) if sel else -1)

    def _compute_drag(self, p: QPointF) -> Region | None:
        r = self._orig_region
        if r is None:
            return None
        if self._mode == "move":
            return move_region(r, p.x() - self._start.x(), p.y() - self._start.y())
        x0, y0, x1, y1 = region_bbox(r)
        h = self._handle
        if h in (0, 6, 7):
            x0 = p.x()
        if h in (2, 3, 4):
            x1 = p.x()
        if h in (0, 1, 2):
            y0 = p.y()
        if h in (4, 5, 6):
            y1 = p.y()
        return set_region_bbox(r, (x0, y0, x1, y1))

    def mouseReleaseEvent(self, e) -> None:
        m = self._mode
        if m is None or e.button() != self._drag_btn:
            return
        pos = e.position().toPoint()
        p = self.mapToScene(pos)
        self._cur = p
        if m == "pan":
            self._mode = None
            self._update_cursor()
            return
        orig = self._orig_region
        if m in ("move", "resize") and (pos - self._press_vp).manhattanLength() >= 3:
            self._moved = True
        final = self._compute_drag(p) if m in ("move", "resize") and self._moved else None
        start = self._start
        self._reset_drag()
        eid = self._eid
        if m == "create":
            self._finish_create(start, p)
        elif m == "erase":
            x0, x1 = sorted((start.x(), p.x()))
            y0, y1 = sorted((start.y(), p.y()))
            if x1 - x0 >= MIN_DRAW and y1 - y0 >= MIN_DRAW:
                new = add_erase(self._model.regions(eid), RectShape(x0, y0, x1, y1))
                self._model.commit(eid, new)
        elif final is not None and orig is not None:
            regs = tuple(final if r.id == orig.id else r for r in self._model.regions(eid))
            self._model.commit(eid, regs)

    def _finish_create(self, a: QPointF, b: QPointF) -> None:
        x0, x1 = sorted((a.x(), b.x()))
        y0, y1 = sorted((a.y(), b.y()))
        if x1 - x0 < MIN_DRAW or y1 - y0 < MIN_DRAW:
            return
        cls = RectShape if self.tool == Tool.RECT else EllipseShape
        r = Region(new_region_id(), cls(x0, y0, x1, y1), self._model.default_fill)
        self._model.commit(self._eid, self._model.regions(self._eid) + (r,))
        self._model.select(r.id)

    def mouseDoubleClickEvent(self, e) -> None:
        if self.tool == Tool.POLYGON and not self._busy and self._poly:
            self._poly_close()
            e.accept()

    # ------------------------------------------------------------ 다각형
    def _poly_add(self, p: QPointF) -> None:
        if self._poly:
            lx, ly = self._poly[-1]
            if abs(lx - p.x()) < 0.5 and abs(ly - p.y()) < 0.5:
                return
        self._poly.append((p.x(), p.y()))

    def _poly_close(self) -> None:
        if len(self._poly) < 3:
            self.message.emit(t("polygon_min"))
            return
        r = Region(new_region_id(), PolygonShape(tuple(self._poly)), self._model.default_fill)
        self._poly = []
        self._model.commit(self._eid, self._model.regions(self._eid) + (r,))
        self._model.select(r.id)
        self.viewport().update()

    # ------------------------------------------------------------ 스포이트
    def _pick_fill(self, p: QPointF) -> None:
        rgb = pick_color(self._orig, p.x(), p.y())
        sel = self._model.selected_region()
        if sel is not None:
            self._model.set_region_fill(sel.id, replace(sel.fill, kind=FillKind.COLOR, color=rgb))
        else:
            self._model.set_default_fill(
                replace(self._model.default_fill, kind=FillKind.COLOR, color=rgb))
            self.message.emit(t("fill_default_set", c=rgb_to_hex(rgb)))
        self.set_tool(Tool.SELECT)

    def _pick_target(self, p: QPointF) -> None:
        sel = self._model.selected_region()
        if sel is None:
            self.message.emit(t("select_region_first"))
            return
        rgb = pick_color(self._orig, p.x(), p.y())
        tol, exp = self.target_params()
        self._model.set_region_fill(sel.id, replace(sel.fill, target=TargetColor(rgb, tol, exp)))
        self.set_tool(Tool.SELECT)

    # ------------------------------------------------------------ 키
    def key_action(self, name: str) -> bool:
        """MainWindow 필터가 호출하는 캔버스 키 동작. 처리했으면 True."""
        if self._busy and name != "escape":
            return False
        if name == "enter":
            if self.tool == Tool.POLYGON and self._poly:
                self._poly_close()
                return True
        elif name == "backspace":
            if self.tool == Tool.POLYGON and self._poly:
                self._poly.pop()
                self.viewport().update()
                return True
        elif name == "escape":
            active = self.cancel_op()
            changed = self.tool != Tool.SELECT
            self.set_tool(Tool.SELECT)
            return active or changed
        elif name == "delete":
            sel = self._model.selected_region()
            if sel is not None:
                regs = tuple(r for r in self._model.regions(self._eid) if r.id != sel.id)
                self._model.commit(self._eid, regs)
                return True
        return False

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self._space = True
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
            e.accept()
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self._space = False
            self._update_cursor()
            e.accept()
            return
        super().keyReleaseEvent(e)

    # ------------------------------------------------------------ 오버레이
    def _stroke(self, painter: QPainter, path: QPainterPath, color: str, width: float,
                dashed: bool = False) -> None:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        under = QPen(QColor("#ffffff"), width + 2)
        under.setCosmetic(True)
        painter.setPen(under)
        painter.drawPath(path)
        pen = QPen(QColor(color), width)
        pen.setCosmetic(True)
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawPath(path)

    def drawForeground(self, painter: QPainter, rect) -> None:
        if self._orig is None:
            painter.save()
            painter.resetTransform()
            painter.setPen(QColor(theme.C_TERT))
            painter.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter,
                             t("drop_hint"))
            painter.restore()
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        sel_id = self._model.selected_id
        drag = self._drag_region if self._mode in ("move", "resize") else None
        selected: Region | None = None
        for r in self._model.regions(self._eid):
            eff = drag if (drag is not None and drag.id == r.id) else r
            if r.id == sel_id:
                selected = eff
                continue
            self._stroke(painter, _shape_path(eff.shape), theme.C_ACCENT, 1)
        if selected is not None:
            self._stroke(painter, _shape_path(selected.shape), theme.C_ACCENT, 2)
            for er in selected.erases:
                self._stroke(painter, _shape_path(er), theme.C_RED, 1, dashed=True)
            painter.save()
            painter.resetTransform()
            pen = QPen(QColor(theme.C_ACCENT), 1)
            painter.setPen(pen)
            painter.setBrush(QBrush(QColor("#ffffff")))
            for x, y in _handle_points(shape_bbox(selected.shape)):
                c = self.mapFromScene(QPointF(x, y))
                painter.drawRect(c.x() - HANDLE_PX // 2, c.y() - HANDLE_PX // 2, HANDLE_PX, HANDLE_PX)
            painter.restore()
        self._draw_progress(painter)

    def _draw_progress(self, painter: QPainter) -> None:
        if self._mode == "create":
            a, b = self._start, self._cur
            rect = QRectF(min(a.x(), b.x()), min(a.y(), b.y()), abs(a.x() - b.x()), abs(a.y() - b.y()))
            path = QPainterPath()
            if self.tool == Tool.ELLIPSE:
                path.addEllipse(rect)
            else:
                path.addRect(rect)
            self._stroke(painter, path, theme.C_ACCENT, 2)
        elif self._mode == "erase":
            a, b = self._start, self._cur
            rect = QRectF(min(a.x(), b.x()), min(a.y(), b.y()), abs(a.x() - b.x()), abs(a.y() - b.y()))
            painter.fillRect(rect, QColor(196, 43, 28, 70))
            path = QPainterPath()
            path.addRect(rect)
            self._stroke(painter, path, theme.C_RED, 1, dashed=True)
        elif self.tool == Tool.POLYGON and self._poly:
            path = QPainterPath()
            path.moveTo(*self._poly[0])
            for x, y in self._poly[1:]:
                path.lineTo(x, y)
            path.lineTo(self._cur)
            self._stroke(painter, path, theme.C_ACCENT, 2)
            painter.save()
            painter.resetTransform()
            painter.setBrush(QBrush(QColor(theme.C_ACCENT)))
            painter.setPen(Qt.PenStyle.NoPen)
            for x, y in self._poly:
                c = self.mapFromScene(QPointF(x, y))
                painter.drawEllipse(c, 3, 3)
            painter.restore()
