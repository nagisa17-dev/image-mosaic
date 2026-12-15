# image-mosaic

[한국어](#한국어) | [English](#english)

![Screenshot](docs/screenshot.png)

---

## 한국어

이미지의 원하는 부분을 모자이크, 블러, 단색으로 가리는 Windows용 데스크톱 프로그램입니다.
가릴 위치를 템플릿으로 저장해 여러 이미지에 한 번에 적용할 수 있습니다. 화면 언어는 오른쪽 위에서 한국어와 English 중에 고릅니다.

![실행 화면 (한국어)](docs/screenshot_ko.png)

### 주요 기능

- 채우기 5종: 흰색, 검정, 지정 색상, 모자이크, 블러
- 영역 3종: 사각형, 타원, 다각형. 지우기로 영역 일부를 뺄 수 있고, 다른 도구를 쓰는 중에도 우클릭 드래그로 바로 지웁니다.
- 색상만 변경: 영역 안에서 스포이트로 고른 색과 비슷한 픽셀만 바꿉니다.
- 템플릿: 영역을 픽셀 또는 비율 좌표로 저장해 다른 이미지에 적용합니다.
- 일괄 저장, 클립보드 붙여넣기와 복사, 드래그 앤 드롭, 원본 비교, 실행취소
- 원본 보호: 결과는 항상 새 파일로 저장하며 원본을 덮어쓰지 않습니다.
- 화면 언어 전환 (한국어 / English). 작업 중에도 바로 바뀌며 고른 언어는 저장됩니다.

지원 형식은 PNG, JPG, BMP, WebP입니다. 움직이는 이미지는 첫 장면만 처리합니다.

### 예시: 이름표의 전화번호와 주소 가리기

예제 이미지 `docs/sample.webp`의 이름표에서 전화번호와 주소 부분에 사각형 영역 두 개를 그리고 채우기만 바꾼 결과입니다.

![이름표 가리기 예시](docs/example_tag.png)

| 채우기 | 결과 | 언제 쓰나 |
|---|---|---|
| 모자이크 | 글자가 큰 칸으로 뭉개집니다. 블록 크기로 정도를 조절합니다. | 가렸다는 표시가 자연스러워야 할 때 |
| 블러 | 글자가 흐려집니다. 블러 강도로 조절합니다. | 사진 분위기를 해치지 않을 때 |
| 검정 (또는 흰색) | 완전히 덮습니다. | 전화번호, 주소처럼 복원되면 안 되는 정보 |

직접 해 보기.
1. `docs/sample.webp`를 창에 끌어다 놓습니다.
2. `사각형 (R)`로 전화번호와 주소를 각각 드래그합니다.
3. 오른쪽 `채우기`에서 모자이크, 블러, 검정을 바꿔 가며 확인합니다.
4. 같은 위치를 다른 사진에도 쓰려면 `현재 영역을 템플릿으로 저장`을 누릅니다.

### 개인정보를 가릴 때 주의

- **모자이크와 블러는 완전한 삭제가 아닙니다.** 글자나 번호는 복원될 수 있으므로 주민번호, 계좌번호, 주소 등은 검정이나 흰색으로 덮으세요. 이때 "색상만 변경"은 끄세요. 글자색만 바꾸면 글자 윤곽이 남습니다.
- 저장한 결과에는 EXIF 촬영 정보(위치 포함)가 남지 않습니다. 색상 프로파일(ICC)은 유지됩니다.
- 이미지를 외부로 전송하지 않습니다. 다만 `logs/`에는 파일 경로가 남으므로 로그를 공유하기 전에 확인하세요.

### 실행

Python 3.11 이상이 필요합니다. Windows 11과 Python 3.14에서 확인했습니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

### 사용법

1. 이미지를 창에 끌어다 놓거나 `Ctrl+O`로 추가합니다.
2. 도구를 골라 가릴 부분을 드래그합니다. 다각형은 꼭짓점을 차례로 클릭하고 `Enter`로 완성합니다.
3. 오른쪽에서 채우기 방식과 강도를 정합니다.
4. 같은 위치를 여러 장에 쓰려면 템플릿으로 저장한 뒤 적용합니다.
5. 저장합니다. 기본 파일명은 `원본이름_mosaic`입니다.

| 키 | 동작 |
|---|---|
| `V` / `R` / `O` / `P` / `E` | 선택 / 사각형 / 타원 / 다각형 / 지우기 |
| 우클릭 드래그 | 드래그한 부분을 영역에서 빼기 (모든 도구) |
| `I` / `T` | 스포이트 채우기색 / 스포이트 대상색 |
| `B` (누르는 동안) | 원본 보기 |
| `Delete` / `Esc` | 선택 영역 삭제 / 작업 취소 |
| 휠 / 가운데 버튼 드래그 | 확대, 축소 / 화면 이동 |
| `Page Up` / `Page Down` | 이전 / 다음 이미지 |
| `Ctrl+Z` / `Ctrl+Y` | 실행취소 / 다시실행 |
| `Ctrl+V` / `Ctrl+C` | 이미지 붙여넣기 / 결과 복사 |
| `Ctrl+0` / `Ctrl+1` | 화면맞춤 / 100% |
| `Ctrl+S` / `Ctrl+Shift+S` | 현재 저장 / 전체 저장 |

### 개발

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

`build.bat`을 실행하면 테스트 후 `dist\image-mosaic_<버전>.exe`를 만듭니다.

- `app/core`: 이미지 처리와 저장. Qt에 의존하지 않습니다.
- `app/gui`: PySide6 화면
- `app/i18n.py`: 화면 문구 (한국어 / English). 문구를 추가할 때는 두 언어 모두 넣습니다.
- `tests`: 자동 테스트

### 라이선스

소스 코드는 [MIT](LICENSE)입니다.
EXE에는 PySide6와 Qt(LGPLv3) 등 별도 라이선스의 라이브러리가 포함되므로, EXE를 배포할 때는 해당 라이선스 고지도 함께 제공해야 합니다.
예제 이미지 `docs/sample.webp`는 이 저장소의 시연용으로 AI가 생성한 그림이며, 이름표의 이름, 전화번호, 주소는 실제 정보가 아닙니다.

---

## English

A Windows desktop app for hiding parts of an image with mosaic, blur or a solid color.
Save the areas as a template and apply them to many images at once. Switch the interface between Korean and English from the top-right corner.

### Features

- Five fills: white, black, custom color, mosaic and blur.
- Three shapes: rectangle, ellipse and polygon. Use Erase to cut part of an area out, or right-drag while any other tool is active.
- Change matching color only: within an area, replace only pixels close to a color you pick with the eyedropper.
- Templates: save areas in pixel or ratio coordinates and apply them to other images.
- Batch saving, clipboard paste and copy, drag and drop, before/after view, undo.
- Originals are safe: results are always saved as new files.
- Korean / English interface. It switches instantly, even mid-task, and your choice is remembered.

Supported formats: PNG, JPG, BMP, WebP. Only the first frame of animated images is processed.

### Example: hiding the phone number and address on a name tag

Two rectangles drawn over the phone number and the address on the tag in `docs/sample.webp`, with only the fill changed.

![Name tag example](docs/example_tag.png)

| Fill | Result | When to use |
|---|---|---|
| Mosaic | The text turns into large blocks. Tune it with the block size. | When the redaction should look natural |
| Blur | The text is blurred. Tune it with the blur strength. | When you want to keep the look of the photo |
| Black (or white) | Covers it completely. | Phone numbers, addresses and anything that must not be recovered |

Try it yourself.
1. Drop `docs/sample.webp` onto the window.
2. Use `Rectangle (R)` to drag over the phone number and the address.
3. Switch the `Fill` on the right between Mosaic, Blur and Black.
4. To reuse the same areas on other photos, click `Save current areas as a template`.

### When hiding personal information

- **Mosaic and blur are not true deletion.** Text and numbers can sometimes be recovered. Cover ID numbers, account numbers and addresses with black or white, and turn off "Change matching color only". Recoloring only the text leaves its outline visible.
- Saved results contain no EXIF data (including location). The color profile (ICC) is kept.
- Images are never sent anywhere. File paths are written to `logs/`, so check the log before sharing it.

### Getting started

Requires Python 3.11 or later. Tested on Windows 11 with Python 3.14.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

### How to use

1. Drop images onto the window or add them with `Ctrl+O`.
2. Pick a tool and drag over the part to hide. For a polygon, click each corner and press `Enter` to finish.
3. Choose the fill and its strength on the right.
4. To use the same areas on several images, save them as a template and apply it.
5. Save. The default file name is `<image name>_mosaic`.

| Key | Action |
|---|---|
| `V` / `R` / `O` / `P` / `E` | Select / Rectangle / Ellipse / Polygon / Erase |
| Right-drag | Cut the dragged part out of areas (any tool) |
| `I` / `T` | Pick fill color / Pick target color |
| `B` (hold) | Show original |
| `Delete` / `Esc` | Delete selected area / Cancel |
| Wheel / middle-button drag | Zoom / Pan |
| `Page Up` / `Page Down` | Previous / next image |
| `Ctrl+Z` / `Ctrl+Y` | Undo / Redo |
| `Ctrl+V` / `Ctrl+C` | Paste image / Copy result |
| `Ctrl+0` / `Ctrl+1` | Fit / 100% |
| `Ctrl+S` / `Ctrl+Shift+S` | Save current / Save all |

### Development

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Run `build.bat` to run the tests and build `dist\image-mosaic_<version>.exe`.

- `app/core`: image processing and saving. No Qt dependency.
- `app/gui`: PySide6 interface
- `app/i18n.py`: interface text (Korean / English). Add every new string in both languages.
- `tests`: automated tests

### License

The source code is [MIT](LICENSE).
The EXE bundles libraries under their own licenses, such as PySide6 and Qt (LGPLv3). Include their license notices when you distribute the EXE.
The sample image `docs/sample.webp` is AI-generated for demonstrating this repository. The name, phone number and address on the tag are not real.
