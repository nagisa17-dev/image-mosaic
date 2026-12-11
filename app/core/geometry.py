# 형태(사각형/타원/다각형)를 픽셀 중심 샘플링 bool 마스크로 만드는 기하 모듈
import math

import numpy as np

from app.core.model import EllipseShape, PolygonShape, Region, RectShape, Shape, shape_bbox


def _inside(shape: Shape, X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """X, Y 는 브로드캐스트 가능한 픽셀 중심 좌표. 마스크와 점 판정이 같은 식을 쓴다."""
    if isinstance(shape, RectShape):
        return (X >= shape.x0) & (X <= shape.x1) & (Y >= shape.y0) & (Y <= shape.y1)
    if isinstance(shape, EllipseShape):
        rx = (shape.x1 - shape.x0) / 2
        ry = (shape.y1 - shape.y0) / 2
        if rx <= 0 or ry <= 0:
            return np.zeros(np.broadcast(X, Y).shape, dtype=bool)
        ex = (shape.x0 + shape.x1) / 2
        ey = (shape.y0 + shape.y1) / 2
        return ((X - ex) / rx) ** 2 + ((Y - ey) / ry) ** 2 <= 1
    pts = shape.points
    n = len(pts)
    wn = np.zeros(np.broadcast(X, Y).shape, dtype=np.int16)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        if ay == by:
            continue
        cross = (bx - ax) * (Y - ay) - (X - ax) * (by - ay)
        if ay < by:
            wn = wn + ((Y >= ay) & (Y < by) & (cross >= 0))
        else:
            wn = wn - ((Y >= by) & (Y < ay) & (cross <= 0))
    return wn != 0


def _span(lo: float, hi: float, n: int) -> tuple[int, int]:
    return max(0, math.floor(lo) - 1), min(n, math.ceil(hi) + 1)


def shape_mask(shape: Shape, size: tuple[int, int]) -> np.ndarray:
    w, h = size
    out = np.zeros((h, w), dtype=bool)
    bx0, by0, bx1, by1 = shape_bbox(shape)
    xa, xb = _span(bx0, bx1, w)
    ya, yb = _span(by0, by1, h)
    if xa >= xb or ya >= yb:
        return out
    X = (np.arange(xa, xb, dtype=np.float64) + 0.5)[None, :]
    Y = (np.arange(ya, yb, dtype=np.float64) + 0.5)[:, None]
    out[ya:yb, xa:xb] = _inside(shape, X, Y)
    return out


def region_mask(region: Region, size: tuple[int, int]) -> np.ndarray:
    m = shape_mask(region.shape, size)
    for e in region.erases:
        m &= ~shape_mask(e, size)
    return m


def shape_contains(shape: Shape, x: float, y: float) -> bool:
    return bool(_inside(shape, np.float64(x), np.float64(y)))


def region_contains(region: Region, x: float, y: float) -> bool:
    if not shape_contains(region.shape, x, y):
        return False
    return not any(shape_contains(e, x, y) for e in region.erases)


def hit_test(regions, x: float, y: float) -> str | None:
    for r in reversed(list(regions)):
        if region_contains(r, x, y):
            return r.id
    return None
