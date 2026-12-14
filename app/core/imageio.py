# 이미지 로드(EXIF 회전/모드 정규화), 출력 경로 결정, 안전한 저장
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageOps

from app.core.render import render
from app.logging_setup import get_logger

from app.i18n import t  # noqa: E402

logger = get_logger(__name__)

Image.MAX_IMAGE_PIXELS = 300_000_000

SUPPORTED_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".bmp": "BMP", ".webp": "WEBP"}


class ImageLoadError(Exception):
    pass


@dataclass(frozen=True)
class Loaded:
    image: Image.Image
    icc: bytes | None
    animated: bool


def normalize_mode(im: Image.Image) -> Image.Image:
    if im.mode in ("I;16", "I;16B", "I;16L", "I"):
        a = np.asarray(im).astype(np.float64) / 257.0
        return Image.fromarray(np.clip(np.rint(a), 0, 255).astype(np.uint8), "L").convert("RGB")
    if "A" in im.getbands() or "transparency" in im.info:
        return im.convert("RGBA") if im.mode != "RGBA" else im
    return im.convert("RGB") if im.mode != "RGB" else im


def load_image(path: Path) -> Loaded:
    try:
        with Image.open(path) as src:
            animated = getattr(src, "n_frames", 1) > 1
            src.load()
            icc = src.info.get("icc_profile")
            img = normalize_mode(ImageOps.exif_transpose(src))
            img.load()
        return Loaded(img, icc, animated)
    except Exception as e:  # 파일 경계: 어떤 실패든 한국어 오류로 변환
        logger.warning("이미지 로드 실패: %s", path, exc_info=True)
        raise ImageLoadError(t("open_fail", name=Path(path).name, e=e)) from e


def read_size(path: Path) -> tuple[int, int]:
    try:
        with Image.open(path) as im:
            w, h = im.size
            if im.getexif().get(0x0112) in (5, 6, 7, 8):
                w, h = h, w
        return w, h
    except Exception as e:  # 파일 경계
        raise ImageLoadError(t("size_fail", name=Path(path).name, e=e)) from e


@dataclass(frozen=True)
class SaveOptions:
    use_input_folder: bool
    output_dir: Path
    suffix: str
    out_format: Literal["keep", "png", "jpg"]
    jpeg_quality: int = 95


def _same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(str(a.resolve())).lower() == os.path.normcase(str(b.resolve())).lower()


def resolve_output_path(source: Path | None, opts: SaveOptions, fallback_stem: str) -> Path:
    if not opts.suffix:
        raise ValueError("접미사가 비어 있습니다")
    folder = source.parent if (opts.use_input_folder and source) else Path(opts.output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    stem = source.stem if source else fallback_stem
    if opts.out_format == "png":
        ext = ".png"
    elif opts.out_format == "jpg":
        ext = ".jpg"
    elif source and source.suffix.lower() in SUPPORTED_EXTS:
        ext = source.suffix
    else:
        ext = ".png"

    def taken(p: Path) -> bool:
        return p.exists() or (source is not None and _same_path(p, source))

    cand = folder / f"{stem}{opts.suffix}{ext}"
    n = 2
    while taken(cand):
        cand = folder / f"{stem}{opts.suffix}_{n}{ext}"
        n += 1
    return cand


def save_image(img: Image.Image, path: Path, icc: bytes | None, jpeg_quality: int = 95) -> None:
    path = Path(path)
    fmt = _FORMATS.get(path.suffix.lower())
    if fmt is None:
        raise ValueError(f"지원하지 않는 저장 형식입니다: {path.suffix}")
    kw: dict = {}
    if icc:
        kw["icc_profile"] = icc
    if fmt in ("JPEG", "BMP"):
        if img.mode == "RGBA":
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.getchannel("A"))
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
        if fmt == "JPEG":
            kw.update(quality=jpeg_quality, subsampling=0)
        else:
            kw.pop("icc_profile", None)
    elif fmt == "WEBP":
        kw.update(quality=95, method=6)
    tmp = path.with_name(path.name + ".part")
    try:
        img.save(tmp, format=fmt, **kw)
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def export_one(image: Image.Image, icc: bytes | None, source: Path | None, regions,
               opts: SaveOptions, fallback_stem: str) -> Path:
    out = render(image, regions)
    path = resolve_output_path(source, opts, fallback_stem)
    save_image(out, path, icc, opts.jpeg_quality)
    logger.info("저장 완료: %s", path)
    return path
