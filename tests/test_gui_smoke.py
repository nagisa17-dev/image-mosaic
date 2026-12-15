# MainWindow offscreen 스모크 테스트: 도구/패널/템플릿/저장/클립보드/설정 (실설정 오염 방지)
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

from app._version import __version__  # noqa: E402
from app.core.model import EllipseShape, FillKind, PolygonShape, RectShape, region_bbox  # noqa: E402
from app.gui.canvas import Tool  # noqa: E402
from app.gui.main_window import MainWindow  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LEFT = Qt.MouseButton.LeftButton
NOMOD = Qt.KeyboardModifier.NoModifier


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def env(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    win = MainWindow(settings_path=tmp_path / "settings.json", templates_path=tmp_path / "templates.json")
    win.show()
    qapp.processEvents()
    yield win, tmp_path, qapp
    win.close()


def _make_images(folder: Path) -> tuple[Path, Path]:
    folder.mkdir(exist_ok=True)
    a = Image.new("RGB", (400, 300), (30, 60, 90))
    ImageDraw.Draw(a).rectangle((10, 10, 40, 40), fill=(200, 10, 30))
    p1 = folder / "first.png"
    a.save(p1)
    p2 = folder / "두번째 사진.png"
    Image.new("RGB", (200, 100), (90, 60, 30)).save(p2)
    return p1, p2


def _loaded(env):
    win, tmp, app = env
    p1, p2 = _make_images(tmp / "imgs")
    win.add_paths([p1, p2])
    win.canvas.set_zoom(1.0)
    app.processEvents()
    return win, tmp, app, p1, p2


def _vp(win, x, y):
    return win.canvas.mapFromScene(QPointF(x, y))


def _drag(win, a, b):
    v = win.canvas.viewport()
    QTest.mousePress(v, LEFT, NOMOD, _vp(win, *a))
    QTest.mouseMove(v, _vp(win, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    QTest.mouseMove(v, _vp(win, *b))
    QTest.mouseRelease(v, LEFT, NOMOD, _vp(win, *b))


def _click(win, p):
    QTest.mouseClick(win.canvas.viewport(), LEFT, NOMOD, _vp(win, *p))


def _regions(win):
    return win.model.regions(win.model.current.id)


def _make_rect(win, a=(50, 50), b=(150, 150)):
    win.canvas.set_tool(Tool.RECT)
    _drag(win, a, b)
    win.canvas.set_tool(Tool.SELECT)


def _close_pt(a, b, tol=2.0):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def test_window_title_and_paths(env):
    win, tmp, _ = env
    assert __version__ in win.windowTitle()
    assert win.settings_path == tmp / "settings.json"
    assert win.templates_path == tmp / "templates.json"


def test_add_paths(env):
    win, tmp, app, p1, p2 = _loaded(env)
    assert len(win.model.entries) == 2
    assert win.model.current is not None and win.model.current.source == p1
    assert not win.canvas.pixmap_item.pixmap().isNull()
    assert win.model.entries[1].name == "두번째 사진.png"


def test_rect_drag(env):
    win, *_ = _loaded(env)
    win.canvas.set_tool(Tool.RECT)
    _drag(win, (60, 70), (160, 190))
    regs = _regions(win)
    assert len(regs) == 1 and isinstance(regs[0].shape, RectShape)
    s = regs[0].shape
    assert _close_pt((s.x0, s.y0), (60, 70)) and _close_pt((s.x1, s.y1), (160, 190))
    assert win.model.selected_id == regs[0].id


def test_ellipse_and_polygon(env):
    win, *_ = _loaded(env)
    win.canvas.set_tool(Tool.ELLIPSE)
    _drag(win, (60, 70), (160, 190))
    assert isinstance(_regions(win)[0].shape, EllipseShape)
    win.canvas.set_tool(Tool.POLYGON)
    for p in [(200, 50), (300, 60), (250, 160)]:
        _click(win, p)
        QTest.qWait(450)  # 더블클릭 판정 회피
    QTest.keyClick(win.canvas, Qt.Key.Key_Return)
    regs = _regions(win)
    assert len(regs) == 2 and isinstance(regs[1].shape, PolygonShape)
    assert len(regs[1].shape.points) == 3


def test_erase(env):
    win, *_ = _loaded(env)
    _make_rect(win)
    win.canvas.set_tool(Tool.ERASE)
    _drag(win, (100, 100), (200, 200))
    regs = _regions(win)
    assert len(regs) == 1 and len(regs[0].erases) == 1
    _drag(win, (10, 10), (300, 250))
    assert len(_regions(win)) == 0


def _rdrag(win, a, b):
    v = win.canvas.viewport()
    right = Qt.MouseButton.RightButton
    QTest.mousePress(v, right, NOMOD, _vp(win, *a))
    QTest.mouseMove(v, _vp(win, *b))
    QTest.mouseRelease(v, right, NOMOD, _vp(win, *b))


def test_right_drag_erases_in_any_tool(env):
    win, *_ = _loaded(env)
    _make_rect(win)
    for tool in (Tool.SELECT, Tool.RECT):
        win.canvas.set_tool(tool)
        before = len(_regions(win)[0].erases)
        _rdrag(win, (100, 100), (200, 200))
        regs = _regions(win)
        assert len(regs) == 1 and len(regs[0].erases) == before + 1
        assert win.canvas.tool == tool
    _rdrag(win, (120, 120), (121, 121))            # 3px 미만은 무시
    assert len(_regions(win)[0].erases) == 2
    win.model.undo()
    assert len(_regions(win)[0].erases) == 1
    _rdrag(win, (10, 10), (300, 250))              # 영역 전체를 덮으면 삭제
    assert len(_regions(win)) == 0


def test_right_press_during_left_drag_is_ignored(env):
    win, *_ = _loaded(env)
    win.canvas.set_tool(Tool.RECT)
    v = win.canvas.viewport()
    right = Qt.MouseButton.RightButton
    QTest.mousePress(v, LEFT, NOMOD, _vp(win, 50, 50))
    QTest.mouseMove(v, _vp(win, 100, 100))
    QTest.mousePress(v, right, NOMOD, _vp(win, 100, 100))
    QTest.mouseRelease(v, right, NOMOD, _vp(win, 100, 100))
    QTest.mouseMove(v, _vp(win, 150, 150))
    QTest.mouseRelease(v, LEFT, NOMOD, _vp(win, 150, 150))
    regs = _regions(win)
    assert len(regs) == 1 and len(regs[0].erases) == 0
    x0, y0, x1, y1 = region_bbox(regs[0])
    assert abs(x0 - 50) <= 2 and abs(x1 - 150) <= 2


def test_move_undo_redo(env):
    win, *_ = _loaded(env)
    _make_rect(win)
    before = region_bbox(_regions(win)[0])
    _drag(win, (100, 100), (130, 120))
    after = region_bbox(_regions(win)[0])
    assert _close_pt((after[0], after[1]), (before[0] + 30, before[1] + 20))
    win.model.undo()
    assert region_bbox(_regions(win)[0]) == before
    win.model.redo()
    assert region_bbox(_regions(win)[0]) == after


def test_property_panel(env):
    win, *_ = _loaded(env)
    _make_rect(win)
    rp = win.region_panel
    rp.cmb_kind.setCurrentIndex(rp.cmb_kind.findData("white"))
    assert _regions(win)[0].fill.kind == FillKind.WHITE
    assert win.model.default_fill.kind == FillKind.WHITE
    win.model.select("")
    rp.spn_block.setValue(32)
    rp.spn_block.editingFinished.emit()
    assert win.model.default_fill.block == 32
    assert _regions(win)[0].fill.block == 16
    assert _regions(win)[0].fill.kind == FillKind.WHITE


def test_eyedroppers(env):
    win, *_ = _loaded(env)
    _make_rect(win)
    win.canvas.set_tool(Tool.PICK_FILL)
    _click(win, (25, 25))
    f = _regions(win)[0].fill
    assert f.kind == FillKind.COLOR and f.color == (200, 10, 30)
    assert win.canvas.tool == Tool.SELECT
    win.canvas.set_tool(Tool.PICK_TARGET)
    _click(win, (25, 25))
    f = _regions(win)[0].fill
    assert f.target is not None and f.target.rgb == (200, 10, 30)


def test_template_save_apply(env, monkeypatch):
    win, tmp, app, p1, p2 = _loaded(env)
    _make_rect(win, (40, 30), (140, 90))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("테스트 템플릿", True))
    tp = win.template_panel
    tp.rb_ratio.setChecked(True)
    tp.save_template()
    data = json.loads((tmp / "templates.json").read_text(encoding="utf-8"))
    assert data["templates"][0]["name"] == "테스트 템플릿"
    win.model.set_current(win.model.entries[1].id)
    tp.apply_template("current")
    b = region_bbox(_regions(win)[0])
    assert _close_pt((b[0], b[1]), (20, 10)) and _close_pt((b[2], b[3]), (70, 30))


def _wait_save(win):
    deadline = time.monotonic() + 15
    while win.is_busy and time.monotonic() < deadline:
        QTest.qWait(50)
    assert not win.is_busy


def test_save_input_folder(env):
    win, tmp, app, p1, p2 = _loaded(env)
    _make_rect(win)
    before = p1.read_bytes()
    win.chk_input_folder.setChecked(True)
    assert not win.btn_pick_dir.isEnabled()
    win.save("all")
    _wait_save(win)
    assert (p1.parent / "first_mosaic.png").exists()
    assert not (p2.parent / "두번째 사진_mosaic.png").exists()
    assert p1.read_bytes() == before
    assert "성공 1 / 실패 0 / 건너뜀 1" in win.lbl_status.text()
    assert not win.is_busy


def test_save_custom_folder(env):
    win, tmp, app, p1, p2 = _loaded(env)
    _make_rect(win)
    out = tmp / "out"
    win.set_output_dir(out)
    win.chk_input_folder.setChecked(False)
    assert win.btn_pick_dir.isEnabled()
    win.save("all")
    _wait_save(win)
    assert (out / "first_mosaic.png").exists()
    assert not (p1.parent / "first_mosaic.png").exists()


def test_clipboard(env):
    win, tmp, app, p1, p2 = _loaded(env)
    q = QImage(30, 20, QImage.Format.Format_RGB32)
    q.fill(QColor(10, 200, 50))
    QApplication.clipboard().setImage(q)
    win.paste_from_clipboard()
    assert len(win.model.entries) == 3
    cur = win.model.current
    assert cur.source is None and cur.size == (30, 20)
    QApplication.clipboard().clear()
    win.copy_result()
    img = QApplication.clipboard().image()
    assert (img.width(), img.height()) == cur.size


def test_close_saves_settings_in_tmp(env):
    win, tmp, app = env
    win.close()
    assert (tmp / "settings.json").exists()
    assert not (ROOT / "settings.json").exists()
    assert not (ROOT / "templates.json").exists()


def test_focus_guard(env):
    win, *_ = _loaded(env)
    win.edt_suffix.setFocus()
    QTest.keyClick(win.edt_suffix, "r")
    assert win.canvas.tool == Tool.SELECT
    assert win.edt_suffix.text().endswith("r")
