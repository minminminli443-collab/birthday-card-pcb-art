# -*- coding: utf-8 -*-
"""写板框（11 层）与正反面整板铺铜（1/2 层）到一个 EDA 脚本。

    python write_outline_copper.py -o eda_frame.js
    lceda-pro invoke --session <会话id> --code-file eda_frame.js --timeout 300000

板框按尺寸中心线画，所以 Gerber 里量出来正好是 100 × 70。
铺铜只为让下单系统把板子认成 2 层，被阻焊完全盖住，不影响画面。
"""
import argparse
import math
from pathlib import Path

MM_PER_MIL = 0.0254

JS = r"""
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const OUTLINE = __OUTLINE__;
const COPPER = __COPPER__;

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

// 板框：先清掉 11 层旧的折线
let dropped = 0;
try {
  const olds = await eda.pcb_PrimitivePolyline.getAllPrimitiveId();
  for (const id of olds || []) {
    const p = await eda.pcb_PrimitivePolyline.get(id);
    if (p && p.getState_Layer() === 11) { await eda.pcb_PrimitivePolyline.delete(id); dropped++; }
  }
} catch (e) {}

const poly = eda.pcb_MathPolygon.createPolygon(OUTLINE);
if (!poly) throw new Error('板框路径创建失败');
const outline = await eda.pcb_PrimitivePolyline.create('', 11, poly, __OLW__, false);
if (!outline) throw new Error('板框创建失败');

// 铺铜：清掉 1/2 层旧填充后各写一块
let removed = 0;
const ids = await eda.pcb_PrimitiveFill.getAllPrimitiveId();
for (const id of ids || []) {
  try {
    const p = await eda.pcb_PrimitiveFill.get(id);
    const l = p && p.getState_Layer && p.getState_Layer();
    if (l === 1 || l === 2) { await eda.pcb_PrimitiveFill.delete(id); removed++; }
  } catch (e) {}
}

const cx = eda.pcb_MathPolygon.createComplexPolygon([COPPER]);
if (!cx) throw new Error('铺铜路径创建失败');
const top = await eda.pcb_PrimitiveFill.create(1, cx, '', 0, 4, false);
const bottom = await eda.pcb_PrimitiveFill.create(2, cx, '', 0, 4, false);

await eda.pcb_Document.save();
const drcPassed = await eda.pcb_Drc.check(true, false, false);
await eda.pcb_Document.save();
return {
  outline: outline.getState_PrimitiveId(),
  droppedOutline: dropped,
  top: top && top.getState_PrimitiveId(),
  bottom: bottom && bottom.getState_PrimitiveId(),
  copperRemoved: removed,
  drcPassed: drcPassed
};
"""


def rounded_rect_src(w_mm, h_mm, r_mm, inset_mm=0.0, seg=16):
    """圆角矩形闭合路径（mil）。inset_mm 为四周内缩量。"""
    W = (w_mm - 2 * inset_mm) / MM_PER_MIL
    H = (h_mm - 2 * inset_mm) / MM_PER_MIL
    I = inset_mm / MM_PER_MIL
    R = max(r_mm / MM_PER_MIL - I, 0.0)
    centers = [(I + R, I + R, 180, 270),
               (I + W - R, I + R, 270, 360),
               (I + W - R, I + H - R, 0, 90),
               (I + R, I + H - R, 90, 180)]
    pts = []
    for cx, cy, a0, a1 in centers:
        for i in range(seg + 1):
            a = math.radians(a0 + (a1 - a0) * i / seg)
            pts.append((round(cx + R * math.cos(a), 3), round(cy + R * math.sin(a), 3)))
    pts.append(pts[0])
    out = []
    for i, (x, y) in enumerate(pts):
        out += [str(x), str(y)]
        if i + 1 < len(pts):
            out.append("'L'")
    return "[" + ",".join(out) + "]"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--width", type=float, default=100.0)
    p.add_argument("--height", type=float, default=70.0)
    p.add_argument("--corner", type=float, default=2.0, help="四角半径")
    p.add_argument("--inset", type=float, default=0.3, help="铺铜内缩")
    p.add_argument("--outline-width-mm", type=float, default=0.1)
    p.add_argument("-o", "--out", default="eda_frame.js")
    a = p.parse_args()

    js = (JS.replace("__OUTLINE__", rounded_rect_src(a.width, a.height, a.corner, 0.0))
            .replace("__COPPER__", rounded_rect_src(a.width, a.height, a.corner, a.inset))
            .replace("__OLW__", str(round(a.outline_width_mm / MM_PER_MIL, 3))))
    Path(a.out).write_text(js, encoding="utf-8")
    print("板框 %.1f × %.1f R%.1f，铺铜内缩 %.2f → %s" % (a.width, a.height, a.corner, a.inset, a.out))


if __name__ == "__main__":
    main()
