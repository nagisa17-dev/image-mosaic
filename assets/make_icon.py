# 앱 아이콘(모자이크 격자)을 Pillow 로 생성하는 스크립트
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
BG = (0, 95, 184, 255)  # #005fb8
# 4x4 블록 명도 (흰색 -> 연파랑 톤)
TONES = [
    [255, 215, 245, 190],
    [200, 250, 175, 235],
    [240, 185, 255, 210],
    [180, 230, 205, 250],
]


def render(size: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 5, fill=BG)
    margin = size * 0.16
    gap = size * 0.035
    n = 4
    cell = (size - 2 * margin - gap * (n - 1)) / n
    for r in range(n):
        for c in range(n):
            t = TONES[r][c]
            color = (t // 2 + 100, t // 2 + 120, 255 if t > 200 else 235, 255)
            if t >= 240:
                color = (255, 255, 255, 255)
            x0 = margin + c * (cell + gap)
            y0 = margin + r * (cell + gap)
            d.rectangle((x0, y0, x0 + cell, y0 + cell), fill=color)
    return img


if __name__ == "__main__":
    base = render()
    base.resize((256, 256), Image.LANCZOS).save(HERE / "icon_256.png")
    base.save(HERE / "icon.ico", format="ICO", sizes=SIZES)
