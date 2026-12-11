# 영역/채우기/템플릿 데이터클래스와 영역 변형, 지우기, 직렬화 로직
import re
import uuid
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Literal


class FillKind(StrEnum):
    WHITE = "white"
    BLACK = "black"
    COLOR = "color"
    MOSAIC = "mosaic"
    BLUR = "blur"


@dataclass(frozen=True)
class TargetColor:
    rgb: tuple[int, int, int]
    tolerance: int = 50
    expand: int = 2


@dataclass(frozen=True)
class Fill:
    kind: FillKind = FillKind.MOSAIC
    color: tuple[int, int, int] = (255, 255, 255)
    block: int = 16
    blur_radius: float = 12.0
    target: TargetColor | None = None


@dataclass(frozen=True)
class RectShape:
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True)
class EllipseShape:
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True)
class PolygonShape:
    points: tuple[tuple[float, float], ...]


Shape = RectShape | EllipseShape | PolygonShape


@dataclass(frozen=True)
class Region:
    id: str
    shape: Shape
    fill: Fill
    erases: tuple[RectShape, ...] = ()


@dataclass(frozen=True)
class Template:
    name: str
    coord_mode: Literal["px", "ratio"]
    base_size: tuple[int, int]
    regions: tuple[Region, ...]


def new_region_id() -> str:
    return uuid.uuid4().hex[:12]


def _clip(v, lo, hi):
    return max(lo, min(hi, v))


def clamp_fill(f: Fill) -> Fill:
    t = f.target
    if t is not None:
        t = replace(t, tolerance=int(_clip(t.tolerance, 0, 255)), expand=int(_clip(t.expand, 0, 10)))
    return replace(
        f,
        block=int(_clip(f.block, 4, 256)),
        blur_radius=float(_clip(f.blur_radius, 2.0, 100.0)),
        target=t,
    )


_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{6})$")


def hex_to_rgb(s: str) -> tuple[int, int, int]:
    m = _HEX_RE.match(s.strip()) if isinstance(s, str) else None
    if not m:
        raise ValueError(f"색상 형식이 올바르지 않습니다: {s!r} (예: #FF8000)")
    v = m.group(1)
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def rgb_to_hex(rgb) -> str:
    r, g, b = rgb
    return f"#{int(r):02X}{int(g):02X}{int(b):02X}"


def shape_bbox(shape: Shape) -> tuple[float, float, float, float]:
    if isinstance(shape, PolygonShape):
        xs = [p[0] for p in shape.points]
        ys = [p[1] for p in shape.points]
        return min(xs), min(ys), max(xs), max(ys)
    return shape.x0, shape.y0, shape.x1, shape.y1


def region_bbox(r: Region) -> tuple[float, float, float, float]:
    return shape_bbox(r.shape)


def _tx_shape(shape: Shape, sx, sy, dx, dy, origin):
    ox, oy = origin

    def fx(x):
        return ox + (x - ox) * sx + dx

    def fy(y):
        return oy + (y - oy) * sy + dy

    if isinstance(shape, PolygonShape):
        return PolygonShape(tuple((fx(x), fy(y)) for x, y in shape.points))
    xa, xb = fx(shape.x0), fx(shape.x1)
    ya, yb = fy(shape.y0), fy(shape.y1)
    return type(shape)(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))


def transform_region(r: Region, sx: float, sy: float, dx: float, dy: float,
                     origin: tuple[float, float] = (0.0, 0.0)) -> Region:
    shape = _tx_shape(r.shape, sx, sy, dx, dy, origin)
    erases = tuple(_tx_shape(e, sx, sy, dx, dy, origin) for e in r.erases)
    return replace(r, shape=shape, erases=erases)


def move_region(r: Region, dx: float, dy: float) -> Region:
    return transform_region(r, 1.0, 1.0, dx, dy)


def set_region_bbox(r: Region, new_bbox: tuple[float, float, float, float]) -> Region:
    ox0, oy0, ox1, oy1 = region_bbox(r)
    nx0, ny0, nx1, ny1 = new_bbox
    nx0, nx1 = min(nx0, nx1), max(nx0, nx1)
    ny0, ny1 = min(ny0, ny1), max(ny0, ny1)
    if nx1 - nx0 < 1:
        nx1 = nx0 + 1
    if ny1 - ny0 < 1:
        ny1 = ny0 + 1
    ow, oh = ox1 - ox0, oy1 - oy0
    sx = (nx1 - nx0) / ow if ow > 0 else 1.0
    sy = (ny1 - ny0) / oh if oh > 0 else 1.0
    return transform_region(r, sx, sy, nx0 - ox0, ny0 - oy0, origin=(ox0, oy0))


def add_erase(regions, rect: RectShape) -> tuple[Region, ...]:
    out: list[Region] = []
    for r in regions:
        bx0, by0, bx1, by1 = region_bbox(r)
        if rect.x0 <= bx0 and rect.y0 <= by0 and rect.x1 >= bx1 and rect.y1 >= by1:
            continue
        iw = min(rect.x1, bx1) - max(rect.x0, bx0)
        ih = min(rect.y1, by1) - max(rect.y0, by0)
        if iw > 0 and ih > 0:
            out.append(replace(r, erases=r.erases + (rect,)))
        else:
            out.append(r)
    return tuple(out)


def apply_template(t: Template, w: int, h: int) -> tuple[Region, ...]:
    bw, bh = t.base_size
    if t.coord_mode == "ratio":
        sx, sy = w / bw, h / bh
    else:
        sx = sy = 1.0
    return tuple(
        replace(transform_region(r, sx, sy, 0.0, 0.0), id=new_region_id()) for r in t.regions
    )


# ---------------------------------------------------------------- 직렬화

def fill_to_dict(f: Fill) -> dict:
    t = f.target
    return {
        "kind": f.kind.value,
        "color": rgb_to_hex(f.color),
        "block": f.block,
        "blur_radius": f.blur_radius,
        "target": None if t is None else {
            "color": rgb_to_hex(t.rgb), "tolerance": t.tolerance, "expand": t.expand},
    }


def fill_from_dict(d: dict) -> Fill:
    if not isinstance(d, dict):
        raise ValueError("fill 이 객체가 아닙니다")
    base = Fill()
    try:
        kind = FillKind(d.get("kind", base.kind.value))
        color = hex_to_rgb(d["color"]) if "color" in d else base.color
        block = int(d.get("block", base.block))
        blur = float(d.get("blur_radius", base.blur_radius))
        td = d.get("target")
        target = None
        if td is not None:
            if not isinstance(td, dict):
                raise ValueError("target 이 객체가 아닙니다")
            tb = TargetColor((0, 0, 0))
            target = TargetColor(
                hex_to_rgb(td["color"]),
                int(td.get("tolerance", tb.tolerance)),
                int(td.get("expand", tb.expand)),
            )
    except (KeyError, TypeError) as e:
        raise ValueError(f"fill 형식 오류: {e}") from e
    return clamp_fill(Fill(kind, color, block, blur, target))


def _num(v) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"숫자가 아닙니다: {v!r}")
    return float(v)


def _rect_to_dict(s, fx, fy) -> dict:
    return {"x0": fx(s.x0), "y0": fy(s.y0), "x1": fx(s.x1), "y1": fy(s.y1)}


def template_to_dict(t: Template) -> dict:
    bw, bh = t.base_size
    if t.coord_mode == "ratio":
        def fx(x):
            return round(x / bw, 10)

        def fy(y):
            return round(y / bh, 10)
    else:
        def fx(x):
            return x

        fy = fx
    regions = []
    for r in t.regions:
        s = r.shape
        if isinstance(s, PolygonShape):
            sd = {"kind": "polygon", "points": [[fx(x), fy(y)] for x, y in s.points]}
        else:
            kind = "rect" if isinstance(s, RectShape) else "ellipse"
            sd = {"kind": kind, **_rect_to_dict(s, fx, fy)}
        regions.append({
            "shape": sd,
            "fill": fill_to_dict(r.fill),
            "erases": [_rect_to_dict(e, fx, fy) for e in r.erases],
        })
    return {"name": t.name, "coord_mode": t.coord_mode, "base_size": [bw, bh], "regions": regions}


def template_from_dict(d: dict) -> Template:
    try:
        if not isinstance(d, dict):
            raise ValueError("템플릿이 객체가 아닙니다")
        name = d["name"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("템플릿 이름이 비어 있습니다")
        mode = d["coord_mode"]
        if mode not in ("px", "ratio"):
            raise ValueError(f"coord_mode 오류: {mode!r}")
        bs = d["base_size"]
        if len(bs) != 2:
            raise ValueError("base_size 오류")
        bw, bh = int(_num(bs[0])), int(_num(bs[1]))
        if bw <= 0 or bh <= 0:
            raise ValueError("base_size 는 양수여야 합니다")
        if mode == "ratio":
            def fx(x):
                return round(_num(x) * bw, 6)

            def fy(y):
                return round(_num(y) * bh, 6)
        else:
            def fx(x):
                return _num(x)

            fy = fx
        regions = []
        for rd in d["regions"]:
            sd = rd["shape"]
            kind = sd["kind"]
            if kind == "polygon":
                pts = tuple((fx(p[0]), fy(p[1])) for p in sd["points"])
                if len(pts) < 3:
                    raise ValueError("다각형은 3개 이상의 점이 필요합니다")
                shape: Shape = PolygonShape(pts)
            elif kind in ("rect", "ellipse"):
                cls = RectShape if kind == "rect" else EllipseShape
                shape = cls(fx(sd["x0"]), fy(sd["y0"]), fx(sd["x1"]), fy(sd["y1"]))
            else:
                raise ValueError(f"알 수 없는 shape: {kind!r}")
            erases = tuple(
                RectShape(fx(e["x0"]), fy(e["y0"]), fx(e["x1"]), fy(e["y1"]))
                for e in rd.get("erases", [])
            )
            regions.append(Region(new_region_id(), shape, fill_from_dict(rd["fill"]), erases))
    except (KeyError, TypeError, IndexError) as e:
        raise ValueError(f"템플릿 형식 오류: {e}") from e
    return Template(name.strip(), mode, (bw, bh), tuple(regions))
