# -*- coding: utf-8 -*-
"""1-bit 线稿 PNG → 一个「写丝印填充」的 EDA 脚本（JS）。

    python write_silk_fill.py 正面线稿.png --layer 3 -o eda_front.js
    python write_silk_fill.py 背面线稿_镜像.png --layer 4 -o eda_back.js

    lceda-pro invoke --session <会话id> --code-file eda_front.js --timeout 300000

layer：3 = 顶层丝印，4 = 底层丝印。
底层丝印要传「顶视镜像」的图，因为 Gerber 的底层按板材坐标出。
"""
import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

MM_PER_MIL = 0.0254

JS = r"""
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const LAYER = __LAYER__;
const WIDTH_MIL = __WIDTH__;
const RINGS = __RINGS__;

const boards = await eda.dmt_Board.getAllBoardsInfo();
if (!boards || !boards.length) { await eda.dmt_Board.createBoard(); await sleep(2000); }
const all = await eda.dmt_Board.getAllBoardsInfo();
const board = await eda.dmt_Board.getBoardInfo(all[0].name);
const pcbUuid = board && board.pcb && board.pcb.uuid;
if (!pcbUuid) throw new Error('拿不到 PCB 文档 uuid');

const tabId = await eda.dmt_EditorControl.openDocument(pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tabId, 60000);
await eda.dmt_EditorControl.activateDocument(tabId);
await sleep(1000);

let removed = 0;
const ids = await eda.pcb_PrimitiveFill.getAllPrimitiveId();
for (const id of ids || []) {
  try {
    const p = await eda.pcb_PrimitiveFill.get(id);
    if (p && p.getState_Layer() === LAYER) { await eda.pcb_PrimitiveFill.delete(id); removed++; }
  } catch (e) {}
}

const complex = eda.pcb_MathPolygon.createComplexPolygon(RINGS);
if (!complex) throw new Error('createComplexPolygon 返回 undefined');
const fill = await eda.pcb_PrimitiveFill.create(LAYER, complex, '', 0, WIDTH_MIL, false);
if (!fill) throw new Error('填充创建失败');
await eda.pcb_Document.save();
return { layer: LAYER, rings: RINGS.length, removed: removed, fillId: fill.getState_PrimitiveId() };
"""


def rings_from_png(png, board_w_mm=100.0, eps_px=0.4, min_area=2.0):
    """提外轮廓 + 内孔，统一成 mil 坐标的闭合环（y 轴朝上）。"""
    a = np.array(Image.open(png).convert("L"))
    h, w = a.shape
    ink = (a < 128).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    scale = board_w_mm / w  # mm / px
    rings = []
    for c in cnts:
        if cv2.contourArea(c) < min_area:
            continue
        ap = cv2.approxPolyDP(c, eps_px, True)
        if len(ap) < 3:
            continue
        ring = []
        for px, py in ap.reshape(-1, 2):
            ring.append(round(float(px * scale / MM_PER_MIL), 3))
            ring.append(round(float((h - py) * scale / MM_PER_MIL), 3))
        if len(ring) >= 6:
            rings.append(ring)
    return rings


def ring_src(r):
    """一个环 → EDA 的复杂多边形源码：必须显式闭合，点之间用 'L' 分隔。"""
    pts = list(zip(r[0::2], r[1::2]))
    pts.append(pts[0])
    out = [str(pts[0][0]), str(pts[0][1]), "'L'"]
    for i in range(1, len(pts)):
        out += [str(pts[i][0]), str(pts[i][1])]
        if i + 1 < len(pts):
            out.append("'L'")
    return "[" + ",".join(out) + "]"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("png")
    p.add_argument("--layer", type=int, default=3, help="3=顶层丝印 4=底层丝印")
    p.add_argument("--width-mm", type=float, default=0.2, help="丝印线宽")
    p.add_argument("--board-width-mm", type=float, default=100.0)
    p.add_argument("--eps", type=float, default=0.4, help="轮廓简化容差（像素）")
    p.add_argument("--min-area", type=float, default=2.0)
    p.add_argument("-o", "--out", default="eda_silk.js")
    a = p.parse_args()

    rings = rings_from_png(a.png, a.board_width_mm, a.eps, a.min_area)
    js = (JS.replace("__LAYER__", str(a.layer))
            .replace("__WIDTH__", str(round(a.width_mm / MM_PER_MIL, 3)))
            .replace("__RINGS__", "[" + ",".join(ring_src(r) for r in rings) + "]"))
    Path(a.out).write_text(js, encoding="utf-8")
    print("layer %d: %d 个闭合轮廓 → %s (%d bytes)" % (a.layer, len(rings), a.out, len(js)))


if __name__ == "__main__":
    main()
