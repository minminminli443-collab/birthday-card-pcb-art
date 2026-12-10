"""PCB 丝印艺术板公共库。

轮廓渲染成位图、导出 PNG / SVG / DXF、底面镜像、装饰图形。
本模块不含任何素材，图源由调用方提供。
"""

from pathlib import Path
import math

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
BOARD_MM = (100.0, 70.0)
DPI = 400
PX_PER_MM = DPI / 25.4
W = round(BOARD_MM[0] * PX_PER_MM)
H = round(BOARD_MM[1] * PX_PER_MM)
STROKE_MM = 0.20


def rounded_rect(x, y, w, h, radius):
    points = []
    corners = [
        (x + w - radius, y + radius, -90),
        (x + w - radius, y + h - radius, 0),
        (x + radius, y + h - radius, 90),
        (x + radius, y + radius, 180),
    ]
    for cx, cy, start in corners:
        for angle in np.linspace(start, start + 90, 8):
            rad = math.radians(angle)
            points.append((cx + radius * math.cos(rad), cy + radius * math.sin(rad)))
    return points


def star(cx, cy, radius, inner=0.22):
    points = []
    for i in range(8):
        angle = -math.pi / 2 + i * math.pi / 4
        r = radius if i % 2 == 0 else radius * inner
        points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return points


def bezier(p0, p1, p2, p3, steps=28):
    points = []
    for t in np.linspace(0, 1, steps):
        u = 1 - t
        points.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
        ))
    return points


def decoration_paths(side, width=STROKE_MM):
    """边框 + 两颗星 + 一条弧线，纯几何，不依赖图片。"""
    paths = [{
        "points": rounded_rect(2.5, 2.5, 95, 65, 2.2),
        "closed": True,
        "filled": False,
        "width": width,
        "group": "border",
    }]
    if side == "front":
        paths.append({
            "points": bezier((5, 56), (25, 59.5), (62, 59.5), (82, 56)),
            "closed": False,
            "filled": False,
            "width": width,
            "group": "decor",
        })
        stars = [(89, 13, 2.0), (91, 30, 1.1), (87, 47, 1.7)]
    else:
        paths.append({
            "points": bezier((58, 64), (70, 66), (84, 66), (95, 63)),
            "closed": False,
            "filled": False,
            "width": width,
            "group": "decor",
        })
        stars = [(12, 52, 1.9), (21, 60, 1.0), (35, 51, 1.5)]
    for cx, cy, radius in stars:
        paths.append({
            "points": star(cx, cy, radius),
            "closed": True,
            "filled": False,
            "width": width,
            "group": "decor",
        })
    return paths


def render_mask(paths):
    """按毫米坐标画到 400 DPI 的位图上，返回 0=墨 / 255=白 的掩膜。"""
    mask = np.full((H, W), 255, np.uint8)
    for item in paths:
        if "contours" in item:
            for contour in sorted(item["contours"], key=lambda c: c["depth"]):
                points = np.array(
                    [(round(x * PX_PER_MM), round(y * PX_PER_MM)) for x, y in contour["points"]],
                    np.int32,
                )
                color = 0 if contour["depth"] % 2 == 0 else 255
                cv2.drawContours(mask, [points], -1, color, thickness=cv2.FILLED, lineType=cv2.LINE_8)
            continue
        points = np.array(
            [(round(x * PX_PER_MM), round(y * PX_PER_MM)) for x, y in item["points"]],
            np.int32,
        )
        if item.get("filled"):
            cv2.drawContours(mask, [points], -1, 0, thickness=cv2.FILLED, lineType=cv2.LINE_8)
        else:
            thickness = max(1, math.ceil(item["width"] * PX_PER_MM))
            cv2.polylines(mask, [points], item["closed"], 0, thickness=thickness, lineType=cv2.LINE_8)
    return mask


def save_pngs(mask, stem):
    white = Image.fromarray(np.where(mask == 0, 0, 255).astype(np.uint8)).convert("1")
    white.save(ROOT / f"{stem}_1bit_白底.png", dpi=(DPI, DPI), optimize=True)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[:, :, 3] = np.where(mask == 0, 255, 0)
    Image.fromarray(rgba, "RGBA").save(ROOT / f"{stem}_透明.png", dpi=(DPI, DPI), optimize=True)


def save_svg(paths, filename, stroke_width=STROKE_MM):
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="70mm" viewBox="0 0 100 70">',
        f'<g fill="none" stroke="#000" stroke-width="{stroke_width:.2f}" '
        'stroke-linecap="round" stroke-linejoin="round">',
    ]
    for item in paths:
        if "contours" in item:
            d = " ".join(
                "M " + " L ".join(f"{x:.4f},{y:.4f}" for x, y in contour["points"]) + " Z"
                for contour in item["contours"]
            )
            lines.append(f'<path d="{d}" fill="#000" fill-rule="evenodd" stroke="none"/>')
            continue
        d = "M " + " L ".join(f"{x:.4f},{y:.4f}" for x, y in item["points"])
        if item["closed"]:
            d += " Z"
        if item.get("filled"):
            lines.append(f'<path d="{d}" fill="#000" stroke="none"/>')
        else:
            lines.append(f'<path d="{d}" fill="none" stroke="#000" stroke-width="{item["width"]:.3f}"/>')
    lines.extend(["</g>", "</svg>"])
    (ROOT / filename).write_text("\n".join(lines), encoding="utf-8")


def save_dxf(paths, filename):
    out = [
        "0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1015",
        "9", "$INSUNITS", "70", "4", "9", "$MEASUREMENT", "70", "1",
        "0", "ENDSEC",
        "0", "SECTION", "2", "TABLES",
        "0", "TABLE", "2", "LTYPE", "70", "1",
        "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid line", "72", "65", "73", "0", "40", "0",
        "0", "ENDTAB",
        "0", "TABLE", "2", "LAYER", "70", "1",
        "0", "LAYER", "2", "SILKSCREEN", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "ENDTAB",
        "0", "ENDSEC",
        "0", "SECTION", "2", "BLOCKS", "0", "ENDSEC",
        "0", "SECTION", "2", "ENTITIES",
    ]
    for item in paths:
        if "contours" in item:
            for contour in item["contours"]:
                if contour["depth"] % 2:
                    continue
                out.extend([
                    "0", "HATCH", "100", "AcDbEntity", "8", "SILKSCREEN",
                    "100", "AcDbHatch", "10", "0", "20", "0", "30", "0",
                    "2", "SOLID", "70", "1", "75", "1", "76", "0",
                    "90", "1", "92", "0", "93", str(len(contour["points"])), "72", "0", "73", "1",
                ])
                for x, y in contour["points"]:
                    out.extend(["10", f"{x:.5f}", "20", f"{y:.5f}"])
        elif item.get("filled"):
            out.extend([
                "0", "HATCH", "100", "AcDbEntity", "8", "SILKSCREEN",
                "100", "AcDbHatch", "10", "0", "20", "0", "30", "0",
                "2", "SOLID", "70", "1", "75", "1", "76", "0",
                "90", "1", "92", "0", "93", str(len(item["points"])), "72", "0", "73", "1",
            ])
            for x, y in item["points"]:
                out.extend(["10", f"{x:.5f}", "20", f"{y:.5f}"])
        else:
            out.extend([
                "0", "LWPOLYLINE", "100", "AcDbEntity", "8", "SILKSCREEN",
                "100", "AcDbPolyline", "90", str(len(item["points"])),
                "70", "1" if item["closed"] else "0", "43", f'{item["width"]:.3f}',
            ])
            for x, y in item["points"]:
                out.extend(["10", f"{x:.5f}", "20", f"{y:.5f}"])
    out.extend(["0", "ENDSEC", "0", "EOF"])
    (ROOT / filename).write_text("\n".join(out), encoding="utf-8")


def mirrored(paths):
    """底面丝印用：x → 板宽 − x。"""
    result = []
    for item in paths:
        if "contours" in item:
            result.append({
                **item,
                "contours": [
                    {**contour, "points": [(BOARD_MM[0] - x, y) for x, y in contour["points"]]}
                    for contour in item["contours"]
                ],
            })
        else:
            result.append({**item, "points": [(BOARD_MM[0] - x, y) for x, y in item["points"]]})
    return result
