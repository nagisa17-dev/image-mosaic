# PIL <-> QImage 변환 왕복 테스트 (폭이 4의 배수가 아닌 경우 포함)
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

from app.gui.qt_convert import pil_to_qimage, qimage_to_pil  # noqa: E402


@pytest.mark.parametrize("w", [3, 5, 1001])
@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
def test_roundtrip(w, mode):
    rng = np.random.default_rng(w)
    ch = 3 if mode == "RGB" else 4
    arr = rng.integers(0, 256, (7, w, ch), dtype=np.uint8)
    im = Image.fromarray(arr, mode)
    back = qimage_to_pil(pil_to_qimage(im))
    expected = np.array(im.convert("RGBA"))
    assert np.array_equal(np.array(back), expected)
