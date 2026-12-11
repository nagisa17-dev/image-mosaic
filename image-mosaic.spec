# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec - onefile, windowed. EXE name = image-mosaic_<version>.
import os
import re

ICON_PATH = os.path.join(SPECPATH, "assets", "icon.ico")

# spec 안에서는 __file__ 사용 불가 -> SPECPATH 기준으로 버전 파일을 직접 읽는다.
with open(os.path.join(SPECPATH, "app", "_version.py"), encoding="utf-8") as _f:
    VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', _f.read()).group(1)

datas = [
    (ICON_PATH, "assets"),
]

# 앱은 QtCore/QtGui/QtWidgets 만 쓴다. 아래는 용량 절감용 제외 목록.
excludes = [
    # 미사용 GUI 툴킷
    "tkinter",
    # 테스트 도구는 배포본에 불필요
    "pytest",
    "_pytest",
    # 미사용 Qt 웹/QML/3D 모듈 (가장 큰 용량 차지)
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.Qt3DCore",
    # 미사용 Qt 멀티미디어/차트/PDF/SQL/테스트 모듈 (QtNetwork 는 안전 우선으로 제외하지 않음)
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtSql",
    "PySide6.QtTest",
    # 이 프로젝트가 쓰지 않는 대형 서드파티 (Pillow + numpy 만 사용)
    "cv2",
    "matplotlib",
    "scipy",
    "pandas",
    "selenium",
]

a = Analysis(
    [os.path.join(SPECPATH, "main.py")],
    pathex=[SPECPATH],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="image-mosaic_" + VERSION,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon=ICON_PATH,
)
