# 示例板：花枝（100 × 70 mm，双面丝印）

不想先准备素材、只想看这条链路能跑出什么的话，从这块板开始。

```bash
pip install pillow opencv-python numpy
python make_sample.py
```

一条命令生成 1-bit 排版图和 5 个 Gerber：

| 文件 | 层 |
| --- | --- |
| `gerber/art-F_Silkscreen.gto` | 顶层丝印：花枝 + 花朵 + 两星 + 波浪 |
| `gerber/art-B_Silkscreen.gbo` | 底层丝印：大花 + 双星 + 波浪（已按 x → 100 − x 镜像） |
| `gerber/art-F_Cu.gtl` / `art-B_Cu.gbl` | 顶/底铜：整板铺铜内缩 0.3 mm，只为让系统认成 2 层板 |
| `gerber/art-Edge_Cuts.gm1` | 外形：100.000 × 70.000 mm，R2.0 |

把这 5 个文件打成 zip 就能直接下单，参数见 [../../docs/ordering.md](../../docs/ordering.md)。

实测：正面墨量 4.31%、背面 4.26%（线宽 0.40 mm）。图形全部由脚本画，不含任何第三方素材。

## 换成自己的图

`front()` / `back()` 两个函数就是画面本身，改里面的坐标或换成自己画的路径即可；也可以完全跳过它们，用 `pcb/build_pcb_provided.py` 走位图矢量化那条路，把任意 1-bit 线稿转成同样的 5 个文件。
