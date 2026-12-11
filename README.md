# image-mosaic

이미지의 원하는 부분을 모자이크, 블러, 단색으로 가리는 Windows용 데스크톱 프로그램입니다.
가릴 위치를 템플릿으로 저장해 여러 이미지에 한 번에 적용할 수 있습니다.

*A Windows desktop tool for hiding parts of images with mosaic, blur or solid fills, with reusable templates and batch export. The UI is in Korean.*

![실행 화면](docs/screenshot.png)

## 주요 기능

- 채우기 5종: 흰색, 검정, 지정 색상, 모자이크, 블러
- 영역 3종: 사각형, 타원, 다각형. 지우기로 영역 일부를 뺄 수 있습니다.
- 색상만 변경: 영역 안에서 스포이트로 고른 색과 비슷한 픽셀만 바꿉니다.
- 템플릿: 영역을 픽셀 또는 비율 좌표로 저장해 다른 이미지에 적용합니다.
- 일괄 저장, 클립보드 붙여넣기와 복사, 드래그 앤 드롭, 원본 비교, 실행취소
- 원본 보호: 결과는 항상 새 파일로 저장하며 원본을 덮어쓰지 않습니다.

지원 형식은 PNG, JPG, BMP, WebP입니다. 움직이는 이미지는 첫 장면만 처리합니다.

## 개인정보를 가릴 때 주의

- **모자이크와 블러는 완전한 삭제가 아닙니다.** 글자나 번호는 복원될 수 있으므로 주민번호, 계좌번호, 주소 등은 검정이나 흰색으로 덮으세요. 이때 "색상만 변경"은 끄세요.
- 저장한 결과에는 EXIF 촬영 정보(위치 포함)가 남지 않습니다. 색상 프로파일(ICC)은 유지됩니다.
- 이미지를 외부로 전송하지 않습니다. 다만 `logs/`에는 파일 경로가 남으므로 로그를 공유하기 전에 확인하세요.

## 실행

Python 3.11 이상이 필요합니다. Windows 11과 Python 3.14에서 확인했습니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

## 사용법

1. 이미지를 창에 끌어다 놓거나 `Ctrl+O`로 추가합니다.
2. 도구를 골라 가릴 부분을 드래그합니다. 다각형은 꼭짓점을 차례로 클릭하고 `Enter`로 완성합니다.
3. 오른쪽에서 채우기 방식과 강도를 정합니다.
4. 같은 위치를 여러 장에 쓰려면 템플릿으로 저장한 뒤 적용합니다.
5. 저장합니다. 기본 파일명은 `원본이름_mosaic`입니다.

| 키 | 동작 |
|---|---|
| `V` / `R` / `O` / `P` / `E` | 선택 / 사각형 / 타원 / 다각형 / 지우기 |
| `I` / `T` | 스포이트 채우기색 / 스포이트 대상색 |
| `B` (누르는 동안) | 원본 보기 |
| `Delete` / `Esc` | 선택 영역 삭제 / 작업 취소 |
| 휠 / 가운데 버튼 드래그 | 확대, 축소 / 화면 이동 |
| `Page Up` / `Page Down` | 이전 / 다음 이미지 |
| `Ctrl+Z` / `Ctrl+Y` | 실행취소 / 다시실행 |
| `Ctrl+V` / `Ctrl+C` | 이미지 붙여넣기 / 결과 복사 |
| `Ctrl+0` / `Ctrl+1` | 화면맞춤 / 100% |
| `Ctrl+S` / `Ctrl+Shift+S` | 현재 저장 / 전체 저장 |

## 개발

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

`build.bat`을 실행하면 테스트 후 `dist\image-mosaic_<버전>.exe`를 만듭니다.

- `app/core`: 이미지 처리와 저장. Qt에 의존하지 않습니다.
- `app/gui`: PySide6 화면
- `tests`: 자동 테스트

## 라이선스

소스 코드는 [MIT](LICENSE)입니다.
EXE에는 PySide6와 Qt(LGPLv3) 등 별도 라이선스의 라이브러리가 포함되므로, EXE를 배포할 때는 해당 라이선스 고지도 함께 제공해야 합니다.
