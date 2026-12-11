# history.py(Undo/Redo) 단위 테스트
from app.core.history import History
from app.core.model import Fill, RectShape, Region


def S(n):
    return (Region(str(n), RectShape(0, 0, 1, 1), Fill()),)


def test_push_undo_redo():
    h = History()
    assert h.push(S(1)) and h.push(S(2))
    assert h.undo() == S(1) and h.undo() == () and h.undo() is None
    assert h.redo() == S(1) and h.redo() == S(2) and h.redo() is None


def test_same_state_not_pushed():
    h = History(S(1))
    assert h.push(S(1)) is False and not h.can_undo


def test_push_clears_redo():
    h = History()
    h.push(S(1)); h.push(S(2)); h.undo()
    assert h.can_redo
    h.push(S(3))
    assert not h.can_redo and h.current == S(3)


def test_limit():
    h = History(limit=3)
    for i in range(1, 6):
        h.push(S(i))
    n = 0
    while h.undo() is not None:
        n += 1
    assert n == 3
