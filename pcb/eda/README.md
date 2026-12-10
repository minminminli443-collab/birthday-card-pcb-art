# 直接写成嘉立创EDA 原生工程

不走 DXF 导入，也不在 EDA 里手画：用脚本把 1-bit 线稿算成闭合轮廓，再通过**嘉立创EDA 专业版自带的 CLI** 在编辑器命令空间里直接创建图元。整块板（双面丝印 + 板框 + 铺铜）几秒写完，可反复重跑。

实测环境：EDA 专业版 `v4.1.105`（Windows）。

## 三个脚本

| 脚本 | 作用 |
| --- | --- |
| `write_silk_fill.py` | 1-bit PNG → 一个「写丝印填充」的 JS（顶层或底层丝印） |
| `write_outline_copper.py` | 生成写板框（11 层）+ 正反面整板铺铜（1/2 层）的 JS |
| `dump_gerber.js` | 导出 Gerber zip，以 base64 返回（配合下面的 python 片段落盘） |

脚本只做几何计算与拼 JS，真正落笔的是 EDA CLI，所以没有任何手工点击。

## 跑一遍

```bash
# 1. 起一个 EDA 会话（已经开着 EDA 就直接看 session list）
lceda-pro doctor
lceda-pro session list

# 2. 正面两个角色 → 顶层丝印（图层 3）
python write_silk_fill.py 正面线稿.png --layer 3 -o eda_front.js
lceda-pro invoke --session <会话id> --code-file eda_front.js --timeout 300000

# 3. 背面角色 → 底层丝印（图层 4），传「顶视镜像」那张
python write_silk_fill.py 背面线稿_镜像.png --layer 4 -o eda_back.js
lceda-pro invoke --session <会话id> --code-file eda_back.js --timeout 300000

# 4. 板框 + 铺铜
python write_outline_copper.py -o eda_frame.js
lceda-pro invoke --session <会话id> --code-file eda_frame.js --timeout 300000

# 5. 导 Gerber（结果落成 zip）
lceda-pro invoke --session <会话id> --code-file dump_gerber.js --timeout 300000 | Out-String | Set-Content gerber.json
python -c "import json,base64,pathlib;d=json.load(open('gerber.json',encoding='utf-8-sig'));pathlib.Path('gerber.zip').write_bytes(base64.b64decode(d['value']['b64']))"
```

线稿 PNG 要求：1575 × 1102 像素、位深 1（或任意黑白图），宽 100 mm 即高 70 mm；脚本按「像素宽 = 100 mm」换算比例，y 轴自动翻成 Gerber 的朝上方向。

底层丝印为什么传镜像图：Gerber 的底层按**板材坐标（顶视）**出，所以文件里要放镜像后的画面，实物翻过来才是正的。

## CLI 能干什么

```text
doctor                          连接自检
open [--path x.eprj] [--headless]   起/加载工程
session list | close | abort    会话管理
invoke --session <id> --code-file <js> --timeout <ms>   在编辑器命令空间跑 JS
doc api --class-name X [--method-name Y] | --search kw  查 API 签名
```

JS 里可以 `await` 异步接口，最后 `return {...}` 把结果带回来。

## 五个坑（都踩过）

1. `createProject` 之后必须 `openProject(uuid)`，否则 `createBoard` 返回 `undefined`。
2. 写图元前必须走完 `openDocument(pcbUuid)` → `waitForDocumentReady(tabId, 60000)` → `activateDocument(tabId)`，少一步就静默失败或报内部 `primitiveId` 错。
3. `pcb_MathPolygon.createComplexPolygon` 的数组必须带 `'L'` 分隔符，纯坐标数组返回 `undefined`；并且**每个环要显式闭合（首点重复一次）**，否则 `pcb_PrimitiveFill.create` 报内部错。
4. `pcb_PrimitiveLine.create` 在这版会报内部错，线条统一走 `pcb_PrimitivePolyline.create`（板框）或填充（画面）。
5. EDA 自带的 `convertImageToComplexPolygon`（图片描摹）比例不可信，别用它转线稿；自己用 OpenCV 算轮廓。

另外两个环境细节：PowerShell 抓不到该 CLI 的 stdout，必须 `| Out-String`；`.eprj` 工程实际存在 EDA 本地数据库里，不在 `Documents` 下的文件夹。

## 图层 ID

| 值 | 层 | 值 | 层 |
| --- | --- | --- | --- |
| 1 | 顶层铜 | 3 | 顶层丝印 |
| 2 | 底层铜 | 4 | 底层丝印 |
| 5 / 6 | 顶/底阻焊 | 11 | 板框 |
| 12 | 多层 | 13 | 文档层 |

## 关键接口

```text
pcb_PrimitiveFill.create(layer, complexPolygon, net, fillMode, lineWidthMil, lock)
pcb_PrimitivePolyline.create(net, layer, polygon, lineWidthMil, lock)
pcb_MathPolygon.createComplexPolygon([ring, ...])   ring = [x, y, 'L', x, y, ...]
pcb_MathPolygon.createPolygon([x, y, 'L', x, y, ...])   折线路径
pcb_Drc.check(strict, userInterface, includeVerboseError)   返回是否通过
pcb_ManufactureData.getGerberFile(name, colorSilk, unit, {integerNumber, decimalNumber})
```

## 本机实测（100 × 70 双面丝印板）

| 项 | 结果 |
| --- | --- |
| 板框 | 100.000 × 70.000 mm，R2.0，线宽 0.1 mm |
| 正面丝印 | 729 个闭合轮廓 → 1 个填充图元，墨量 13.3681%（位图 13.3674%） |
| 背面丝印 | 341 个闭合轮廓 → 1 个填充图元，墨量 5.8216%（位图 5.8306%） |
| 正/底铺铜 | 各 1 块，内缩 0.3 mm，覆盖 98.7%，只为让系统认成 2 层板 |
| DRC | `check(true, false, false)` → `true`，0 违规 |
| Gerber 回栅格 vs 1-bit 位图 | 正面 2.83%、背面 1.60% 像素差（抗锯齿级） |

写完这个工程，在 EDA 里「一键下单」即可，走的是 EDA 原生设计这条路，能用 EDA 专用券。
