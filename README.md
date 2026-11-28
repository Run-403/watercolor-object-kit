# 水彩静物素材 Skill

「透明水彩静物」风格的成套素材与生成流程：一件物体一张图、透明底、淡水彩叠色加局部细线索描。仓库里既有可直接用的成品（35 件物件、男孩与女孩两个角色、等距房间底图），也有把这套风格复现出来的脚本与 prompt 规范。

![物件总览](assets/overview/物件总览.jpg)

## 里面有什么

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 风格硬约束、笔法锁、配色、物件拆解流程、角色帧带流程、质检红线 |
| `references/style-spec.md` | 完整风格卡与四段可直接复制的 Prompt、反例 |
| `references/pipeline.md` | 脚本参数、目录约定、切片/合并/验收流水线 |
| `references/object-index.md` | 35 件物件的编号、名称与分区 |
| `assets/objects/` | 35 件单件物件，透明底，两位编号 |
| `assets/characters/boy/` | 男孩立绘 447×1000 + idle/walk/wave/cheer/crouch 五条姿态帧带 |
| `assets/characters/girl/` | 女孩立绘 558×1038 + 五条姿态帧带 |
| `assets/room/` | 等距空房间底图 |
| `assets/overview/` | 物件总览、序列帧总览、配色卡 |
| `assets/samples/` | 3 张风格样张 |
| `scripts/` | 单件打包、帧带切片、多条合并、一图一动作、素材重建 |

完整尺寸清单见 [`assets/README.md`](assets/README.md)。

## 风格要点

- 透明水彩多层叠色，同色块能看见两次叠加的边；湿画法边缘略不规则
- 只在结构转折处补极细棕线（`#7A5B43`），不勾黑边
- 高光是小的不透明提白，不铺满；白物暗部用冷灰蓝 `#C9D2D8` 压
- 一图一物，没有房间、桌面、环境光斑，落在纸面的投影一律去掉
- 角色帧带必须纯色绿幕 `#00B140` 生成再抠像——`image_edit` 没有透明参数，白底里的白 T 恤和白纸分不开

## 安装

```bash
git clone https://github.com/Run-403/watercolor-object-kit.git \
  ~/.agents/skills/watercolor-object-kit
```

## 脚本

```bash
# 单件落盘：裁边、补 12% 留白、压尺寸
python scripts/pack_object.py --src raw --dst assets/objects --margin 0.12 --edge 1000

# 绿幕帧带切片（必须加 --auto，等分会切掉手和衣角）
python scripts/slice_strip.py --strip raw/walk.png --n 6 --action walk --out . --key 00B140 --tol 70 --auto

# 一图一动作：切片 + 抠像 + GIF + manifest
python scripts/strip_to_action.py --strip raw/walk.png --n 8 --action walk --out ./walk --key 00B140 --tol 70 --fps 0.09

# 重建整套 assets
python scripts/build_assets.py
```

依赖 Pillow 与 numpy，`scipy` 可选（有则顺带清孤立碎块）。

## 已踩过的坑

- 绿幕不是精确的 `#00B140`：模型会给 `68,149,85`、`87,152,95` 这类带灰度的绿，按标称色抠会留下不透明绿底。先采样四角实测取色，`--tol 55` 足够。
- 帧带里人物常被贴到画布底边、鞋底被裁 1–3px。把「留白构图」本身做成参考图才会生效，纯 prompt 写百分比没用。
- 精灵图要全出血（人物占 96%、鞋底贴边），要「框里好看的照片」才留白——两个目标互斥。
- 计数件（蜡烛、彩旗、相框格）不交给模型数，出无计数主件 + 单个零件再按几何关系合成。
- 12/16 帧拼条实测比单条 8 帧差：漂移能压住，节奏压不住，会画出几乎重复的相邻帧。验收看相邻帧剪影 IoU，0.85 以上＝卡。
