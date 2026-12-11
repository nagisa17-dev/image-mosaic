# 밝은 테마 색상 상수와 앱 전역 스타일시트
"""
theme.py
- 색상 상수 + stylesheet() (앱 전역 QSS).
- main.py에서 QApplication.setStyleSheet(stylesheet())로 적용해 다이얼로그까지 일관.
"""

# ── 색상 ────────────────────────────────────────────────
C_BG = "#f3f3f3"
C_SURFACE = "#ffffff"
C_BORDER = "#d1d1d1"
C_DIVIDER = "#e0e0e0"
C_GROUPB = "#e5e5e5"
C_GRID = "#f0f0f0"
C_ACCENT = "#005fb8"
C_ACC_HOVER = "#1a6fc4"
C_ACC_PRESS = "#004e99"
C_ACC_DIS = "#a0c4e8"
C_TEXT = "#1a1a1a"
C_MUTED = "#616161"
C_TERT = "#a0a0a0"
C_INPUT_DIS = "#f5f5f5"
C_SEL = "#cce4f7"
C_ROW_ALT = "#fafafa"
C_ROW_SEL = "#e8f0fe"
C_HDR = "#fafafa"
C_GREEN = "#0f7b0f"
C_RED = "#c42b1c"
C_RED_HOVER = "#fdf1f0"

# ── 로그 잉크 (흰 콘솔에서 보이도록 어두운 색) ────────────
LOG_TEXT = C_TEXT
LOG_ACCENT = C_ACCENT
LOG_OK = C_GREEN
LOG_WARN = "#9a6a00"   # amber
LOG_ERR = C_RED
LOG_MUTED = C_MUTED


def stylesheet() -> str:
    return f"""
QMainWindow, QDialog, QWidget {{ background:{C_BG}; color:{C_TEXT};
    font-family:'Segoe UI','Malgun Gothic',sans-serif; font-size:13px; }}
QFrame#header {{ background:{C_SURFACE}; border:1px solid {C_BORDER}; border-radius:8px; }}
QLabel {{ color:{C_TEXT}; background:transparent; }}
QGroupBox {{ background:{C_SURFACE}; border:1px solid {C_GROUPB}; border-radius:8px;
    margin-top:10px; padding:12px 10px 8px; font-weight:600; }}
QGroupBox::title {{ subcontrol-origin:margin; left:10px; padding:0 5px;
    background:{C_SURFACE}; color:{C_TEXT}; }}

QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background:{C_SURFACE}; border:1px solid {C_BORDER}; border-radius:6px;
    padding:5px 8px; color:{C_TEXT}; selection-background-color:{C_SEL}; selection-color:{C_TEXT}; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border:1px solid {C_ACCENT}; }}
QLineEdit:disabled, QTextEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
    background:{C_INPUT_DIS}; color:{C_MUTED}; }}
QComboBox::drop-down {{ border:none; width:20px; }}
QComboBox QAbstractItemView {{ background:{C_SURFACE}; border:1px solid {C_BORDER};
    selection-background-color:{C_ROW_SEL}; selection-color:{C_TEXT}; outline:none; }}
QTextEdit#console {{ background:{C_HDR}; border:1px solid {C_DIVIDER};
    font-family:'Consolas',monospace; font-size:11px; color:{C_TEXT}; }}

QPushButton {{ background:{C_SURFACE}; color:{C_TEXT}; border:1px solid {C_BORDER};
    border-radius:6px; padding:6px 14px; font-weight:600; }}
QPushButton:hover {{ background:{C_INPUT_DIS}; }}
QPushButton:disabled {{ color:{C_TERT}; background:{C_INPUT_DIS}; border-color:{C_DIVIDER}; }}
QPushButton#primary {{ background:{C_ACCENT}; color:#ffffff; border-color:{C_ACCENT}; }}
QPushButton#primary:hover {{ background:{C_ACC_HOVER}; border-color:{C_ACC_HOVER}; }}
QPushButton#primary:pressed {{ background:{C_ACC_PRESS}; }}
QPushButton#primary:disabled {{ background:{C_ACC_DIS}; color:#ffffff; border-color:{C_ACC_DIS}; }}
QPushButton#secondary {{ background:{C_SURFACE}; color:{C_TEXT}; border:1px solid {C_BORDER}; }}
QPushButton#secondary:hover {{ background:{C_INPUT_DIS}; }}
QPushButton#danger {{ background:{C_SURFACE}; color:{C_RED}; border:1px solid {C_RED}; }}
QPushButton#danger:hover {{ background:{C_RED_HOVER}; }}
QPushButton#danger:disabled {{ color:{C_TERT}; border-color:{C_DIVIDER}; background:{C_INPUT_DIS}; }}
QPushButton#navBtn {{ padding:0; font-weight:700; }}

QTableWidget {{ background:{C_SURFACE}; alternate-background-color:{C_ROW_ALT};
    border:1px solid {C_BORDER}; border-radius:8px; gridline-color:{C_GRID}; outline:none; }}
QTableWidget::item {{ padding:4px 6px; color:{C_TEXT}; }}
QTableWidget::item:selected {{ background:{C_ROW_SEL}; color:{C_TEXT}; }}
QHeaderView::section {{ background:{C_HDR}; color:{C_MUTED}; border:none;
    border-bottom:1px solid {C_DIVIDER}; padding:7px 6px; font-weight:600; }}
QTableCornerButton::section {{ background:{C_HDR}; border:none; }}

QListWidget {{ background:{C_SURFACE}; border:1px solid {C_BORDER}; border-radius:6px;
    outline:none; }}
QListWidget::item {{ color:{C_TEXT}; padding:2px; }}
QListWidget::item:selected {{ background:{C_ROW_SEL}; color:{C_TEXT}; border:1px solid {C_ACCENT}; }}

QProgressBar {{ background:{C_INPUT_DIS}; border:1px solid {C_BORDER}; border-radius:8px;
    text-align:center; color:{C_TEXT}; min-height:18px; }}
QProgressBar::chunk {{ background:{C_ACCENT}; border-radius:7px; }}

QScrollArea {{ border:none; background:transparent; }}
QScrollBar:vertical {{ background:transparent; width:12px; margin:0; }}
QScrollBar::handle:vertical {{ background:{C_BORDER}; border-radius:6px; min-height:28px; }}
QScrollBar::handle:vertical:hover {{ background:{C_TERT}; }}
QScrollBar:horizontal {{ background:transparent; height:12px; }}
QScrollBar::handle:horizontal {{ background:{C_BORDER}; border-radius:6px; min-width:28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; width:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}

QSplitter::handle {{ background:{C_DIVIDER}; }}
QSplitter::handle:horizontal {{ width:6px; }}
QSplitter::handle:hover {{ background:{C_ACC_DIS}; }}

QCheckBox {{ color:{C_TEXT}; spacing:6px; }}
QCheckBox::indicator {{ width:16px; height:16px; border:1px solid {C_BORDER};
    border-radius:4px; background:{C_SURFACE}; }}
QCheckBox::indicator:checked {{ background:{C_ACCENT}; border-color:{C_ACCENT}; }}
QCheckBox::indicator:hover {{ border-color:{C_ACCENT}; }}

QStatusBar {{ background:{C_SURFACE}; color:{C_MUTED}; border-top:1px solid {C_DIVIDER}; }}
QStatusBar::item {{ border:none; }}

QLabel#emptyState {{ color:{C_TERT}; font-size:14px; }}
"""
