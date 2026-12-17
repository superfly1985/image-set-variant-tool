# -*- coding: utf-8 -*-
"""生成 app.ico：蓝青渐变圆角底 + 叠放照片卡片 + 星芒。"""
from pathlib import Path
from PIL import Image, ImageDraw

S = 1024
OUT = Path(__file__).resolve().parent / "app.ico"


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def rounded_layer(box, radius, fill=None, outline=None, width=1):
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)
    return layer


def main():
    # 背景渐变
    grad = Image.new("RGB", (S, S))
    gd = ImageDraw.Draw(grad)
    top, bottom = (37, 99, 235), (6, 182, 212)
    for y in range(S):
        gd.line([(0, y), (S, y)], fill=lerp(top, bottom, y / (S - 1)))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((32, 32, S - 32, S - 32), radius=230, fill=255)
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    canvas.paste(grad, (0, 0), mask)

    # 后面两张卡片（倾斜叠放）
    back1 = rounded_layer((300, 210, 800, 800), 46, fill=(219, 234, 254, 235), outline=(191, 219, 254, 255), width=10)
    canvas.alpha_composite(back1.rotate(14, resample=Image.Resampling.BICUBIC, center=(S // 2, S // 2)))
    back2 = rounded_layer((230, 240, 730, 830), 46, fill=(239, 246, 255, 245), outline=(147, 197, 253, 255), width=10)
    canvas.alpha_composite(back2.rotate(-11, resample=Image.Resampling.BICUBIC, center=(S // 2, S // 2)))

    # 前面卡片
    front = rounded_layer((250, 270, 790, 830), 50, fill=(255, 255, 255, 255), outline=(96, 165, 250, 255), width=12)
    canvas.alpha_composite(front)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((310, 345, 730, 720), radius=30, fill=(224, 242, 254, 255))
    d.ellipse((600, 405, 675, 480), fill=(250, 204, 21, 255))
    d.polygon([(320, 715), (465, 505), (600, 715)], fill=(96, 165, 250, 255))
    d.polygon([(470, 715), (600, 565), (700, 715)], fill=(37, 99, 235, 255))
    d.rounded_rectangle((330, 760, 580, 785), radius=12, fill=(191, 219, 254, 255))

    # 右上星芒
    cx, cy, r_out, r_in = 790, 230, 108, 30
    import math
    pts = []
    for i in range(8):
        ang = math.radians(45 * i - 90)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=(254, 240, 138, 255))
    d.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), fill=(255, 255, 255, 255))

    icon = canvas.resize((256, 256), Image.Resampling.LANCZOS)
    icon.save(OUT, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("saved", OUT)


if __name__ == "__main__":
    main()
