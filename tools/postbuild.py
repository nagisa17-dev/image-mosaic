# 빌드 후 EXE 존재 확인, 내장 아이콘 추출 검증, 탐색기 아이콘 캐시 무효화(rename trick)
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_version() -> str:
    text = (ROOT / "app" / "_version.py").read_text(encoding="utf-8")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    if not m:
        raise RuntimeError("app/_version.py 에서 __version__ 을 찾지 못했다")
    return m.group(1)


def extract_icon(exe: Path, out: Path) -> None:
    ps = (
        "Add-Type -AssemblyName System.Drawing; "
        f"[System.Drawing.Icon]::ExtractAssociatedIcon('{exe}').ToBitmap().Save('{out}')"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            check=True,
            timeout=60,
        )
        print(f"아이콘 검증 PNG: {out}")
    except (subprocess.SubprocessError, OSError) as e:
        print(f"[경고] 아이콘 추출 실패(무시): {e}")


def main() -> int:
    exe = ROOT / "dist" / f"image-mosaic_{read_version()}.exe"
    if not exe.exists():
        print(f"[오류] EXE 가 없다: {exe}")
        return 1

    extract_icon(exe, exe.parent / "_icon_check.png")

    tmp = exe.with_name("__tmp__.exe")
    exe.rename(tmp)
    tmp.rename(exe)

    print(f"EXE: {exe}")
    print(f"크기: {exe.stat().st_size / (1024 * 1024):.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
