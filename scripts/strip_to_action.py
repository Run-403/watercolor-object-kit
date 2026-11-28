"""一条流程：一张大图（一个动作的全部帧）→ 抠像切片 → 透明帧带 → GIF 预览 → manifest。

用法：
  python strip_to_action.py --strip raw/walk.png --n 8 --action walk --out ./walk \
      --key 00B140 --tol 70 --fps 0.09

约定：生成的图是"全出血精灵图"——人物占画布高度 96%，鞋底贴下边缘，整张图都是帧。
"""
import argparse
import glob
import json
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strip", required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--action", required=True)
    ap.add_argument("--out", default=".")
    ap.add_argument("--key", default="00B140")
    ap.add_argument("--tol", type=float, default=70.0)
    ap.add_argument("--fps", type=float, default=0.09)
    ap.add_argument("--edge", type=int, default=1000)
    ap.add_argument("--gif-bg", default="FBF7EC", help="GIF 预览底色 HEX")
    ap.add_argument("--no-gif", action="store_true")
    a = ap.parse_args()

    cmd = [sys.executable, os.path.join(HERE, "slice_strip.py"),
           "--strip", a.strip, "--n", str(a.n), "--action", a.action,
           "--out", a.out, "--edge", str(a.edge), "--fps", str(a.fps),
           "--auto"]
    if a.key:
        cmd += ["--key", a.key, "--tol", str(a.tol)]
    subprocess.run(cmd, check=True)

    frames = [Image.open(p).convert("RGBA")
              for p in sorted(glob.glob(os.path.join(a.out, "assets", "frames", a.action, "*.png")))]
    if not frames:
        raise SystemExit("没有切出帧，检查 --n 与 --strip")

    if not a.no_gif:
        h = max(f.height for f in frames)
        bg = tuple(int(a.gif_bg[i:i + 2], 16) for i in (0, 2, 4))
        pals = []
        for f in frames:
            canvas = Image.new("RGBA", (f.width, h), bg + (255,))
            canvas.alpha_composite(f, ((0), h - f.height))
            pals.append(canvas.convert("P", palette=Image.ADAPTIVE, colors=96))
        gif_path = os.path.join(a.out, f"{a.action}-预览.gif")
        pals[0].save(gif_path, save_all=True, append_images=pals[1:],
                     duration=int(a.fps * 1000), loop=0, disposal=2)
        print("gif", gif_path)

        # 一张 JPEG 的帧带预览，方便直接贴给别人看
        sheet = Image.open(os.path.join(a.out, "assets", "sheets", f"{a.action}.png")).convert("RGBA")
        flat = Image.new("RGB", sheet.size, bg)
        flat.paste(sheet, (0, 0), sheet)
        flat.save(os.path.join(a.out, f"{a.action}-帧带预览.jpg"), quality=90)

    man_path = os.path.join(a.out, "manifest.json")
    man = json.load(open(man_path, encoding="utf-8")) if os.path.exists(man_path) else {}
    man.setdefault("pipeline", "one-strip-per-action")
    man.setdefault("actions", {}).setdefault(a.action, {})["source"] = os.path.basename(a.strip)
    json.dump(man, open(man_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("done", a.action, len(frames), "frames ->", a.out)


if __name__ == "__main__":
    main()
