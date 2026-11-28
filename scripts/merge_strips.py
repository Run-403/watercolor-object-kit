"""把多条帧带合并成一条等宽等高的序列帧带。

用途：一次出 6 帧时单帧分辨率偏低（人物只占画布 5–6 成高），改为两条 3 帧分别生成，
再用本脚本合并 —— 单帧可回到 800–900px 高，同时保留生成时留出的上边距。

合并时按帧内容归一：按 body 高度取中位数统一缩放，脚底对齐同一基线。
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice_strip import hex_to_rgb, keep_largest, key_out, trim  # noqa: E402


def load_frames(path, n, key, tol, despill):
    im = Image.open(path).convert("RGBA")
    if key:
        im = key_out(im, hex_to_rgb(key), tol, despill)
    cw = im.width // n
    out = []
    for i in range(n):
        right = (i + 1) * cw if i < n - 1 else im.width
        cell = im.crop((i * cw, 0, right, im.height))
        if key:
            box = cell.getbbox()
            if box is not None:
                cell = cell.crop(box)
            cell = keep_largest(cell)
        out.append(trim(cell))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strips", nargs="+", required=True, help="按播放顺序给出帧带路径")
    ap.add_argument("--n", required=True, help='每条帧带的帧数，逗号分隔，如 "3,3"')
    ap.add_argument("--action", required=True)
    ap.add_argument("--out", default=".")
    ap.add_argument("--edge", type=int, default=900, help="合并后单帧高度上限")
    ap.add_argument("--fps", type=float, default=0.14)
    ap.add_argument("--key", default="", help="纯色背景 HEX，如 00B140")
    ap.add_argument("--tol", type=float, default=60.0)
    ap.add_argument("--no-despill", action="store_true")
    a = ap.parse_args()

    if len(a.strips) != len(str(a.n).split(",")):
        raise SystemExit("--strips 个数必须与 --n 的帧数组一致")

    frames = []
    for path, n in zip(a.strips, [int(x) for x in str(a.n).split(",")]):
        frames += load_frames(path, n, a.key, a.tol, not a.no_despill)

    heights = np.array([f.height for f in frames], dtype=np.float32)
    target = int(np.median(heights))
    if target > a.edge:
        target = a.edge
    rescaled = []
    for f in frames:
        if f.height == target:
            rescaled.append(f)
        else:
            k = target / f.height
            rescaled.append(f.resize((max(1, round(f.width * k)), target), Image.LANCZOS))

    cell_w = max(f.width for f in rescaled) + 12
    fdir = os.path.join(a.out, "assets", "frames", a.action)
    sdir = os.path.join(a.out, "assets", "sheets")
    os.makedirs(fdir, exist_ok=True)
    os.makedirs(sdir, exist_ok=True)

    sheet = Image.new("RGBA", (cell_w * len(rescaled), target), (0, 0, 0, 0))
    for i, f in enumerate(rescaled):
        sheet.alpha_composite(f, (i * cell_w + (cell_w - f.width) // 2, target - f.height))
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
        "n": len(rescaled), "cell": [cell_w, target], "fps": a.fps,
        "file": f"sheets/{a.action}.png", "keyed": bool(a.key), "merged": len(a.strips),
    }
    with open(man_path, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2)
    print(f"{a.action}: {len(rescaled)} 帧合并, cell {cell_w}x{target} -> {sheet_path}")


if __name__ == "__main__":
    main()
