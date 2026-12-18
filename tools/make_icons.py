#!/usr/bin/env python3
"""서리놀이터 정산서 앱 아이콘 생성 (v14 — A안: 에메랄드 + 24K 골드 왕관 영수증).

원본 1024x1024 이미지(풀블리드 정사각형)에서 다음을 만든다.
  · icon-512.png / icon-192.png / icon-180.png — 풀블리드 정사각형 그대로 축소
    (둥근 모서리를 굽지 않는다 — iOS/Android 홈 화면이 알아서 마스킹한다)
  · icon-512-maskable.png — 배경은 풀블리드 그대로 두고, 상하좌우 가장자리를
    거울 반사(reflect)로 이어 붙여 원본을 약 89% 로 살짝 줄인다.
    그래야 마스커블 안전원(지름 80% 원) 안에 왕관·영수증이 모두 들어온다.

사용:
  python3 tools/make_icons.py                       # 기본 원본 경로 자동 찾기
  python3 tools/make_icons.py path/to/source.png    # 원본 직접 지정
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULTS = [
    os.path.join(ROOT, "..", "..", "attachments", "2026-12-18", "seori_icon_a.png"),
    os.path.join(ROOT, "..", "..", "downloads", "seori_icon_a.png"),
]
MASKABLE_PAD = 64          # 1024 원본 기준 상하좌우 거울 여백 (px) → 본그림 89%


def find_src():
    if len(sys.argv) > 1:
        return sys.argv[1]
    for p in DEFAULTS:
        if os.path.exists(p):
            return p
    raise SystemExit("원본 이미지를 찾지 못했습니다. 경로를 인자로 넘겨 주세요.")


def resize_sharp(img, size, sharpen=False):
    im = img.resize((size, size), Image.LANCZOS)
    if sharpen:
        im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=45, threshold=2))
    return im


def maskable(src, size=512, pad=MASKABLE_PAD):
    a = np.array(src)
    p = np.pad(a, ((pad, pad), (pad, pad), (0, 0)), mode="reflect")
    return Image.fromarray(p).resize((size, size), Image.LANCZOS)


def main():
    src_path = find_src()
    src = Image.open(src_path).convert("RGB")
    if src.size[0] != src.size[1]:
        raise SystemExit("정사각형 원본이 필요합니다: %s" % (src.size,))
    print("source", src_path, src.size)

    out = os.path.join(ROOT, "icon-512.png")
    resize_sharp(src, 512).save(out, optimize=True)
    print("wrote", out, (512, 512))

    out = os.path.join(ROOT, "icon-192.png")
    resize_sharp(src, 192, sharpen=True).save(out, optimize=True)
    print("wrote", out, (192, 192))

    out = os.path.join(ROOT, "icon-180.png")
    resize_sharp(src, 180, sharpen=True).save(out, optimize=True)
    print("wrote", out, (180, 180))

    out = os.path.join(ROOT, "icon-512-maskable.png")
    maskable(src, 512).save(out, optimize=True)
    print("wrote", out, (512, 512))


if __name__ == "__main__":
    main()
