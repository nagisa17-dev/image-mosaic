# 한국어/영어 화면 전환 테스트: 번역표 일관성, 설정 저장, 실제 창 전환
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json  # noqa: E402
import re  # noqa: E402
import string  # noqa: E402

import pytest  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.core.store import Settings, load_settings, save_settings  # noqa: E402
from app.i18n import LANGUAGES, STRINGS, TextBinder, get_language, set_language, t  # noqa: E402


@pytest.fixture(autouse=True)
def _restore_language():
    yield
    set_language("ko")


def _fields(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_all_languages_have_same_keys():
    for code in LANGUAGES:
        assert STRINGS[code].keys() == STRINGS["ko"].keys(), code


def test_placeholders_match_between_languages():
    for key, ko in STRINGS["ko"].items():
        assert _fields(STRINGS["en"][key]) == _fields(ko), key


def test_english_has_no_korean():
    hangul = re.compile("[가-힣]")
    assert not [k for k, v in STRINGS["en"].items() if hangul.search(v)]


def test_switch_fallback_and_binder():
    got = []
    tx = TextBinder()
    tx.bind(got.append, "save_result", ok=1, fail=0, skipped=2)
    set_language("en")
    tx.apply()
    assert got == ["성공 1 / 실패 0 / 건너뜀 2", "Saved 1 / Failed 0 / Skipped 2"]
    set_language("fr")
    assert get_language() == "ko"


def test_language_setting_roundtrip_and_clamp(tmp_path):
    path = tmp_path / "settings.json"
    save_settings(Settings(language="en"), path)
    assert load_settings(path).language == "en"
    assert Settings(language="xx").clamp().language == "ko"
    path.write_text(json.dumps({"suffix": "_m"}), encoding="utf-8")   # 언어 키 없는 이전 설정
    assert load_settings(path).language == "ko"


def test_main_window_switches_language_keeping_work(tmp_path):
    from app.core.model import FillKind, Region, RectShape, Fill
    from app.gui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    img = tmp_path / "a.png"
    Image.new("RGB", (200, 100), (90, 60, 30)).save(img)
    win = MainWindow(settings_path=tmp_path / "settings.json", templates_path=tmp_path / "templates.json")
    try:
        win.show()
        app.processEvents()
        assert win.btn_save_all.text() == "전체 저장"
        win.add_paths([img])
        cur = win.model.current
        reg = Region("r1", RectShape(10, 10, 50, 30), Fill(kind=FillKind.MOSAIC))
        win.model.commit(cur.id, (reg,))

        win.cmb_lang.setCurrentIndex(win.cmb_lang.findData("en"))
        app.processEvents()
        assert win.settings.language == "en"
        assert win.btn_save_all.text() == "Save all"
        assert win.windowTitle().startswith("Image Mosaic v")
        assert win.region_panel.title() == "Areas"
        assert win.region_panel.list.item(0).text().startswith("#1 Rectangle - Mosaic")
        assert win.region_panel.cmb_kind.itemText(3) == "Mosaic"
        assert win.cmb_format.itemText(0) == "Keep original"
        assert win.image_list.btn_add.text() == "Add"
        assert win.template_panel.btn_save.text() == "Save current areas as a template"
        # 작업 상태는 유지된다.
        assert len(win.model.entries) == 1 and win.model.current.history.current == (reg,)
    finally:
        win.close()
    assert json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))["language"] == "en"
