# 설정(settings.json)과 템플릿(templates.json)의 안전한 로드/저장
import json
import os
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from app import paths
from app.core.imageio import SaveOptions
from app.i18n import DEFAULT_LANGUAGE, LANGUAGES
from app.core.model import (Fill, Template, clamp_fill, fill_from_dict, fill_to_dict,
                            template_from_dict, template_to_dict)
from app.logging_setup import get_logger

logger = get_logger(__name__)

_BAD_CHARS = set('\\/:*?"<>|')


@dataclass
class Settings:
    version: int = 1
    use_input_folder: bool = True
    output_dir: str = ""
    suffix: str = "_mosaic"
    out_format: str = "keep"
    jpeg_quality: int = 95
    default_fill: Fill = field(default_factory=Fill)
    tolerance: int = 50
    expand: int = 2
    template_coord_mode: str = "ratio"
    window: list[int] = field(default_factory=lambda: [1560, 900])
    splitter: list[int] = field(default_factory=lambda: [260, 940, 360])
    last_open_dir: str = ""
    language: str = DEFAULT_LANGUAGE  # 화면 언어 (ko / en)

    def clamp(self) -> "Settings":
        suffix = self.suffix.strip()
        if not suffix or any(ch in _BAD_CHARS for ch in suffix):
            suffix = "_mosaic"
        return replace(
            self,
            suffix=suffix,
            jpeg_quality=max(50, min(100, self.jpeg_quality)),
            tolerance=max(0, min(255, self.tolerance)),
            expand=max(0, min(10, self.expand)),
            out_format=self.out_format if self.out_format in ("keep", "png", "jpg") else "keep",
            template_coord_mode=self.template_coord_mode if self.template_coord_mode in ("px", "ratio") else "ratio",
            default_fill=replace(clamp_fill(self.default_fill), target=None),
            language=self.language if self.language in LANGUAGES else DEFAULT_LANGUAGE,
        )

    def resolved_output_dir(self) -> Path:
        return Path(self.output_dir) if self.output_dir else paths.DEFAULT_OUTPUT_DIR

    def save_options(self) -> SaveOptions:
        return SaveOptions(self.use_input_folder, self.resolved_output_dir(), self.suffix,
                           self.out_format, self.jpeg_quality)  # type: ignore[arg-type]


def _atomic_write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def load_settings(path: Path) -> Settings:
    base = Settings()
    path = Path(path)
    if not path.exists():
        return base
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("최상위가 객체가 아닙니다")
    except (OSError, ValueError) as e:  # UnicodeDecodeError/JSONDecodeError 는 ValueError
        logger.warning("설정 파일을 읽지 못해 기본값을 사용합니다: %s (%s)", path, e)
        return base
    kw: dict = {}
    for key, default in vars(base).items():
        if key not in data:
            continue
        v = data[key]
        if key == "default_fill":
            try:
                kw[key] = fill_from_dict(v)
            except ValueError:
                logger.warning("설정 default_fill 형식 오류, 기본값 사용")
            continue
        if key in ("window", "splitter"):
            if isinstance(v, list) and len(v) == len(default) and all(_is_int(i) for i in v):
                kw[key] = list(v)
            continue
        ok = _is_int(v) if _is_int(default) else isinstance(v, type(default))
        if ok:
            kw[key] = v
        else:
            logger.warning("설정 %s 타입 오류, 기본값 사용", key)
    return Settings(**kw).clamp()


def save_settings(s: Settings, path: Path) -> None:
    d = {k: v for k, v in vars(s).items() if k != "default_fill"}
    d["default_fill"] = fill_to_dict(replace(s.default_fill, target=None))
    _atomic_write_json(path, d)


def load_templates(path: Path) -> list[Template]:
    path = Path(path)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data["templates"]
        if not isinstance(items, list):
            raise ValueError("templates 가 목록이 아닙니다")
    except (OSError, ValueError, KeyError, TypeError) as e:
        broken = path.with_name(f"{path.name}.broken-{datetime.now():%Y%m%d%H%M%S}")
        logger.warning("템플릿 파일이 깨져 %s 로 옮깁니다: %s", broken.name, e)
        try:
            os.replace(path, broken)
        except OSError:
            logger.warning("깨진 템플릿 파일 이름 변경 실패", exc_info=True)
        return []
    out: list[Template] = []
    seen: set[str] = set()
    for i, item in enumerate(items):
        try:
            t = template_from_dict(item)
        except ValueError as e:
            logger.warning("템플릿 #%d 건너뜀: %s", i, e)
            continue
        if t.name in seen:
            logger.warning("중복 템플릿 이름 건너뜀: %s", t.name)
            continue
        seen.add(t.name)
        out.append(t)
    return out


def save_templates(templates: list[Template], path: Path) -> None:
    _atomic_write_json(path, {"version": 1, "templates": [template_to_dict(t) for t in templates]})
