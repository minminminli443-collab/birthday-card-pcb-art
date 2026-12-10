# 生日贺卡 PCB 艺术板 · 流程 / 原理 / 提示词 / 代码

把一张普通的角色线稿，变成可以直接下单打样的 100 × 70 mm 双面 PCB 艺术板：正面两个角色、背面一个角色，背面按底面丝印做左右镜像。

仓库里有**可运行的生成脚本**和**方法文档**，但不含任何角色线稿与成品图——素材请自备，版权归原作者/版权方。

## 成品规格

| 项目 | 数值 |
| --- | --- |
| 板尺寸 | 100 × 70 mm，双面丝印 |
| 预览位图 | 400 DPI → 1575 × 1102 px，纯 1-bit 黑白 |
| 丝印线宽 | 0.20 mm（精线）/ 0.30 mm（粗线） |
| 矢量交付 | SVG（毫米坐标）+ DXF（`SILKSCREEN` 图层，AC1015）+ Gerber |
| 版式 | 2.5 mm 圆角边框内缩边距，右下留空，板面不放姓名标签 |

## 流程（五步）

1. **提线**：把线稿按「暗且不饱和」筛成墨线掩膜，切掉水印区，按连通域去掉噪点，再按内容裁边（外扩 12 px）。
2. **排版**：等比缩放进目标框并居中，二值化后用膨胀把线加到目标线宽——0.20 mm 用 3×3 核，0.30 mm 用 5×5 核。
3. **转矢量**：提取轮廓层级，按 0.06 mm / 0.08 mm 的容差做折线简化，层级奇偶决定填黑还是挖空。
4. **出文件**：同一份轮廓同时导 PNG（400 DPI，白底 + 透明 alpha）、SVG（毫米）、DXF（闭合轮廓走 `HATCH` 实心填充，装饰线走带宽度的 `LWPOLYLINE`）、Gerber（闭合区域走 `G36/G37`，挖孔用 `LPC`）。
5. **镜像**：背面丝印印在底面，`x → 100 − x` 左右镜像后，从正面透过板子看才是正的。

- 详细参数：[docs/process.md](docs/process.md)
- 为什么这么做：[docs/principle.md](docs/principle.md)
- 可复用提示词：[docs/prompts.md](docs/prompts.md)

> 手头的素材是彩色插画时，先用提示词第 3 段批量线稿化成白底黑线，再进上面的五步。

## 目录

```text
pcb/build_pcb_art.py            公共库：轮廓渲染、PNG/SVG/DXF/Gerber 导出、底面镜像
pcb/build_pcb_provided.py       三版入口：提线 → 排版 → 矢量化 → 导出
pcb/test_build_pcb_provided.py  回归测试（未放素材时自动跳过）
docs/process.md                 流程与参数
docs/principle.md               原理与工艺约束
docs/prompts.md                 六段提示词模板
docs/ordering.md                打板下单规格：层对照、参数、验收数值
```

## 运行

```bash
python -m pip install -r requirements.txt
```

把自己的线稿按下面的文件名放进 `assets/lineart/`（脚本按名字索引，换素材就改 `STYLES` 里的映射）：

```text
left_1.jpeg    left_2.jpeg    left_3.jpeg      正面左角色（三版各用一张）
right_1.jpeg   right_2.jpeg                    正面右角色
back_cat.jpeg  back_snow.jpeg back_game.jpeg   背面角色
```

```bash
cd pcb
python -m unittest -v test_build_pcb_provided.py
python build_pcb_provided.py
```

产物写到 `provided-lineart/versions/` 下的 `01_灵动精线`、`02_稳健粗线`、`03_浓线游戏`，每个目录 14 个文件：正/背/背镜像各一套 DXF + SVG + 白底 PNG + 透明 PNG，`板框.dxf`，外加一张预览；旁边还有 `gerber/` 子目录（5 个文件，见下）。`assets/`、`provided-lineart/`、`*.png` 都在 `.gitignore` 里，避免误传素材。

## 打板（嘉立创）

脚本直接出 Gerber，不用先进 EDA：把 `provided-lineart/versions/<版本>/gerber/` 里 5 个文件打成一个 zip，丢进嘉立创下单助手，系统读出来的尺寸就是 100 × 70。

| 文件 | 层 | 内容 |
| --- | --- | --- |
| `art-F_Silkscreen.gto` | 顶层丝印 | 正面两个角色 + 边框 + 星/弧装饰 |
| `art-B_Silkscreen.gbo` | 底层丝印 | 背面角色，已按 `x → 100 − x` 镜像 |
| `art-F_Cu.gtl` / `art-B_Cu.gbl` | 顶/底铜 | 整板铺铜（内缩 0.3 mm），只为让系统认成 2 层板 |
| `art-Edge_Cuts.gm1` | 外形 | 100.00 × 70.00，R2.0，按中心线切割 |

下单参数、为什么故意不给阻焊层、以及本机实测的验收数值都在 [docs/ordering.md](docs/ordering.md)。

要改图再进 EDA：新建 2 层板，导入 `板框.dxf`（`EDGE` 层）当板框，正/背线稿分别导入 `正面.dxf`、`背面_底面镜像.dxf`（`SILKSCREEN` 层）放到对应丝印层。

## 三版风格

| 风格 | 线宽 | 简化容差 | 特点 |
| --- | --- | --- | --- |
| 01 灵动精线 | 0.20 mm | 0.06 mm | 线细、细节多，适合线条干净的涂色书稿 |
| 02 稳健粗线 | 0.30 mm | 0.08 mm | 抗断耐刮，打样最稳 |
| 03 浓线游戏 | 0.30 mm | 0.08 mm | 同线宽，靠版面放大压住画面 |

## 素材与授权

脚本只处理你放进去的图。角色线稿的著作权属于原作者/版权方，本仓库不含任何原始素材。做成实物或公开成品图之前，请先确认素材授权范围。
