"""把分散的成品素材收进 skill 的 assets/ 目录，并生成索引与角色卡。"""
import json
import os
import shutil

from PIL import Image

SKILL = r"C:\Users\sir run\.agents\skills\watercolor-object-kit"
LIB = r"D:\fosuwork\美学素材\素材库"
BOY = r"D:\fosuwork\美学素材\测试-男孩"
STYLE = r"D:\fosuwork\美学素材"

A = os.path.join(SKILL, "assets")


def cp(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def main():
    for d in ("objects", "overview", "samples", "room", "characters/boy/poses",
              "characters/boy/walk-8frames", "characters/girl/poses"):
        os.makedirs(os.path.join(A, d), exist_ok=True)

    # 35 件物件
    for f in sorted(os.listdir(os.path.join(LIB, "物件"))):
        if f.lower().endswith(".png"):
            cp(os.path.join(LIB, "物件", f), os.path.join(A, "objects", f))

    # 总览、配色、样式样张、空房间
    cp(os.path.join(STYLE, "物件总览.jpg"), os.path.join(A, "overview", "物件总览.jpg"))
    cp(os.path.join(STYLE, "序列帧总览.jpg"), os.path.join(A, "overview", "序列帧总览.jpg"))
    cp(os.path.join(STYLE, "配色卡.jpg"), os.path.join(A, "overview", "配色卡.jpg"))
    for f in ("风格样张-莓果蛋糕.jpg", "风格样张-陶盆绿植.jpg", "风格样张-兔子抱枕.jpg"):
        cp(os.path.join(STYLE, f), os.path.join(A, "samples", f))
    cp(os.path.join(LIB, "空房间底图.png"), os.path.join(A, "room", "空房间底图.png"))
    cp(r"D:\cope2\美学素材积累\素材\水彩静物\配色.json", os.path.join(A, "palette.json"))

    # 男孩
    cp(os.path.join(BOY, "打包", "raw-boy.png"), os.path.join(A, "characters", "boy", "portrait.png"))
    sheets_boy = os.path.join(BOY, "动作总表-素材", "assets", "sheets")
    for f in ("idle.png", "walk.png", "wave.png", "cheer.png", "crouch.png"):
        cp(os.path.join(sheets_boy, f), os.path.join(A, "characters", "boy", "poses", f))
    cp(os.path.join(BOY, "单图流程", "walk", "assets", "sheets", "walk.png"),
       os.path.join(A, "characters", "boy", "walk-8frames", "walk-8frames.png"))
    os.makedirs(os.path.join(A, "characters", "boy", "walk-8frames", "frames"), exist_ok=True)
    for i in range(1, 9):
        cp(os.path.join(BOY, "单图流程", "walk", "assets", "frames", "walk", f"frame_{i:02d}.png"),
           os.path.join(A, "characters", "boy", "walk-8frames", "frames", f"frame_{i:02d}.png"))
    cp(os.path.join(BOY, "动作总表-展示.jpg"), os.path.join(A, "characters", "boy", "actions-sheet.jpg"))

    # 女孩：帧带 + 从 idle 第一帧取立绘
    for f in ("idle.png", "walk.png", "wave.png", "cheer.png", "crouch.png"):
        cp(os.path.join(LIB, "序列帧", f), os.path.join(A, "characters", "girl", "poses", f))
    idle = Image.open(os.path.join(LIB, "序列帧", "idle.png")).convert("RGBA")
    cell = idle.width // 4
    portrait = idle.crop((0, 0, cell, idle.height))
    box = portrait.getbbox()
    if box:
        portrait = portrait.crop(box)
    # 补 12% 透明留白，跟物件同一套呼吸感
    m = int(max(portrait.size) * 0.12)
    canvas = Image.new("RGBA", (portrait.width + 2 * m, portrait.height + 2 * m), (0, 0, 0, 0))
    canvas.alpha_composite(portrait, (m, m))
    canvas.save(os.path.join(A, "characters", "girl", "portrait.png"), optimize=True)

    boy_card = {
        "id": "boy",
        "name": "男孩",
        "portrait": "portrait.png",
        "portrait_size": list(Image.open(os.path.join(A, "characters", "boy", "portrait.png")).size),
        "poses": {n: f"poses/{n}.png" for n in ("idle", "walk", "wave", "cheer", "crouch")},
        "extras": {"walk-8frames": "walk-8frames/walk-8frames.png"},
        "look": "约九岁男孩，黑色柔软短发，奶油白短袖 T 恤（领口袖口暖米色细边），暖米色及膝短裤，深莓蓝帆布鞋配白袜，脸颊淡粉腮红",
        "turn": "侧身朝左，3/4 侧视",
        "prompt_lock": "同一个人物：黑色柔软短发、奶油白短袖T恤（领口袖口暖米细边）、暖米及膝短裤、深莓蓝帆布鞋配白袜、脸颊淡粉腮红；透明水彩多层叠色，低饱和奶油白/暖米/莓蓝配色，结构转折处极细棕色线；身高与比例不变",
    }
    girl_card = {
        "id": "girl",
        "name": "女孩",
        "portrait": "portrait.png",
        "portrait_size": list(Image.open(os.path.join(A, "characters", "girl", "portrait.png")).size),
        "poses": {n: f"poses/{n}.png" for n in ("idle", "walk", "wave", "cheer", "crouch")},
        "look": "齐刘海黑色长发微卷到肩下，白色泡泡袖衬衫，浅蓝直筒牛仔裤，深棕小皮鞋，脸颊淡粉腮红",
        "turn": "侧身朝左",
        "prompt_lock": "同一个人物：齐刘海黑色长卷发、白色泡泡袖衬衫、浅蓝直筒牛仔裤、深棕小皮鞋、脸颊淡粉腮红；透明水彩多层叠色，低饱和配色，结构转折处极细棕色线；身高与比例不变",
    }
    for card, path in ((boy_card, "boy"), (girl_card, "girl")):
        with open(os.path.join(A, "characters", path, "character.json"), "w", encoding="utf-8") as fh:
            json.dump(card, fh, ensure_ascii=False, indent=2)

    # 索引
    rows = []
    objs = [f for f in sorted(os.listdir(os.path.join(A, "objects"))) if f.endswith(".png")]
    for f in objs:
        im = Image.open(os.path.join(A, "objects", f))
        rows.append(f"| `{f}` | {im.width}×{im.height} |")
    idx = ["# 水彩静物素材包", "",
           "透明水彩静物风格（transparent-watercolor-stilllife）的成品素材，直接叠进网页、海报、幻灯片或视频。",
           "", "## 目录", "",
           "| 路径 | 内容 |", "|---|---|",
           "| `objects/` | 35 件单件物件，两位编号，透明底 |",
           "| `characters/boy/` | 男孩立绘 + 5 组姿态帧带 + 8 帧 walk 帧带 |",
           "| `characters/girl/` | 女孩立绘 + 5 组姿态帧带 |",
           "| `room/` | 等距空房间底图 |",
           "| `overview/` | 物件总览、序列帧总览、配色卡 |",
           "| `samples/` | 3 张风格样张（莓果蛋糕、陶盆绿植、兔子抱枕） |",
           "| `palette.json` | 16 色配色表 |", "",
           "## 物件清单", "", "| 文件 | 尺寸 |", "|---|---|"] + rows + [
           "", "## 角色", "",
           "- 男孩：立绘 447×1000；姿态帧带 idle 4 / walk 8 / wave 4 / cheer 4 / crouch 4；另有 8 帧 walk 单图裁切版（364×671 每格）。",
           "- 女孩：立绘取自 idle 首帧；姿态帧带 idle 4 / walk 6 / wave 4 / cheer 4 / crouch 4。",
           "- 两个角色的造型锁与配色写在各自 `character.json` 里，新增动作时直接复用。",
           "", "## 用法", "",
           "帧带是整张横向排列，帧宽 = 总宽 ÷ 帧数；透明单帧在 `poses/` 同级按需裁切。",
           "新素材按 `scripts/pack_object.py` 落盘，切片与合并见 `references/pipeline.md`。"]
    with open(os.path.join(A, "README.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(idx) + "\n")

    total = 0
    for root, _, files in os.walk(A):
        for f in files:
            total += os.path.getsize(os.path.join(root, f))
    print("assets 文件数", sum(len(f) for _, _, f in os.walk(A)), "总大小 %.1f MB" % (total / 1024 / 1024))


if __name__ == "__main__":
    main()
