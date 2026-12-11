# render.py(채우기 종류, 대상색, 미리보기, 성능) 단위 테스트
import time

import numpy as np
from PIL import Image

from app.core.geometry import region_mask
from app.core.model import EllipseShape, Fill, FillKind, RectShape, Region, TargetColor
from app.core.render import pick_color, render, render_preview


def R(shape, fill, rid="r"):
    return Region(rid, shape, fill)


def img_from(a):
    return Image.fromarray(np.asarray(a, dtype=np.uint8))


def rnd(w, h, mode="RGB", hi=255, seed=0):
    rng = np.random.default_rng(seed)
    c = 3 if mode == "RGB" else 4
    return Image.fromarray(rng.integers(0, hi, (h, w, c), dtype=np.uint8), mode)


def test_white_fill_and_original_untouched():
    im = rnd(20, 20)
    before = im.tobytes()
    out = render(im, [R(RectShape(5, 5, 10, 10), Fill(kind=FillKind.WHITE))])
    a = np.array(out)
    assert (a[5:10, 5:10] == 255).all()
    assert im.tobytes() == before
    assert (a[:5] == np.array(im)[:5]).all()


def test_rgba_color_alpha_255():
    im = Image.new("RGBA", (10, 10), (9, 9, 9, 10))
    out = render(im, [R(RectShape(0, 0, 5, 5), Fill(kind=FillKind.COLOR, color=(1, 2, 3)))])
    a = np.array(out)
    assert out.mode == "RGBA"
    assert (a[:5, :5] == (1, 2, 3, 255)).all()
    assert (a[5:, :] == (9, 9, 9, 10)).all() and (a[:, 5:] == (9, 9, 9, 10)).all()


def test_mosaic_uniform_average():
    a = np.zeros((4, 4, 3), np.uint8)
    a[:, 2:] = 200
    out = np.array(render(img_from(a), [R(RectShape(0, 0, 4, 4), Fill(kind=FillKind.MOSAIC, block=4))]))
    assert (out == 100).all()


def test_mosaic_average_only_mask_pixels():
    a = np.zeros((4, 4, 3), np.uint8)
    a[:, 2:] = 200
    out = np.array(render(img_from(a), [R(RectShape(2, 0, 4, 4), Fill(kind=FillKind.MOSAIC, block=4))]))
    assert (out[:, 2:] == 200).all() and (out[:, :2] == 0).all()


def test_mosaic_grid_anchored_at_origin():
    a = np.zeros((4, 8, 3), np.uint8)
    a[:] = (np.arange(8) * 10)[None, :, None]
    out = np.array(render(img_from(a), [R(RectShape(2, 0, 6, 4), Fill(kind=FillKind.MOSAIC, block=4))]))
    assert (out[:, 2:4] == 25).all() and (out[:, 4:6] == 45).all()
    assert (out[:, :2] == a[:, :2]).all() and (out[:, 6:] == a[:, 6:]).all()


def test_mosaic_rounding_half_up():
    a = np.zeros((1, 4, 3), np.uint8)
    a[0, 0] = 1
    a[0, 1] = 0
    out = np.array(render(img_from(a), [R(RectShape(0, 0, 2, 1), Fill(kind=FillKind.MOSAIC, block=4))]))
    assert (out[0, :2] == 1).all()


def test_blur_constant_unchanged():
    im = Image.new("RGB", (40, 40), (77, 120, 200))
    out = render(im, [R(RectShape(5, 5, 30, 30), Fill(kind=FillKind.BLUR, blur_radius=5))])
    assert out.tobytes() == im.tobytes()


def test_blur_outside_identical_inside_changed():
    im = rnd(60, 60, seed=3)
    out = render(im, [R(RectShape(10, 10, 40, 40), Fill(kind=FillKind.BLUR, blur_radius=4))])
    a, b = np.array(im), np.array(out)
    m = np.zeros((60, 60), bool)
    m[10:40, 10:40] = True
    assert (a[~m] == b[~m]).all()
    assert (a[m] != b[m]).any()


def test_target_tolerance_boundary():
    a = np.zeros((1, 3, 3), np.uint8)
    a[0, 0] = 100
    a[0, 1] = 110
    a[0, 2] = 111
    fill = Fill(kind=FillKind.WHITE, target=TargetColor((100, 100, 100), 10, 0))
    out = np.array(render(img_from(a), [R(RectShape(0, 0, 3, 1), fill)]))
    assert (out[0, 0] == 255).all() and (out[0, 1] == 255).all()
    assert (out[0, 2] == 111).all()


def test_target_uses_original_not_canvas():
    im = Image.new("RGB", (6, 6), (100, 100, 100))
    full = RectShape(0, 0, 6, 6)
    regs = [R(full, Fill(kind=FillKind.BLACK), "a"),
            R(full, Fill(kind=FillKind.WHITE, target=TargetColor((100, 100, 100), 0, 0)), "b")]
    assert (np.array(render(im, regs)) == 255).all()


def test_target_expand_limited_to_region():
    a = np.zeros((20, 20, 3), np.uint8)
    a[10, 10] = 255
    fill = Fill(kind=FillKind.WHITE, target=TargetColor((255, 255, 255), 0, 2))
    out = np.array(render(img_from(a), [R(RectShape(0, 0, 12, 20), fill)]))
    white = (out == 255).all(axis=2)
    assert white.sum() == 20          # x 8..11, y 8..12
    assert not white[:, 12:].any()
    assert white[8:13, 8:12].all()


def test_layer_order():
    im = Image.new("RGB", (10, 10), (50, 50, 50))
    regs = [R(RectShape(0, 0, 10, 10), Fill(kind=FillKind.COLOR, color=(1, 1, 1)), "a"),
            R(RectShape(0, 0, 5, 10), Fill(kind=FillKind.COLOR, color=(2, 2, 2)), "b")]
    a = np.array(render(im, regs))
    assert (a[:, :5] == 2).all() and (a[:, 5:] == 1).all()


def test_render_preview_scale():
    im = Image.new("RGB", (4000, 2000), (10, 20, 30))
    out, s = render_preview(im, [R(RectShape(0, 0, 400, 400), Fill(kind=FillKind.WHITE))], 2048)
    assert out.size == (2048, 1024) and abs(s - 0.512) < 1e-9
    assert np.array(out)[0, 0].tolist() == [255, 255, 255]
    out2, s2 = render_preview(Image.new("RGB", (100, 50)), [], 2048)
    assert s2 == 1.0 and out2.size == (100, 50)


def test_pick_color_clamped():
    a = np.zeros((4, 4, 3), np.uint8)
    a[3, 3] = (1, 2, 3)
    a[0, 0] = (9, 8, 7)
    im = img_from(a)
    assert pick_color(im, 3.9, 3.1) == (1, 2, 3)
    assert pick_color(im, 100, 100) == (1, 2, 3)
    assert pick_color(im, -5, -5) == (9, 8, 7)


def test_ellipse_white_leaves_no_original_pixel():
    im = rnd(80, 60, hi=255, seed=5)   # 값 0..254 이므로 255 는 원본에 없음
    reg = R(EllipseShape(7.3, 5.1, 70.2, 52.8), Fill(kind=FillKind.WHITE))
    a, b = np.array(im), np.array(render(im, [reg]))
    m = region_mask(reg, im.size)
    assert (b[m] == 255).all()
    assert (b[~m] == a[~m]).all()
    assert not (b[m] == a[m]).any()


def test_performance_smoke():
    im = rnd(3000, 3000, seed=1)
    reg = R(RectShape(500, 500, 2500, 2500), Fill(kind=FillKind.MOSAIC, block=4))
    t = time.perf_counter()
    render(im, [reg])
    assert time.perf_counter() - t < 5.0
