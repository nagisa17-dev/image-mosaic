# PIL 이미지와 QImage 사이의 stride 안전 변환
import numpy as np
from PIL import Image
from PySide6.QtGui import QImage


def pil_to_qimage(im: Image.Image) -> QImage:
    im = im.convert("RGBA")
    b = im.tobytes()
    return QImage(b, im.width, im.height, im.width * 4, QImage.Format.Format_RGBA8888).copy()


def qimage_to_pil(q: QImage) -> Image.Image:
    q = q.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine())
    a = a[:, : q.width() * 4].reshape(q.height(), q.width(), 4).copy()
    return Image.fromarray(a, "RGBA")
