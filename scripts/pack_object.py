"""单件水彩素材后处理：alpha 裁边 -> 补留白 -> 压最长边 ->（可选）压白底。

--src 可以是目录（批量处理其中所有 png），也可以是单个 png 文件。
"""
import argparse
import os

import numpy as np
from PIL import Image

try:
    from scipy import ndimage as ndi
except Exception:
    ndi = None


def drop_specks(im, keep_ratio=0.02):
    if ndi is None:
        return im
    arr = np.array(im)
    mask = arr[:, :, 3] > 40
    if not mask.any():
        return im
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    if n <= 1:
        return im
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    keep = np.zeros(n + 1, dtype=bool)
    for i, s in enumerate(sizes, start=1):
        keep[i] = s >= sizes.max() * keep_ratio
    arr[:, :, 3] = np.where(keep[lab], arr[:, :, 3], 0)
    return Image.fromarray(arr, "RGBA")


def crop_alpha(im, pad=4):
    a = np.array(im)[:, :, 3]
    ys, xs = np.nonzero(a > 8)
    if len(ys) == 0:
        return im
    box = (max(0, xs.min() - pad), max(0, ys.min() - pad),
           min(im.width, xs.max() + 1 + pad), min(im.height, ys.max() + 1 + pad))
    return im.crop(box)


def add_margin(im, margin):
    m = int(max(im.size) * margin)
    canvas = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m), (0, 0, 0, 0))
    canvas.alpha_composite(im, (m, m))
    return canvas


def fit_edge(im, edge):
    if max(im.size) <= edge:
        return im
    k = edge / max(im.size)
    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)


def on_white(im):
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bg.paste(im, mask=im.split()[3])
    return bg


def collect(a_src):
    """返回 [(目录, 文件名)]，支持目录与单文件两种入参。"""
    if os.path.isdir(a_src):
        return [(a_src, n) for n in sorted(os.listdir(a_src)) if n.lower().endswith(".png")]
    if os.path.isfile(a_src):
        return [(os.path.dirname(os.path.abspath(a_src)), os.path.basename(a_src))]
    raise SystemExit(f"--src 不存在：{a_src}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="png 文件或包含 png 的目录")
    ap.add_argument("--dst", required=True)
    ap.add_argument("--white-dst", default="")
    ap.add_argument("--margin", type=float, default=0.12)
    ap.add_argument("--edge", type=int, default=1000)
    a = ap.parse_args()

    os.makedirs(a.dst, exist_ok=True)
    if a.white_dst:
        os.makedirs(a.white_dst, exist_ok=True)
    n = 0
    for folder, name in collect(a.src):
        if not name.lower().endswith(".png"):
            continue
        im = Image.open(os.path.join(folder, name)).convert("RGBA")
        im = drop_specks(im)
        im = crop_alpha(im)
        im = add_margin(im, a.margin)
        im = fit_edge(im, a.edge)
        stem = os.path.splitext(name)[0]
        im.save(os.path.join(a.dst, stem + ".png"), optimize=True)
        if a.white_dst:
            on_white(im).save(os.path.join(a.white_dst, stem + ".png"), optimize=True)
        print(f"{name} -> {im.size[0]}x{im.size[1]}")
        n += 1
    print(f"处理完成 {n} 件")


if __name__ == "__main__":
    main()
