# store.py(설정/템플릿 JSON 로드/저장) 단위 테스트
import json
from dataclasses import replace

from app.core.model import (EllipseShape, Fill, FillKind, PolygonShape, RectShape, Region, TargetColor,
                            Template)
from app.core.store import Settings, load_settings, load_templates, save_settings, save_templates


def test_settings_broken_json_defaults(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text("{not json", encoding="utf-8")
    assert load_settings(p) == Settings()
    assert load_settings(tmp_path / "none.json") == Settings()


def test_settings_clamp_and_unknown_keys(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"suffix": "", "jpeg_quality": 200, "zzz": 1, "out_format": "gif",
                             "expand": "x", "tolerance": 999}), encoding="utf-8")
    s = load_settings(p)
    assert s.suffix == "_mosaic" and s.jpeg_quality == 100 and s.out_format == "keep"
    assert s.expand == 2 and s.tolerance == 255
    assert Settings(suffix="a/b").clamp().suffix == "_mosaic"


def test_settings_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    s = Settings(use_input_folder=False, output_dir=str(tmp_path / "한글 폴더"), suffix="_x", out_format="jpg",
                 jpeg_quality=80, default_fill=Fill(kind=FillKind.COLOR, color=(1, 2, 3), block=20, blur_radius=7.5),
                 tolerance=30, expand=4, template_coord_mode="px", window=[1400, 800],
                 splitter=[200, 900, 300], last_open_dir="D:/x")
    save_settings(s, p)
    assert load_settings(p) == s
    assert not list(tmp_path.glob("*.tmp"))


def test_settings_default_fill_target_forced_none():
    s = Settings(default_fill=Fill(target=TargetColor((1, 2, 3))))
    assert s.clamp().default_fill.target is None


def tpl(name, mode="ratio"):
    f1 = Fill(kind=FillKind.COLOR, color=(255, 0, 0), target=TargetColor((0, 0, 0), 40, 3))
    regs = (
        Region("a", RectShape(100, 50, 300, 250), f1, (RectShape(150, 100, 200, 150),)),
        Region("b", EllipseShape(400, 100, 800, 400), Fill(kind=FillKind.BLUR, blur_radius=9.0)),
        Region("c", PolygonShape(((10, 10), (500, 20), (250, 480))), Fill(kind=FillKind.MOSAIC, block=32)),
    )
    return Template(name, mode, (1000, 500), regs)


def strip_ids(t):
    return replace(t, regions=tuple(replace(r, id="") for r in t.regions))


def test_templates_roundtrip_korean(tmp_path):
    p = tmp_path / "t.json"
    ts = [tpl("쇼핑몰 로고"), tpl("px 템플릿", "px")]
    save_templates(ts, p)
    got = load_templates(p)
    assert [strip_ids(t) for t in got] == [strip_ids(t) for t in ts]
    assert got[0].regions[0].id


def test_templates_missing_and_broken(tmp_path):
    p = tmp_path / "templates.json"
    assert load_templates(p) == []
    p.write_text("{broken", encoding="utf-8")
    assert load_templates(p) == []
    assert not p.exists()
    assert list(tmp_path.glob("templates.json.broken-*"))


def test_templates_skip_bad_item_and_duplicates(tmp_path):
    p = tmp_path / "t.json"
    save_templates([tpl("ok")], p)
    d = json.loads(p.read_text(encoding="utf-8"))
    d["templates"].insert(0, {"name": "bad", "coord_mode": "px"})
    d["templates"].append(d["templates"][1])
    p.write_text(json.dumps(d), encoding="utf-8")
    got = load_templates(p)
    assert [t.name for t in got] == ["ok"]
