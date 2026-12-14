# 이미지 목록/영역/선택/Undo 를 보관하는 GUI 단일 진실원(DocumentModel)
import os
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QObject, Signal

from app.core.history import History
from app.core.imageio import SUPPORTED_EXTS, ImageLoadError, Loaded, load_image, read_size
from app.core.model import Fill, Region, clamp_fill
from app.i18n import t
from app.logging_setup import get_logger

logger = get_logger(__name__)


@dataclass
class ImageEntry:
    id: str
    source: Path | None
    name: str
    size: tuple[int, int]
    history: History
    pil: Image.Image | None = None   # 클립보드 이미지만 보유
    checked: bool = False
    animated: bool = False


def _norm(p: Path) -> str:
    try:
        return os.path.normcase(str(Path(p).resolve()))
    except OSError:
        return os.path.normcase(str(p))


def _is_animated(p: Path) -> bool:
    try:
        with Image.open(p) as im:
            return getattr(im, "n_frames", 1) > 1
    except Exception:  # 파일 경계: 판정 실패는 비애니메이션으로 취급
        return False


def _strip_target(f: Fill) -> Fill:
    return replace(clamp_fill(f), target=None)


class DocumentModel(QObject):
    entries_changed = Signal()
    current_changed = Signal(str)
    regions_changed = Signal(str)
    selection_changed = Signal(str)
    history_changed = Signal()
    default_fill_changed = Signal()

    def __init__(self, default_fill: Fill | None = None, parent=None) -> None:
        super().__init__(parent)
        self.entries: list[ImageEntry] = []
        self.selected_id = ""
        self.default_fill: Fill = _strip_target(default_fill or Fill())
        self._current_id = ""
        self._cache: tuple[str, Loaded] | None = None

    # ------------------------------------------------------------ 조회
    def entry(self, entry_id: str) -> ImageEntry | None:
        for e in self.entries:
            if e.id == entry_id:
                return e
        return None

    @property
    def current(self) -> ImageEntry | None:
        return self.entry(self._current_id)

    def regions(self, entry_id: str) -> tuple[Region, ...]:
        e = self.entry(entry_id)
        return e.history.current if e else ()

    def selected_region(self) -> Region | None:
        cur = self.current
        if not cur or not self.selected_id:
            return None
        for r in cur.history.current:
            if r.id == self.selected_id:
                return r
        return None

    def loaded_for(self, entry_id: str) -> Loaded:
        e = self.entry(entry_id)
        if e is None:
            raise ImageLoadError(t("image_not_found"))
        if e.pil is not None:
            return Loaded(e.pil, None, False)
        if self._cache and self._cache[0] == entry_id:
            return self._cache[1]
        assert e.source is not None
        loaded = load_image(e.source)
        if loaded.image.size != e.size:
            logger.warning("이미지 크기 불일치 %s: %s -> %s", e.name, e.size, loaded.image.size)
            e.size = loaded.image.size
        self._cache = (entry_id, loaded)
        return loaded

    # ------------------------------------------------------------ 등록/제거
    def add_paths(self, paths: Iterable[Path]) -> tuple[int, list[str]]:
        existing = {_norm(e.source) for e in self.entries if e.source}
        added: list[str] = []
        errors: list[str] = []
        for p in paths:
            p = Path(p)
            if p.suffix.lower() not in SUPPORTED_EXTS:
                continue
            key = _norm(p)
            if key in existing:
                continue
            try:
                size = read_size(p)
            except ImageLoadError as ex:
                errors.append(str(ex))
                continue
            existing.add(key)
            animated = _is_animated(p)
            eid = uuid.uuid4().hex[:12]
            self.entries.append(ImageEntry(eid, p, p.name, size, History(), None, False, animated))
            added.append(eid)
        if added:
            self.entries_changed.emit()
            if not self._current_id:
                self.set_current(added[0])
        return len(added), errors

    def add_pil(self, img: Image.Image, name: str) -> str:
        eid = uuid.uuid4().hex[:12]
        self.entries.append(ImageEntry(eid, None, name, img.size, History(), img))
        self.entries_changed.emit()
        if not self._current_id:
            self.set_current(eid)
        return eid

    def remove(self, ids: Iterable[str]) -> None:
        idset = set(ids)
        if not idset:
            return
        old_idx = next((i for i, e in enumerate(self.entries) if e.id == self._current_id), -1)
        keep = [e for e in self.entries if e.id not in idset]
        if len(keep) == len(self.entries):
            return
        self.entries = keep
        if self._cache and self._cache[0] in idset:
            self._cache = None
        self.entries_changed.emit()
        if self._current_id in idset:
            new = ""
            if keep:
                new = keep[min(max(old_idx, 0), len(keep) - 1)].id
            self._current_id = ""
            self.set_current(new, force=True)

    def set_checked(self, entry_id: str, checked: bool) -> None:
        e = self.entry(entry_id)
        if e and e.checked != checked:
            e.checked = checked
            self.entries_changed.emit()

    def set_all_checked(self, checked: bool) -> None:
        changed = False
        for e in self.entries:
            if e.checked != checked:
                e.checked = checked
                changed = True
        if changed:
            self.entries_changed.emit()

    def set_current(self, entry_id: str, force: bool = False) -> None:
        if entry_id and self.entry(entry_id) is None:
            entry_id = ""
        if entry_id == self._current_id and not force:
            return
        self._current_id = entry_id
        had_sel = bool(self.selected_id)
        self.selected_id = ""
        self.current_changed.emit(entry_id)
        if had_sel:
            self.selection_changed.emit("")
        self.history_changed.emit()

    # ------------------------------------------------------------ 편집
    def _fix_selection(self, entry: ImageEntry) -> bool:
        if entry.id == self._current_id and self.selected_id:
            if all(r.id != self.selected_id for r in entry.history.current):
                self.selected_id = ""
                return True
        return False

    def commit(self, entry_id: str, new_regions: tuple[Region, ...]) -> None:
        e = self.entry(entry_id)
        if e is None:
            return
        if e.history.push(tuple(new_regions)):
            cleared = self._fix_selection(e)
            self.regions_changed.emit(entry_id)
            if cleared:
                self.selection_changed.emit("")
            self.history_changed.emit()

    def _step(self, undo: bool) -> None:
        e = self.current
        if e is None:
            return
        r = e.history.undo() if undo else e.history.redo()
        if r is None:
            return
        cleared = self._fix_selection(e)
        self.regions_changed.emit(e.id)
        if cleared:
            self.selection_changed.emit("")
        self.history_changed.emit()

    def undo(self) -> None:
        self._step(True)

    def redo(self) -> None:
        self._step(False)

    def select(self, region_id: str) -> None:
        if region_id:
            cur = self.current
            if not cur or all(r.id != region_id for r in cur.history.current):
                region_id = ""
        if region_id == self.selected_id:
            return
        self.selected_id = region_id
        self.selection_changed.emit(region_id)

    def set_default_fill(self, f: Fill) -> None:
        f = _strip_target(f)
        if f != self.default_fill:
            self.default_fill = f
            self.default_fill_changed.emit()

    def set_region_fill(self, region_id: str, fill: Fill) -> None:
        """영역 채우기를 바꾸고 default_fill 도 같은 값(target 제외)으로 갱신한다."""
        cur = self.current
        if cur is None:
            return
        fill = clamp_fill(fill)
        regs = tuple(replace(r, fill=fill) if r.id == region_id else r for r in cur.history.current)
        self.commit(cur.id, regs)
        self.set_default_fill(fill)
