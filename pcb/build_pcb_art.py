"""PCB 丝印艺术板公共库。

轮廓渲染成位图、导出 PNG / SVG / DXF / Gerber、底面镜像、装饰图形。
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


def save_dxf(paths, filename, layer="SILKSCREEN"):
    out = [
        "0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1015",
        "9", "$INSUNITS", "70", "4", "9", "$MEASUREMENT", "70", "1",
        "0", "ENDSEC",
        "0", "SECTION", "2", "TABLES",
        "0", "TABLE", "2", "LTYPE", "70", "1",
        "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid line", "72", "65", "73", "0", "40", "0",
        "0", "ENDTAB",
        "0", "TABLE", "2", "LAYER", "70", "1",
        "0", "LAYER", "2", layer, "70", "0", "62", "7", "6", "CONTINUOUS",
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
                    "0", "HATCH", "100", "AcDbEntity", "8", layer,
                    "100", "AcDbHatch", "10", "0", "20", "0", "30", "0",
                    "2", "SOLID", "70", "1", "75", "1", "76", "0",
                    "90", "1", "92", "0", "93", str(len(contour["points"])), "72", "0", "73", "1",
                ])
                for x, y in contour["points"]:
                    out.extend(["10", f"{x:.5f}", "20", f"{y:.5f}"])
        elif item.get("filled"):
            out.extend([
                "0", "HATCH", "100", "AcDbEntity", "8", layer,
                "100", "AcDbHatch", "10", "0", "20", "0", "30", "0",
                "2", "SOLID", "70", "1", "75", "1", "76", "0",
                "90", "1", "92", "0", "93", str(len(item["points"])), "72", "0", "73", "1",
            ])
            for x, y in item["points"]:
                out.extend(["10", f"{x:.5f}", "20", f"{y:.5f}"])
        else:
            out.extend([
                "0", "LWPOLYLINE", "100", "AcDbEntity", "8", layer,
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


def board_outline(radius=2.0, width=0.10):
    """板框：贴板边内缩半个线宽的闭合圆角矩形，供外形切割层使用。"""
    inset = width / 2
    return {
        "points": rounded_rect(
            inset, inset, BOARD_MM[0] - 2 * inset, BOARD_MM[1] - 2 * inset, radius
        ),
        "closed": True,
        "filled": False,
        "width": width,
        "group": "outline",
    }


def _gx(value):
    return f"{round(value * 1_000_000)}"


def _gerber_region(lines, points):
    if len(points) < 3:
        return
    x0, y0 = points[0]
    lines.append("G36*")
    lines.append(f"X{_gx(x0)}Y{_gx(y0)}D02*")
    for x, y in points[1:]:
        lines.append(f"X{_gx(x)}Y{_gx(y)}D01*")
    lines.append(f"X{_gx(x0)}Y{_gx(y0)}D01*")
    lines.append("G37*")


def _gerber_header(function):
    return [
        "%TF.GenerationSoftware,pcb-art,1.0*%",
        f"%TF.FileFunction,{function}*%",
        "%TF.FilePolarity,Positive*%",
        "%FSLAX46Y46*%",
        "%MOMM*%",
        "%LPD*%",
        "G01*",
    ]


def save_gerber(paths, filename, function):
    """把轮廓导出成 Gerber RS-274X（毫米、4.6 精度）。

    填充区走 G36/G37 区域：偶数层级先铺黑，奇数层级用 LPC 挖空；
    装饰线走带圆形孔径的 D01 描边。顺序必须是「实心 → 挖孔 → 描边」。
    """
    darks, holes, strokes = [], [], []
    for item in paths:
        if "contours" in item:
            for contour in item["contours"]:
                (darks if contour["depth"] % 2 == 0 else holes).append(contour["points"])
        elif item.get("filled"):
            darks.append(item["points"])
        else:
            strokes.append(item)

    body = []
    for points in darks:
        _gerber_region(body, points)
    if holes:
        body.append("%LPC*%")
        for points in holes:
            _gerber_region(body, points)
        body.append("%LPD*%")

    apertures, codes = [], {}
    for item in strokes:
        key = round(item["width"], 4)
        if key not in codes:
            code = 10 + len(codes)
            codes[key] = code
            apertures.append(f"%ADD{code}C,{key:.4f}*%")
    for item in strokes:
        points = item["points"]
        if len(points) < 2:
            continue
        body.append(f"D{codes[round(item['width'], 4)]}*")
        x0, y0 = points[0]
        body.append(f"X{_gx(x0)}Y{_gx(y0)}D02*")
        for x, y in points[1:]:
            body.append(f"X{_gx(x)}Y{_gx(y)}D01*")
        if item["closed"]:
            body.append(f"X{_gx(x0)}Y{_gx(y0)}D01*")

    lines = _gerber_header(function)
    lines.extend(apertures)
    lines.extend(body)
    lines.append("M02*")
    (ROOT / filename).write_text("\n".join(lines), encoding="utf-8")


def save_gerber_profile(filename, radius=2.0, width=0.10):
    """外形层：一条 0.10 mm 的闭合圆角矩形，工厂按它的中心线切割。"""
    outline = board_outline(radius, width)
    points = outline["points"]
    x0, y0 = points[0]
    lines = _gerber_header("Profile,NP")
    lines.append(f"%ADD10C,{width:.6f}*%")
    lines.append("D10*")
    lines.append(f"X{_gx(x0)}Y{_gx(y0)}D02*")
    for x, y in points[1:]:
        lines.append(f"X{_gx(x)}Y{_gx(y)}D01*")
    lines.append(f"X{_gx(x0)}Y{_gx(y0)}D01*")
    lines.append("M02*")
    (ROOT / filename).write_text("\n".join(lines), encoding="utf-8")


def save_gerber_pour(filename, function, inset=0.30, radius=2.0):
    """整板铜皮。艺术板不看铜，但下单系统认层数，铺满最省事。"""
    points = rounded_rect(
        inset, inset, BOARD_MM[0] - 2 * inset, BOARD_MM[1] - 2 * inset, radius
    )
    body = []
    _gerber_region(body, points)
    lines = _gerber_header(function)
    lines.extend(body)
    lines.append("M02*")
    (ROOT / filename).write_text("\n".join(lines), encoding="utf-8")
