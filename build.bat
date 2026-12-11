@echo off
chcp 65001 > nul
REM Build image-mosaic EXE (onefile, windowed). ASCII only. goto/label flow, single pause at :END.
REM Uses the current python (no new venv). dist is NOT deleted: settings.json/templates.json live next to the EXE.

setlocal
cd /d "%~dp0"

echo [1/5] Installing dependencies ...
python -m pip install -r requirements-dev.txt
if errorlevel 1 goto :PIPFAIL

echo [2/5] Running tests ...
python -m pytest -q
if errorlevel 1 goto :TESTFAIL

echo [3/5] Verifying icon ...
if not exist "assets\icon.ico" goto :NOICO

echo [4/5] Running PyInstaller ...
if exist build rmdir /s /q build
python -m PyInstaller --clean --noconfirm image-mosaic.spec
if errorlevel 1 goto :BUILDFAIL

echo [5/5] Post-build ...
python tools\postbuild.py
if errorlevel 1 goto :POSTFAIL

echo.
echo === SUCCESS ===
goto :END

:PIPFAIL
echo [ERROR] pip install failed.
goto :END

:TESTFAIL
echo [ERROR] Tests failed. Build aborted.
goto :END

:NOICO
echo [ERROR] assets\icon.ico not found. Run: python assets\make_icon.py
goto :END

:BUILDFAIL
echo [ERROR] PyInstaller failed. See logs above.
goto :END

:POSTFAIL
echo [ERROR] Post-build failed (EXE missing?).
goto :END

:END
pause
endlocal
