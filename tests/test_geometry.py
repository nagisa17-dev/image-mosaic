# geometry.py(마스크/포함 판정/hit_test) 단위 테스트
import math

import numpy as np

from app.core.geometry import hit_test, region_contains, region_mask, shape_contains, shape_mask
from app.core.model import EllipseShape, Fill, PolygonShape, RectShape, Region


def test_rect_basic():
    m = shape_mask(RectShape(0, 0, 10, 10), (20, 20))
    assert m.dtype == bool and m.sum() == 100 and m[:10, :10].all()


def test_rect_pixel_center_sampling():
    m = shape_mask(RectShape(0.6, 0, 2.4, 1), (5, 2))
    assert m[0].tolist() == [False, True, False, False, False]
    assert not m[1].any()


def test_rect_clipped():
    assert shape_mask(RectShape(-5, -5, 3, 3), (10, 10)).sum() == 9


def test_ellipse_matches_numpy():
    m = shape_mask(EllipseShape(0, 0, 10, 10), (10, 10))
    c = np.arange(10) + 0.5
    exp = (((c[None, :] - 5) / 5) ** 2 + ((c[:, None] - 5) / 5) ** 2) <= 1
    assert m.sum() == exp.sum() and (m == exp).all()
    assert not m[0, 0] and m[5, 5]


def test_ellipse_zero_width():
    assert shape_mask(EllipseShape(3, 0, 3, 10), (10, 10)).sum() == 0


def test_polygon_triangle():
    assert shape_mask(PolygonShape(((0, 0), (10, 0), (0, 10))), (10, 10)).sum() == 55


def test_polygon_pentagram_center_filled():
    pts = [(50 + 40 * math.sin(2 * math.pi * k / 5), 50 - 40 * math.cos(2 * math.pi * k / 5)) for k in range(5)]
    star = tuple(pts[i] for i in (0, 2, 4, 1, 3))
    m = shape_mask(PolygonShape(star), (100, 100))
    assert m.dtype == bool and m[50, 50]


def test_polygon_outside_image_clipped():
    assert shape_mask(PolygonShape(((-20, -20), (-10, -20), (-10, -10))), (10, 10)).sum() == 0


def test_region_mask_erase():
    r = Region("a", RectShape(0, 0, 10, 10), Fill(), (RectShape(4, 4, 6, 6),))
    assert region_mask(r, (10, 10)).sum() == 96


def test_contains_matches_mask():
    sh = EllipseShape(1, 1, 9, 7)
    m = shape_mask(sh, (10, 10))
    for j in range(10):
        for i in range(10):
            assert shape_contains(sh, i + 0.5, j + 0.5) == m[j, i]


def test_hit_test_layers_and_erase():
    a = Region("a", RectShape(0, 0, 10, 10), Fill())
    b = Region("b", RectShape(5, 5, 15, 15), Fill(), (RectShape(8, 8, 12, 12),))
    assert hit_test([a, b], 6, 6) == "b"
    assert hit_test([a, b], 2, 2) == "a"
    assert hit_test([a, b], 9, 9) == "a"
    assert hit_test([a, b], 14, 14) == "b"
    assert hit_test([a, b], 30, 30) is None
    assert region_contains(b, 9, 9) is False
