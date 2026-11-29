"""窗边卡片：一张水彩窗景 + 手写版式合成，输出圆角卡片 PNG 与透视预览。

用法：
  python make_window_card.py --photo raw/rain.png --title 窗边 \
      --caption "雨把屋檐擦得很亮，整条巷子都安静下来。" --slug "RAIN · 4:10 PM" \
      --out 窗边-雨.png
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_BD = r"C:\Windows\Fonts\msyhbd.ttc"

PAPER = (254, 251, 242)
INK = (69, 53, 40)
INK_SOFT = (120, 104, 86)

W, H = 1152, 876
PAD = 46


def spaced_text(d, xy, text, font, fill, spacing=6):
    """逐字画，模拟 letter-spacing。"""
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + spacing
    return x


def fit_photo(path, size):
    """等比铺满目标框，居中裁切。"""
    tw, th = size
    im = Image.open(path).convert("RGB")
    k = max(tw / im.width, th / im.height)
    im = im.resize((max(tw, round(im.width * k)), max(th, round(im.height * k))), Image.LANCZOS)
    left = (im.width - tw) // 2
    top = (im.height - th) // 2
    return im.crop((left, top, left + tw, top + th))


def make(photo_path, title, caption, slug, out):
    # 纸面 + 极轻颗粒
    card = Image.new("RGBA", (W, H), PAPER + (255,))
    noise = np.random.normal(0, 2.2, (H, W, 1)).repeat(3, axis=2)
    arr = np.clip(np.asarray(card.convert("RGB"), dtype=np.float32) + noise, 0, 255)
    card = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(card)

    # 顶部标题
    f_title = ImageFont.truetype(FONT_BD, 32)
    d.text((PAD, 62), title, font=f_title, fill=INK)

    # 关闭按钮
    bx0, by0, bs = W - PAD - 56, 60, 56
    d.rounded_rectangle([bx0, by0, bx0 + bs, by0 + bs], radius=10, outline=INK, width=3)
    m = 17
    d.line([bx0 + m, by0 + m, bx0 + bs - m, by0 + bs - m], fill=INK, width=3)
    d.line([bx0 + bs - m, by0 + m, bx0 + m, by0 + bs - m], fill=INK, width=3)

    # 虚线分隔
    dy = 158
    x = PAD - 8
    while x < W - PAD + 8:
        d.line([x, dy, min(x + 13, W - PAD + 8), dy], fill=INK, width=2)
        x += 26

    # 画面框
    px0, py0 = PAD - 4, 196
    px1, py1 = W - PAD + 4, 664
    r = 16
    photo = fit_photo(photo_path, (px1 - px0 - 16, py1 - py0 - 16))
    mask = Image.new("L", photo.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, photo.width - 1, photo.height - 1], radius=r - 4, fill=255)
    card.paste(photo, (px0 + 8, py0 + 8), mask)

    # 窗格：十字线压在画面上
    lw = 8
    cx = (px0 + px1) // 2
    cy = (py0 + py1) // 2
    d.rectangle([cx - 4, py0, cx + 3, py1], fill=INK)
    d.rectangle([px0, cy - 4, px1, cy + 3], fill=INK)

    # 外框
    d.rounded_rectangle([px0, py0, px1, py1], radius=r, outline=INK, width=lw)

    # 文案
    f_body = ImageFont.truetype(FONT, 27)
    d.text((PAD + 2, 692), caption, font=f_body, fill=INK)

    # 右下角小字
    f_slug = ImageFont.truetype(FONT, 21)
    spaced_text(d, (PAD + 2, 800), slug, f_slug, INK_SOFT, spacing=6)

    # 圆角裁切
    rounded = Image.new("L", (W, H), 0)
    ImageDraw.Draw(rounded).rounded_rectangle([0, 0, W - 1, H - 1], radius=18, fill=255)
    card.putalpha(rounded)
    card.save(out, optimize=True)
    print("card", out, card.size)
    return card


def preview(card, path, bg=(232, 226, 210)):
    """带投影的斜置预览。"""
    cw = 760
    ch = int(H * cw / W)
    small = card.resize((cw, ch), Image.LANCZOS)
    ang = -2.2
    rot = small.rotate(ang, expand=True, resample=Image.BICUBIC)
    a = rot.split()[3]
    canvas = Image.new("RGB", (rot.width + 90, rot.height + 90), bg)
    shadow = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    shadow.paste((80, 62, 44, 120), (0, 0), a.point(lambda v: int(v * 0.5)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas.paste(shadow, (57, 63), shadow)
    canvas.paste(rot, (45, 45), a)
    canvas.save(path, quality=94)
    print("preview", path, canvas.size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photo", required=True)
    ap.add_argument("--title", default="窗边")
    ap.add_argument("--caption", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", default="")
    a = ap.parse_args()
    card = make(a.photo, a.title, a.caption, a.slug, a.out)
    if a.preview:
        preview(card, a.preview)


if __name__ == "__main__":
    main()
