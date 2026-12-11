# 영역 목록을 이미지에 합성(흰색/검정/색/모자이크/블러, 대상색 한정)하는 렌더러
import math
from collections.abc import Sequence
from dataclasses import replace

import numpy as np
from PIL import Image, ImageFilter

from app.core.geometry import region_mask
from app.core.model import FillKind, Region, TargetColor, transform_region


def _work_image(image: Image.Image) -> Image.Image:
    if image.mode in ("RGB", "RGBA"):
        return image
    return image.convert("RGBA" if ("A" in image.getbands() or "transparency" in image.info) else "RGB")


def color_match_mask(orig_rgb: np.ndarray, rgb, tol: int) -> np.ndarray:
    diff = np.abs(orig_rgb[..., :3].astype(np.int16) - np.array(rgb, dtype=np.int16))
    return diff.max(axis=-1) <= tol


def _dilate(m: np.ndarray, e: int) -> np.ndarray:
    h, w = m.shape
    p = np.pad(m, ((0, 0), (e, e)))
    out = p[:, 0:w].copy()
    for k in range(1, 2 * e + 1):
        out |= p[:, k:k + w]
    p = np.pad(out, ((e, e), (0, 0)))
    res = p[0:h].copy()
    for k in range(1, 2 * e + 1):
        res |= p[k:k + h]
    return res


def _effect_mask(mc: np.ndarray, orig_crop: np.ndarray | None, target: TargetColor | None) -> np.ndarray:
    if target is None:
        return mc
    e0 = mc & color_match_mask(orig_crop, target.rgb, target.tolerance)
    if target.expand > 0:
        e0 = _dilate(e0, target.expand) & mc
    return e0


def _mosaic(arr: np.ndarray, m_full: np.ndarray, e_crop: np.ndarray, box, b: int) -> None:
    y0, y1, x0, x1 = box
    h, w, c = arr.shape
    gy0, gy1 = (y0 // b) * b, min(h, -(-y1 // b) * b)
    gx0, gx1 = (x0 // b) * b, min(w, -(-x1 // b) * b)
    hh, ww = gy1 - gy0, gx1 - gx0
    nby, nbx = -(-hh // b), -(-ww // b)
    ph, pw = nby * b, nbx * b
    pix = np.zeros((ph, pw, c), dtype=np.uint8)
    pix[:hh, :ww] = arr[gy0:gy1, gx0:gx1]
    m = np.zeros((ph, pw), dtype=bool)
    m[:hh, :ww] = m_full[gy0:gy1, gx0:gx1]
    e = np.zeros((ph, pw), dtype=bool)
    e[y0 - gy0:y1 - gy0, x0 - gx0:x1 - gx0] = e_crop
    m_r = m.reshape(nby, b, nbx, b)
    sums = (pix.reshape(nby, b, nbx, b, c) * m_r[..., None]).sum(axis=(1, 3), dtype=np.int64)
    cnt = np.maximum(m_r.sum(axis=(1, 3), dtype=np.int64), 1)[..., None]
    vals = ((2 * sums + cnt) // (2 * cnt)).astype(np.uint8)
    full = np.repeat(np.repeat(vals, b, axis=0), b, axis=1)
    sel = e[:hh, :ww]
    sub = arr[gy0:gy1, gx0:gx1]
    sub[sel] = full[:hh, :ww][sel]


def _blur(arr: np.ndarray, e_crop: np.ndarray, box, radius: float) -> None:
    y0, y1, x0, x1 = box
    h, w = arr.shape[:2]
    pad = math.ceil(3 * radius)
    by0, by1 = max(0, y0 - pad), min(h, y1 + pad)
    bx0, bx1 = max(0, x0 - pad), min(w, x1 + pad)
    crop = Image.fromarray(np.ascontiguousarray(arr[by0:by1, bx0:bx1]))
    blurred = np.asarray(crop.filter(ImageFilter.GaussianBlur(radius)))
    bl = blurred[y0 - by0:y1 - by0, x0 - bx0:x1 - bx0]
    sub = arr[y0:y1, x0:x1]
    sub[e_crop] = bl[e_crop]


def render(image: Image.Image, regions: Sequence[Region]) -> Image.Image:
    img = _work_image(image)
    arr = np.array(img)
    h, w, c = arr.shape
    orig_rgb = arr[..., :3].copy() if any(r.fill.target for r in regions) else None
    for region in regions:
        m = region_mask(region, (w, h))
        rows = np.flatnonzero(m.any(axis=1))
        if rows.size == 0:
            continue
        cols = np.flatnonzero(m.any(axis=0))
        y0, y1, x0, x1 = int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1
        fill = region.fill
        orig_crop = orig_rgb[y0:y1, x0:x1] if fill.target else None
        e = _effect_mask(m[y0:y1, x0:x1], orig_crop, fill.target)
        if not e.any():
            continue
        if fill.kind in (FillKind.WHITE, FillKind.BLACK, FillKind.COLOR):
            col = {FillKind.WHITE: (255, 255, 255), FillKind.BLACK: (0, 0, 0)}.get(fill.kind, fill.color)
            if c == 4:
                col = (*col, 255)
            arr[y0:y1, x0:x1][e] = col
        elif fill.kind == FillKind.MOSAIC:
            _mosaic(arr, m, e, (y0, y1, x0, x1), fill.block)
        else:
            _blur(arr, e, (y0, y1, x0, x1), fill.blur_radius)
    return Image.fromarray(arr, img.mode)


def render_preview(image: Image.Image, regions: Sequence[Region], max_side: int = 2048) -> tuple[Image.Image, float]:
    img = _work_image(image)
    W, H = img.size
    s = min(1.0, max_side / max(W, H))
    if s == 1.0:
        return render(img, regions), 1.0
    small = img.resize((round(W * s), round(H * s)), Image.Resampling.BILINEAR)
    scaled = []
    for r in regions:
        t = transform_region(r, s, s, 0.0, 0.0)
        f = replace(t.fill, block=max(2, round(t.fill.block * s)), blur_radius=max(0.5, t.fill.blur_radius * s))
        scaled.append(replace(t, fill=f))
    return render(small, scaled), s


def pick_color(image: Image.Image, x: float, y: float) -> tuple[int, int, int]:
    ix = min(max(int(math.floor(x)), 0), image.width - 1)
    iy = min(max(int(math.floor(y)), 0), image.height - 1)
    px = image.crop((ix, iy, ix + 1, iy + 1)).convert("RGB").getpixel((0, 0))
    return int(px[0]), int(px[1]), int(px[2])
