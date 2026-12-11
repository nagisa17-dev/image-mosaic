# 휠 스크롤로 값이 바뀌지 않는 공용 스핀박스와 콤보박스
"""
widgets.py
- 스핀박스 UP/DOWN 화살표 버튼 금지 + 휠 스크롤로 값이 바뀌는 사고 방지.
- 값 입력은 키보드 직접 입력만.
"""

from PySide6.QtWidgets import QAbstractSpinBox, QSpinBox, QDoubleSpinBox, QComboBox


class NoWheelSpinBox(QSpinBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)

    def wheelEvent(self, e):
        e.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)

    def wheelEvent(self, e):
        e.ignore()


class NoWheelComboBox(QComboBox):
    def wheelEvent(self, e):
        e.ignore()
