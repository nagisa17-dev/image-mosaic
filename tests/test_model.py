# model.py(영역 변형, 지우기, 템플릿, 색상 변환) 단위 테스트
import pytest

from app.core.geometry import region_mask
from app.core.model import (EllipseShape, Fill, FillKind, PolygonShape, RectShape, Region, TargetColor,
                            Template, add_erase, apply_template, clamp_fill, hex_to_rgb, move_region,
                            rgb_to_hex, set_region_bbox, template_from_dict, template_to_dict)


def reg(shape, rid="a", erases=(), fill=None):
    return Region(rid, shape, fill or Fill(), tuple(erases))


def test_add_erase_partial_overlap():
    r = reg(RectShape(0, 0, 10, 10))
    out = add_erase([r], RectShape(4, 4, 6, 6))
    assert len(out) == 1 and len(out[0].erases) == 1 and out[0].id == "a"


def test_add_erase_no_overlap_same_object():
    r = reg(RectShape(0, 0, 10, 10))
    out = add_erase([r], RectShape(20, 20, 30, 30))
    assert out[0] is r


def test_add_erase_full_cover_removes():
    r = reg(RectShape(2, 2, 8, 8))
    assert add_erase([r], RectShape(0, 0, 10, 10)) == ()


def test_erase_does_not_affect_later_region():
    a = reg(RectShape(0, 0, 10, 10), "a")
    out = add_erase([a], RectShape(4, 4, 6, 6))
    b = reg(RectShape(0, 0, 10, 10), "b")
    out = out + (b,)
    assert len(out[0].erases) == 1 and len(out[1].erases) == 0


def test_move_region_moves_erases_and_keeps_mask_count():
    r = reg(RectShape(0, 0, 10, 10), erases=[RectShape(4, 4, 6, 6)])
    m = move_region(r, 3, 4)
    assert m.shape == RectShape(3, 4, 13, 14)
    assert m.erases == (RectShape(7, 8, 9, 10),)
    assert region_mask(r, (30, 30)).sum() == region_mask(m, (30, 30)).sum() == 96


def test_set_region_bbox_maps_erases():
    r = reg(RectShape(0, 0, 10, 10), erases=[RectShape(4, 4, 6, 6)])
    n = set_region_bbox(r, (0, 0, 20, 10))
    assert n.shape == RectShape(0, 0, 20, 10)
    assert n.erases == (RectShape(8, 4, 12, 6),)


def test_set_region_bbox_min_size():
    n = set_region_bbox(reg(RectShape(0, 0, 10, 10)), (5, 5, 5, 5))
    assert n.shape == RectShape(5, 5, 6, 6)


def test_polygon_transform():
    r = reg(PolygonShape(((0, 0), (10, 0), (0, 10))))
    m = move_region(r, 1, 2)
    assert m.shape.points == ((1, 2), (11, 2), (1, 12))


def test_template_ratio_roundtrip():
    t = Template("t", "ratio", (1000, 500), (reg(RectShape(100, 50, 300, 250)),))
    d = template_to_dict(t)
    s = d["regions"][0]["shape"]
    assert (s["x0"], s["y0"], s["x1"], s["y1"]) == (0.1, 0.1, 0.3, 0.5)
    t2 = template_from_dict(d)
    assert t2.regions[0].shape == RectShape(100, 50, 300, 250)
    out = apply_template(t2, 2000, 1000)
    assert out[0].shape == RectShape(200, 100, 600, 500)
    assert out[0].id != t.regions[0].id


def test_template_px_ignores_size_and_new_ids():
    t = Template("t", "px", (1000, 500), (reg(RectShape(10, 20, 30, 40), "x"),))
    out = apply_template(t, 123, 77)
    assert out[0].shape == RectShape(10, 20, 30, 40)
    assert out[0].id != "x"


def test_template_from_dict_invalid():
    with pytest.raises(ValueError):
        template_from_dict({"name": "x"})
    with pytest.raises(ValueError):
        template_from_dict({"name": "x", "coord_mode": "bad", "base_size": [1, 1], "regions": []})


def test_hex():
    assert hex_to_rgb("#ff8000") == (255, 128, 0)
    assert hex_to_rgb("ff8000") == (255, 128, 0)
    with pytest.raises(ValueError):
        hex_to_rgb("#GG0000")
    assert rgb_to_hex((255, 128, 0)) == "#FF8000"


def test_clamp_fill():
    f = clamp_fill(Fill(block=1, blur_radius=0.1, target=TargetColor((0, 0, 0), 999, 99)))
    assert f.block == 4 and f.blur_radius == 2.0
    assert f.target.tolerance == 255 and f.target.expand == 10
    assert clamp_fill(Fill(kind=FillKind.BLUR)).kind == FillKind.BLUR


def test_ellipse_shape_normalized_on_negative_scale():
    r = reg(EllipseShape(0, 0, 10, 10))
    from app.core.model import transform_region
    t = transform_region(r, -1, 1, 0, 0)
    assert t.shape == EllipseShape(-10, 0, 0, 10)
