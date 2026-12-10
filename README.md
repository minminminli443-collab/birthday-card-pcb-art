# 生日贺卡 PCB 艺术板 · 从线稿到打样

把一张普通的角色线稿，变成能直接下单打样的 100 × 70 mm 双面 PCB 艺术板：正面两个角色、背面一个角色，背面按底面丝印做左右镜像。整体不带电路，画面全部由丝印油墨承担。

![从线稿到成板](docs/pipeline.svg)

两条出图路径都已跑通：

- **脚本直出 Gerber**：`pcb/build_pcb_provided.py`，不装 EDA 也能出文件，适合直接上传下单
- **EDA 原生工程**：`pcb/eda/` 用嘉立创EDA 官方 CLI 把线稿直接写成工程里的双面丝印 + 板框 + 铺铜，DRC 自动跑，走原生设计这条路可用 EDA 专用券

两条路径的 Gerber 都用自写栅格器回读过，与 400 DPI 位图对比墨量相对差 < 0.2%（正面、100 × 70 mm）。

仓库只含代码和方法文档，不含任何角色线稿与成品图——素材请自备，版权归原作者/版权方。

## 先跑一块现成的板

没有素材也能先看效果：`examples/sample-board/` 是一块 100 × 70 mm 的花枝示例板，图形由脚本画，一条命令出 5 个 Gerber。

```bash
pip install pillow opencv-python numpy
cd examples/sample-board && python make_sample.py
```

正面墨量 4.31%、背面 4.26%（线宽 0.40 mm），外形 100.000 × 70.000 mm。生成的 `gerber/` 打成 zip 就能直接下单，想改成自己的图就替换 `front()` / `back()` 里的路径。

## 成品规格

| 项目 | 数值 |
| --- | --- |
| 板尺寸 | 100 × 70 mm，双面丝印 |
| 预览位图 | 400 DPI → 1575 × 1102 px，纯 1-bit 黑白 |
| 丝印线宽 | 0.20 mm（精线）/ 0.30 mm（粗线） |
| 矢量交付 | SVG（毫米坐标）+ DXF（`SILKSCREEN` 图层，AC1015）+ Gerber + EDA 原生工程 |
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

> 已经有 1-bit 线稿、想直接生成嘉立创EDA **原生工程**（可用 EDA 专用券）：走 [pcb/eda/README.md](pcb/eda/README.md)，三个脚本把双面丝印 + 板框 + 铺铜一次性写完。

## 目录

仓库里只有代码、文档和示例板，clone 下来就能跑：

```text
birthday-card-pcb-art/
├── requirements.txt                  pillow / opencv-python / numpy
├── docs/                             方法与参数
│   ├── process.md                    流程与参数：提线 → 排版 → 矢量 → 导出 → 镜像
│   ├── principle.md                  原理与工艺约束：线宽下限、墨量区间、为什么必须镜像
│   ├── prompts.md                    六段可复用提示词（选图 / 出线稿 / 批量线稿化 / 排版 / 写脚本 / 验收）
│   ├── ordering.md                   打板下单规格：三条路径、层对照、参数、验收数值
│   └── pipeline.svg                  首屏流程示意图（纯矢量，无素材）
├── pcb/                              出图链路
│   ├── build_pcb_art.py              公共库：轮廓渲染、PNG/SVG/DXF/Gerber 导出、底面镜像
│   ├── build_pcb_provided.py         三版入口：提线 → 排版 → 矢量化 → 导出
│   ├── test_build_pcb_provided.py    回归测试（未放素材时自动跳过）
│   └── eda/                          不导 DXF，用 EDA 官方 CLI 直接写原生工程
│       ├── README.md                 CLI 用法、图层 ID、关键接口、五个坑
│       ├── write_silk_fill.py        线稿 PNG → 顶层/底层丝印填充脚本
│       ├── write_outline_copper.py   板框（100×70 / R2.0）+ 双面铺铜脚本
│       └── dump_gerber.js            EDA 侧导出 Gerber，base64 返回
└── examples/
    └── sample-board/                 花枝示例板：自绘图形，无第三方素材
        ├── README.md                 示例板说明与实测墨量
        └── make_sample.py            一条命令出 1-bit 排版图 + 5 个 Gerber
```

素材和产物不进仓库，`.gitignore` 已覆盖，跑起来才会生成：

```text
assets/lineart/                     你放进去的线稿，按 left_1.jpeg / right_1.jpeg / back_cat.jpeg 等命名
provided-lineart/versions/          脚本产物：01_灵动精线 / 02_稳健粗线 / 03_浓线游戏，各 14 个文件 + gerber/
examples/sample-board/gerber/       示例板产物：正/背丝印、正/背铜、外形，共 5 个
*.png                               预览图与 1-bit 位图，随跑随生成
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

最简单的一条路是不进 EDA：脚本直接出 Gerber，把 `provided-lineart/versions/<版本>/gerber/` 里 5 个文件打成一个 zip，丢进嘉立创下单助手，系统读出来的尺寸就是 100 × 70。

| 文件 | 层 | 内容 |
| --- | --- | --- |
| `art-F_Silkscreen.gto` | 顶层丝印 | 正面两个角色 + 边框 + 星/弧装饰 |
| `art-B_Silkscreen.gbo` | 底层丝印 | 背面角色，已按 `x → 100 − x` 镜像 |
| `art-F_Cu.gtl` / `art-B_Cu.gbl` | 顶/底铜 | 整板铺铜（内缩 0.3 mm），只为让系统认成 2 层板 |
| `art-Edge_Cuts.gm1` | 外形 | 100.00 × 70.00，R2.0，按中心线切割 |

下单参数、为什么故意不给阻焊层、以及本机实测的验收数值都在 [docs/ordering.md](docs/ordering.md)。

要改图、或者想用 EDA 专用券：用 [pcb/eda](pcb/eda/README.md) 里的脚本把线稿直接写成 EDA 原生工程（双面丝印填充 + 板框 + 铺铜），跑一次 DRC，再在 EDA 里一键下单。这条路不靠手画，也不用导入 DXF。

## 三版风格

| 风格 | 线宽 | 简化容差 | 特点 |
| --- | --- | --- | --- |
| 01 灵动精线 | 0.20 mm | 0.06 mm | 线细、细节多，适合线条干净的涂色书稿 |
| 02 稳健粗线 | 0.30 mm | 0.08 mm | 抗断耐刮，打样最稳 |
| 03 浓线游戏 | 0.30 mm | 0.08 mm | 同线宽，靠版面放大压住画面 |

## 素材与授权

脚本只处理你放进去的图。角色线稿的著作权属于原作者/版权方，本仓库不含任何原始素材。做成实物或公开成品图之前，请先确认素材授权范围。
