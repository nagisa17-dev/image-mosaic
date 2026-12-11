# theme.py 에 없는 위젯(라디오/툴팁 등) 스타일을 덧붙인 앱 전역 QSS
from app import theme

_EXTRA = f"""
QCheckBox, QRadioButton {{ background:transparent; }}
QRadioButton {{ color:{theme.C_TEXT}; spacing:6px; }}
QRadioButton::indicator {{ width:14px; height:14px; border:1px solid {theme.C_BORDER};
    border-radius:8px; background:{theme.C_SURFACE}; }}
QRadioButton::indicator:checked {{ border:4px solid {theme.C_ACCENT}; width:8px; height:8px; }}
QRadioButton::indicator:hover {{ border-color:{theme.C_ACCENT}; }}
QPushButton#secondary:disabled {{ color:{theme.C_TERT}; background:{theme.C_INPUT_DIS};
    border-color:{theme.C_DIVIDER}; }}
QToolTip {{ background:{theme.C_SURFACE}; color:{theme.C_TEXT}; border:1px solid {theme.C_BORDER};
    padding:4px 6px; }}
"""


def app_stylesheet() -> str:
    return theme.stylesheet() + _EXTRA
