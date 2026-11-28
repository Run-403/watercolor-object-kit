"""把一条横向帧带切成等宽等高的一帧一文件，并生成等高 cell 帧带与 manifest 条目。

两种输入：
1) 已是透明底的 png 帧带 —— 直接切。
2) 纯色背景（推荐 #00B140 绿幕）的帧带 —— 加 --key 抠掉背景，输出透明底帧。

为什么需要绿幕：image_edit 没有 transparent 参数，白底帧带里的白色衣物与白纸无法分离；
用高饱和纯色背景后，主体轮廓是真实存在的，按颜色距离 + 连通域抠像才可靠。
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw

try:
    from scipy import ndimage as ndi
except Exception:
    ndi = None


def trim(im, pad=4):
    a = np.array(im)[:, :, 3]
    ys, xs = np.nonzero(a > 8)
    if len(ys) == 0:
        return im
    box = (max(0, xs.min() - pad), max(0, ys.min() - pad),
           min(im.width, xs.max() + 1 + pad), min(im.height, ys.max() + 1 + pad))
    return im.crop(box)


def hex_to_rgb(h):
    h = h.strip().lstrip("#")
    if len(h) != 6:
        raise SystemExit(f"--key 需要 6 位 HEX，收到：{h}")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.int16)


def connected_to_border(seed_mask):
    """seed_mask: 二值 ndarray(True=候选背景)。返回与画布边缘连通的候选。"""
    m = Image.fromarray((seed_mask * 255).astype(np.uint8), "L").copy()
    w, h = m.size
    seeds = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    seeds += [(x, 0) for x in range(0, w, max(1, w // 24))]
    seeds += [(x, h - 1) for x in range(0, w, max(1, w // 24))]
    seeds += [(0, y) for y in range(0, h, max(1, h // 12))]
    seeds += [(w - 1, y) for y in range(0, h, max(1, h // 12))]
    for s in seeds:
        if m.getpixel(s) == 255:
            ImageDraw.floodfill(m, s, 128)
    return np.array(m) == 128, (np.array(m) == 255)


def key_out(im, key, tol=60.0, despill=True, keep_inner=False):
    """按颜色距离抠背景。

    默认把所有接近背景色的像素都去掉（绿幕专用：水彩配色里没有高饱和绿，
    主体内部被围住的绿缝——比如两腿之间——也必须去掉）。
    keep_inner=True 时只删与画布边缘连通的部分，用于主体本身可能含背景色的情况。
    """
    arr = np.array(im)
    rgb = arr[:, :, :3].astype(np.float32)
    dist = np.sqrt(((rgb - key.astype(np.float32)) ** 2).sum(axis=2))

    far = tol * 1.7
    core = dist <= tol
    if keep_inner and core.any():
        bg, _ = connected_to_border(core)
    else:
        bg = core

    alpha = np.full(dist.shape, 255.0, dtype=np.float32)
    alpha[bg] = 0.0

    # 边缘过渡带：只在贴着背景的一圈做羽化，避免硬切
    band = (~bg) & (dist < far)
    if ndi is not None and band.any():
        near_bg = ndi.binary_dilation(bg, iterations=3)
        band &= near_bg
    ramp = np.clip((dist - tol) / max(far - tol, 1e-3), 0.0, 1.0) * 255.0
    alpha[band] = np.minimum(alpha[band], ramp[band])

    keep_alpha = arr[:, :, 3].astype(np.float32)
    alpha = np.minimum(alpha, keep_alpha)

    out = arr.copy()
    if despill:
        spill_ch = int(np.argmax(key))
        others = [i for i in range(3) if i != spill_ch]
        cap = out[:, :, others].max(axis=2)
        affected = dist < far
        out[:, :, spill_ch] = np.where(affected,
                                       np.minimum(out[:, :, spill_ch], cap),
                                       out[:, :, spill_ch])
    out[:, :, 3] = alpha.astype(np.uint8)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def keep_largest(im):
    """抠像后丢掉不连通的小碎片（邻帧越界脚掌、纸屑），只留主体。"""
    if ndi is None:
        return im
    arr = np.array(im)
    mask = arr[:, :, 3] > 8
    if not mask.any():
        return im
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    if n <= 1:
        return im
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    biggest = int(np.argmax(sizes)) + 1
    arr[:, :, 3] = np.where(lab == biggest, arr[:, :, 3], 0)
    return Image.fromarray(arr, "RGBA")


def auto_bounds(im, n):
    """按内容空隙切分：找 n-1 条最宽的空白竖缝，避免等分把人物切掉。"""
    a = np.array(im)[:, :, 3]
    occ = (a > 8).any(axis=0)
    if not occ.any():
        return [round(i * im.width / n) for i in range(n + 1)]

    gaps, in_gap, start = [], False, 0
    for x in range(occ.size):
        if not occ[x]:
            if not in_gap:
                start, in_gap = x, True
        elif in_gap:
            gaps.append((start, x - 1))
            in_gap = False
    if in_gap:
        gaps.append((start, occ.size - 1))

    first, last = int(np.argmax(occ)), int(occ.size - np.argmax(occ[::-1]) - 1)
    inner = [g for g in gaps if g[0] > first and g[1] < last]
    inner.sort(key=lambda g: g[1] - g[0], reverse=True)
    cuts = sorted((g[0] + g[1]) // 2 for g in inner[:n - 1])
    if len(cuts) < n - 1:
        return [round(i * im.width / n) for i in range(n + 1)]
    return [0] + cuts + [im.width]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strip", required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--action", required=True)
    ap.add_argument("--out", default=".")
    ap.add_argument("--edge", type=int, default=900)
    ap.add_argument("--fps", type=float, default=0.14)
    ap.add_argument("--key", default="", help="纯色背景 HEX，如 00B140；留空表示已是透明底")
    ap.add_argument("--tol", type=float, default=60.0, help="背景色距离容差")
    ap.add_argument("--no-despill", action="store_true", help="关闭去溢色")
    ap.add_argument("--keep-inner-key", action="store_true",
                    help="只删与边缘连通的背景色，保留主体内部同色像素（主体本身含背景色时用）")
    ap.add_argument("--auto", action="store_true",
                    help="按内容空隙切分而不是等分，帧距不匀时防止切到人物")
    a = ap.parse_args()

    strip = Image.open(a.strip).convert("RGBA")
    if a.key:
        strip = key_out(strip, hex_to_rgb(a.key), a.tol, despill=not a.no_despill,
                        keep_inner=a.keep_inner_key)

    bounds = auto_bounds(strip, a.n) if a.auto else [round(i * strip.width / a.n) for i in range(a.n + 1)]
    frames = []
    for i in range(a.n):
        cell = strip.crop((bounds[i], 0, bounds[i + 1], strip.height))
        if a.key:
            box = cell.getbbox()
            if box is not None:
                cell = cell.crop(box)
        frames.append(trim(cell))
    if a.key:
        frames = [keep_largest(f) for f in frames]
        frames = [trim(f) for f in frames]

    target_h = max(f.height for f in frames)
    if target_h > a.edge:
        k = a.edge / target_h
        target_h = a.edge
        frames = [f.resize((max(1, int(f.width * k)), target_h), Image.LANCZOS) for f in frames]

    cell_w = max(f.width for f in frames) + 12
    fdir = os.path.join(a.out, "assets", "frames", a.action)
    sdir = os.path.join(a.out, "assets", "sheets")
    os.makedirs(fdir, exist_ok=True)
    os.makedirs(sdir, exist_ok=True)

    sheet = Image.new("RGBA", (cell_w * a.n, target_h), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (i * cell_w + (cell_w - f.width) // 2, target_h - f.height))
        f.save(os.path.join(fdir, f"frame_{i + 1:02d}.png"), optimize=True)

    sheet_path = os.path.join(sdir, f"{a.action}.png")
    sheet.save(sheet_path, optimize=True)

    man_path = os.path.join(a.out, "manifest.json")
    man = {}
    if os.path.exists(man_path):
        with open(man_path, encoding="utf-8") as fh:
            man = json.load(fh)
    man.setdefault("style", "transparent-watercolor-stilllife")
    man.setdefault("actions", {})[a.action] = {
        "n": a.n, "cell": [cell_w, target_h], "fps": a.fps, "file": f"sheets/{a.action}.png",
        "keyed": bool(a.key),
    }
    with open(man_path, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2)

    print(f"{a.action}: {a.n} 帧, cell {cell_w}x{target_h} -> {sheet_path}")


if __name__ == "__main__":
    main()
