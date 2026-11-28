"""把多条已切好的帧目录合并成一条 12+ 帧的序列，并做三处归一化压住跨条漂移。

与 merge_strips.py 的区别：
  - 输入是 slice_strip.py --auto 切好的帧目录（不等分切片，手和衣角不会被切）；
  - 缩放按「每条帧带自身的中位身高」归一，而不是所有帧混在一起取中位数，
    避免跨条生成本身大 5% 时一边被放大、一边被缩小；
  - 水平按「头顶中心」对齐，腿张开幅度变化时身体中轴不抖；
  - 逐帧做 Alpha 加权颜色统计迁移（以第一条第一帧为基准），抹平两条的色温差。

用法：
  python merge_strips_norm.py --frame-dirs a=tmp/a/assets/frames/walk b=tmp/b/assets/frames/walk \\
      --action walk --out . --fps 0.08 --color 0.55
"""
import argparse
import json
import os

import numpy as np
from PIL import Image


def load_dir(d):
    files = sorted(f for f in os.listdir(d) if f.lower().endswith(".png"))
    return [Image.open(os.path.join(d, f)).convert("RGBA") for f in files]


def trim(im):
    box = im.getbbox()
    return im.crop(box) if box else im


def head_center(im):
    """取 alpha 最上面的 12% 行，算这些行的 alpha 加权横向重心。"""
    a = np.asarray(im.split()[-1], dtype=np.float32) / 255.0
    rows = np.where(a.max(axis=1) > 0.05)[0]
    if rows.size == 0:
        return im.width / 2
    top, bottom = rows[0], rows[-1]
    band = max(4, int((bottom - top) * 0.12))
    sub = a[top:top + band]
    xs = np.arange(sub.shape[1], dtype=np.float32)
    w = sub.sum(axis=0)
    return float((xs * w).sum() / max(1e-6, w.sum()))


def median_height(frames):
    return float(np.median([f.height for f in frames]))


def color_match(src, ref, strength):
    """Alpha 加权逐通道均值/方差迁移。"""
    s = np.asarray(src, dtype=np.float32)
    r = np.asarray(ref, dtype=np.float32)
    out = s.copy()
    for c in range(3):
        sc, rc = s[..., c], r[..., c]
        sw, rw = s[..., 3] / 255.0, r[..., 3] / 255.0
        if sw.sum() < 1e-3 or rw.sum() < 1e-3:
            continue
        sm = (sc * sw).sum() / sw.sum()
        rm = (rc * rw).sum() / rw.sum()
        ss = np.sqrt((((sc - sm) ** 2) * sw).sum() / sw.sum()) + 1e-6
        rs = np.sqrt((((rc - rm) ** 2) * rw).sum() / rw.sum()) + 1e-6
        out[..., c] = (sc - sm) * (rs / ss) * strength + sm + (rm - sm) * strength
    out[..., :3] = np.clip(out[..., :3], 0, 255)
    out[..., 3] = s[..., 3]
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame-dirs", nargs="+", required=True, help="按播放顺序给出帧目录")
    ap.add_argument("--action", required=True)
    ap.add_argument("--out", default=".")
    ap.add_argument("--fps", type=float, default=0.08)
    ap.add_argument("--pad", type=int, default=16)
    ap.add_argument("--color", type=float, default=0.55, help="颜色迁移强度 0=关")
    ap.add_argument("--gif-bg", default="FBF7EC")
    a = ap.parse_args()

    strips = [load_dir(d.split("=", 1)[-1]) for d in a.frame_dirs]
    strips = [[trim(f) for f in s] for s in strips]
    heights = [median_height(s) for s in strips]
    target = int(round(max(heights)))

    scaled = []
    for s, h in zip(strips, heights):
        k = target / h
        scaled.append([f.resize((max(1, round(f.width * k)), max(1, round(f.height * k))), Image.LANCZOS)
                       if abs(k - 1) > 1e-3 else f for f in s])

    frames = [f for s in scaled for f in s]
    centers = [head_center(f) for f in frames]
    mid = float(np.median(centers))
    gw = max(f.width for f in frames) + 2 * a.pad
    inn = [int(round(f.width - c)) for f, c in zip(frames, centers)]
    left_pad = max(inn) + a.pad

    canvas_w = left_pad + max(int(round(c)) for c in centers) + a.pad
    canvas_h = target
    placed = []
    for f, c in zip(frames, centers):
        cw = canvas_w
        canvas = Image.new("RGBA", (cw, canvas_h), (0, 0, 0, 0))
        canvas.alpha_composite(f, (int(round(left_pad - c)), canvas_h - f.height))
        placed.append(canvas)

    if a.color > 0:
        ref = placed[0]
        placed = [color_match(p, ref, a.color) if i else p for i, p in enumerate(placed)]

    fdir = os.path.join(a.out, "assets", "frames", a.action)
    sdir = os.path.join(a.out, "assets", "sheets")
    os.makedirs(fdir, exist_ok=True)
    os.makedirs(sdir, exist_ok=True)
    for i, p in enumerate(placed):
        p.save(os.path.join(fdir, f"frame_{i + 1:02d}.png"), optimize=True)

    sheet = Image.new("RGBA", (canvas_w * len(placed), canvas_h), (0, 0, 0, 0))
    for i, p in enumerate(placed):
        sheet.alpha_composite(p, (i * canvas_w, 0))
    sheet.save(os.path.join(sdir, f"{a.action}.png"), optimize=True)

    bg = tuple(int(a.gif_bg[i:i + 2], 16) for i in (0, 2, 4))
    pals = []
    for p in placed:
        flat = Image.new("RGBA", p.size, bg + (255,))
        flat.alpha_composite(p)
        pals.append(flat.convert("P", palette=Image.ADAPTIVE, colors=96))
    gif = os.path.join(a.out, f"{a.action}-预览.gif")
    pals[0].save(gif, save_all=True, append_images=pals[1:],
                 duration=int(a.fps * 1000), loop=0, disposal=2)

    flat = Image.new("RGB", sheet.size, bg)
    flat.paste(sheet, (0, 0), sheet)
    flat.save(os.path.join(a.out, f"{a.action}-帧带预览.jpg"), quality=90)

    man_path = os.path.join(a.out, "manifest.json")
    man = json.load(open(man_path, encoding="utf-8")) if os.path.exists(man_path) else {}
    man.setdefault("style", "transparent-watercolor-stilllife")
    man.setdefault("actions", {})[a.action] = {
        "n": len(placed), "cell": [canvas_w, canvas_h], "fps": a.fps,
        "file": f"sheets/{a.action}.png", "merged": len(strips),
        "strip_heights": [round(h, 1) for h in heights], "target": target,
    }
    json.dump(man, open(man_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"{a.action}: {len(placed)} 帧, cell {canvas_w}x{canvas_h}, 条={len(strips)}, 各条中位高={[round(h,1) for h in heights]} -> {a.out}")


if __name__ == "__main__":
    main()
