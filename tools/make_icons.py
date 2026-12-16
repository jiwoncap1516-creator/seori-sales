#!/usr/bin/env python3
"""서리놀이터 정산서 앱 아이콘 생성 (192/512/180 + maskable 512).

디자인: 초록 둥근 사각형 위에 흰 영수증(아래 톱니) + 초록 줄, 코랄 동그라미 도장.
"""
from PIL import Image, ImageDraw

S = 512
SS = 4                      # 4배로 그린 뒤 줄여서 가장자리를 부드럽게
GREEN = (35, 128, 89)
GREEN_D = (15, 75, 52)
PAPER = (255, 253, 246)
CORAL = (207, 83, 48)


def gradient_square(size, radius):
    """위에서 아래로 GREEN -> GREEN_D 로 가는 둥근 사각형."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = Image.new("RGBA", (size, size))
    px = grad.load()
    for y in range(size):
        t = y / max(1, size - 1)
        c = tuple(int(GREEN[i] + (GREEN_D[i] - GREEN[i]) * t) for i in range(3))
        for x in range(size):
            px[x, y] = c + (255,)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    img.paste(grad, (0, 0), mask)
    return img


def receipt(size, scale=1.0):
    """흰 영수증 모양 (아래는 톱니)."""
    w = int(size * 0.50 * scale)
    h = int(size * 0.58 * scale)
    x0 = (size - w) // 2
    y0 = (size - h) // 2
    teeth = 6
    th = int(h * 0.055)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    top_r = int(w * 0.12)
    body = [x0, y0, x0 + w, y0 + h - th]
    d.rounded_rectangle(body, radius=top_r, fill=PAPER)
    # 아래 톱니
    step = w / teeth
    for i in range(teeth):
        ax = x0 + i * step
        bx = ax + step / 2
        cx = ax + step
        d.polygon([(ax, y0 + h - th - 1), (bx, y0 + h), (cx, y0 + h - th - 1)], fill=PAPER)
    # 줄
    line_h = max(2, int(h * 0.055))
    gap = int(h * 0.115)
    lx0 = x0 + int(w * 0.16)
    lx1 = x0 + w - int(w * 0.16)
    ly = y0 + int(h * 0.17)
    for i in range(3):
        ww = lx1 if i < 2 else lx0 + int((lx1 - lx0) * 0.6)
        d.rounded_rectangle([lx0, ly, ww, ly + line_h], radius=line_h // 2,
                            fill=(28, 107, 76) if i < 2 else (180, 122, 18))
        ly += gap
    # 코랄 도장
    cxb = x0 + w - int(w * 0.26)
    cyb = y0 + h - int(h * 0.27)
    r = int(w * 0.085)
    d.ellipse([cxb - r, cyb - r, cxb + r, cyb + r], fill=CORAL)
    return layer


def make(out, size, maskable=False, radius_ratio=0.22):
    big = S * SS
    r = 0 if maskable else int(big * radius_ratio)
    base = gradient_square(big, r) if not maskable else gradient_square(big, 0)
    base.alpha_composite(receipt(big, 1.0 if maskable else 1.0))
    img = base.resize((size, size), Image.LANCZOS)
    img.save(out)
    print("wrote", out, img.size)


if __name__ == "__main__":
    make("icon-512.png", 512)
    make("icon-512-maskable.png", 512, maskable=True)
    make("icon-192.png", 192)
    make("icon-180.png", 180)
