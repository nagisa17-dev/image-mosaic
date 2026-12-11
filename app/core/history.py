# 장별 영역 스냅샷 Undo/Redo 이력
from app.core.model import Region

State = tuple[Region, ...]


class History:
    def __init__(self, initial: State = (), limit: int = 100) -> None:
        self._states: list[State] = [initial]
        self._idx = 0
        self._limit = limit

    @property
    def current(self) -> State:
        return self._states[self._idx]

    def push(self, state: State) -> bool:
        if state == self.current:
            return False
        del self._states[self._idx + 1:]
        self._states.append(state)
        if len(self._states) > self._limit + 1:
            self._states.pop(0)
        self._idx = len(self._states) - 1
        return True

    def undo(self) -> State | None:
        if not self.can_undo:
            return None
        self._idx -= 1
        return self.current

    def redo(self) -> State | None:
        if not self.can_redo:
            return None
        self._idx += 1
        return self.current

    @property
    def can_undo(self) -> bool:
        return self._idx > 0

    @property
    def can_redo(self) -> bool:
        return self._idx < len(self._states) - 1
