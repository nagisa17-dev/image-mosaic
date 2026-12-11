# imageio.py(로드/크기/출력경로/저장/export) 단위 테스트
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageCms, JpegImagePlugin

from app.core.imageio import (ImageLoadError, SaveOptions, export_one, load_image, read_size,
                              resolve_output_path, save_image)
from app.core.model import Fill, FillKind, RectShape, Region


def opts(tmp_path, **kw):
    d = dict(use_input_folder=True, output_dir=tmp_path / "out", suffix="_mosaic", out_format="keep")
    d.update(kw)
    return SaveOptions(**d)


def test_resolve_input_folder_keeps_ext(tmp_path):
    src = tmp_path / "a.JPG"
    src.write_bytes(b"x")
    assert resolve_output_path(src, opts(tmp_path), "f") == tmp_path / "a_mosaic.JPG"


def test_resolve_collision(tmp_path):
    src = tmp_path / "a.png"
    src.write_bytes(b"x")
    (tmp_path / "a_mosaic.png").write_bytes(b"x")
    assert resolve_output_path(src, opts(tmp_path), "f").name == "a_mosaic_2.png"
    (tmp_path / "a_mosaic_2.png").write_bytes(b"x")
    assert resolve_output_path(src, opts(tmp_path), "f").name == "a_mosaic_3.png"


def test_resolve_empty_suffix_rejected(tmp_path):
    src = tmp_path / "a.png"
    src.write_bytes(b"x")
    with pytest.raises(ValueError):
        resolve_output_path(src, opts(tmp_path, suffix=""), "f")


def test_resolve_no_source_uses_output_dir(tmp_path):
    p = resolve_output_path(None, opts(tmp_path), "clip")
    assert p == tmp_path / "out" / "clip_mosaic.png" and p.parent.is_dir()


def test_resolve_format_override(tmp_path):
    src = tmp_path / "a.png"
    src.write_bytes(b"x")
    assert resolve_output_path(src, opts(tmp_path, out_format="jpg"), "f").name == "a_mosaic.jpg"


def test_resolve_korean_space_hash_folder(tmp_path):
    d = tmp_path / "한글 폴더 #1"
    d.mkdir()
    src = d / "사진.png"
    Image.new("RGB", (4, 4)).save(src)
    out = export_one(load_image(src).image, None, src, [], opts(tmp_path), "f")
    assert out == d / "사진_mosaic.png" and out.exists()


def test_save_rgba_to_jpg_white_bg_444_icc_no_exif(tmp_path):
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    out = tmp_path / "o.jpg"
    save_image(im, out, icc, 90)
    r = Image.open(out)
    assert r.mode == "RGB"
    assert min(r.getpixel((8, 8))) >= 250
    assert JpegImagePlugin.get_sampling(r) == 0
    assert r.info.get("icc_profile") == icc
    assert len(r.getexif()) == 0
    assert not list(tmp_path.glob("*.part"))


def test_save_png_and_failure_cleans_part(tmp_path):
    out = tmp_path / "o.png"
    save_image(Image.new("RGBA", (4, 4), (1, 2, 3, 4)), out, None)
    assert Image.open(out).getpixel((0, 0)) == (1, 2, 3, 4)
    with pytest.raises(ValueError):
        save_image(Image.new("RGB", (4, 4)), tmp_path / "o.xyz", None)
    assert not list(tmp_path.glob("*.part"))


def test_export_one_source_unchanged(tmp_path):
    src = tmp_path / "s.png"
    Image.new("RGB", (20, 20), (5, 5, 5)).save(src)
    before = src.read_bytes()
    loaded = load_image(src)
    reg = Region("r", RectShape(0, 0, 10, 10), Fill(kind=FillKind.WHITE))
    out = export_one(loaded.image, loaded.icc, src, [reg], opts(tmp_path), "f")
    assert src.read_bytes() == before and out != src and out.exists()
    assert Image.open(out).getpixel((0, 0)) == (255, 255, 255)


def test_export_strips_exif(tmp_path):
    src = tmp_path / "e.jpg"
    ex = Image.Exif()
    ex[0x010F] = "cam"
    Image.new("RGB", (50, 50), (1, 2, 3)).save(src, exif=ex)
    loaded = load_image(src)
    out = export_one(loaded.image, loaded.icc, src, [], opts(tmp_path), "f")
    assert len(Image.open(out).getexif()) == 0


def test_load_orientation6(tmp_path):
    p = tmp_path / "o.jpg"
    ex = Image.Exif()
    ex[0x0112] = 6
    Image.new("RGB", (100, 50), (200, 0, 0)).save(p, exif=ex)
    assert load_image(p).image.size == (50, 100)
    assert read_size(p) == (50, 100)


def test_load_palette_transparency(tmp_path):
    p = tmp_path / "p.png"
    im = Image.new("P", (4, 4), 0)
    im.putpalette([255, 0, 0] * 256)
    im.save(p, transparency=0)
    ld = load_image(p)
    assert ld.image.mode == "RGBA" and ld.image.getpixel((0, 0))[3] == 0


def test_load_16bit_gray(tmp_path):
    p = tmp_path / "g.png"
    Image.fromarray(np.full((4, 4), 40000, np.uint16)).save(p)
    v = load_image(p).image.getpixel((0, 0))
    assert v[0] in (155, 156) and v[0] == v[1] == v[2]


def test_load_cmyk_and_la(tmp_path):
    p = tmp_path / "c.jpg"
    Image.new("CMYK", (8, 8), (0, 0, 0, 0)).save(p)
    assert load_image(p).image.mode == "RGB"
    q = tmp_path / "la.png"
    Image.new("LA", (8, 8), (100, 50)).save(q)
    assert load_image(q).image.mode == "RGBA"


def test_load_animated_webp(tmp_path):
    p = tmp_path / "a.webp"
    f1, f2 = Image.new("RGB", (8, 8), (255, 0, 0)), Image.new("RGB", (8, 8), (0, 255, 0))
    f1.save(p, save_all=True, append_images=[f2], duration=100)
    assert load_image(p).animated is True
    s = tmp_path / "static.png"
    Image.new("RGB", (4, 4)).save(s)
    assert load_image(s).animated is False


def test_load_errors(tmp_path):
    rng = np.random.default_rng(0)
    buf = io.BytesIO()
    Image.fromarray(rng.integers(0, 255, (200, 200, 3), dtype=np.uint8)).save(buf, "JPEG")
    data = buf.getvalue()
    p = tmp_path / "t.jpg"
    p.write_bytes(data[: len(data) // 2])
    with pytest.raises(ImageLoadError):
        load_image(p)
    q = tmp_path / "x.png"
    q.write_text("not an image", encoding="utf-8")
    with pytest.raises(ImageLoadError):
        load_image(q)
    with pytest.raises(ImageLoadError):
        read_size(q)
    with pytest.raises(ImageLoadError):
        load_image(Path(tmp_path / "none.png"))
