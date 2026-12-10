"""三版风格的入口：提线 → 排版 → 矢量化 → 导出。

注意：本仓库不含角色线稿素材。运行前请把图片放进 assets/lineart/
（文件名见 STYLES 里的 left / right / back 字段），产物写到 provided-lineart/。
"""

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

import build_pcb_art as base

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "provided-lineart"
REFS = HERE.parent / "assets" / "lineart"
VERSIONS = ROOT / "versions"
CLEAN = ROOT / "clean"
PX_PER_MM = base.PX_PER_MM
W, H = base.W, base.H

STYLES = {
    "fine": {
        "folder": "01_灵动精线",
        "width": 0.20,
        "kernel": 3,
        "epsilon_mm": 0.06,
        "left": "left_1",
        "right": "right_1",
        "back": "back_cat",
        "left_box": (2, 4, 37, 62),
        "right_box": (59, 4, 39, 62),
        "back_box": (52, 14, 46, 36),
    },
    "bold": {
        "folder": "02_稳健粗线",
        "width": 0.30,
        "kernel": 5,
        "epsilon_mm": 0.08,
        "left": "left_2",
        "right": "right_2",
        "back": "back_snow",
        "left_box": (4, 4, 35, 62),
        "right_box": (60, 4, 36, 62),
        "back_box": (54, 4, 43, 62),
    },
    "ink": {
        "folder": "03_浓线游戏",
        "width": 0.30,
        "kernel": 5,
        "epsilon_mm": 0.08,
        "left": "left_3",
        "right": "right_2",
        "back": "back_game",
        "left_box": (2, 4, 37, 62),
        "right_box": (59, 4, 39, 62),
        "back_box": (53, 4, 44, 62),
    },
}


@lru_cache(maxsize=None)
def load_lineart(asset):
    CLEAN.mkdir(parents=True, exist_ok=True)
    cache = CLEAN / f"{asset}.png"
    if cache.exists():
        return 255 - cv2.imread(str(cache), cv2.IMREAD_GRAYSCALE)
    image = cv2.imread(str(REFS / f"{asset}.jpeg"), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(REFS / f"{asset}.jpeg")
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    ink = ((gray < 205) & (hsv[:, :, 1] < 95)).astype(np.uint8) * 255
    ink[round(height * 0.91):, round(width * 0.68):] = 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(ink)
    keep = np.where(stats[:, cv2.CC_STAT_AREA] >= 4)[0]
    keep = keep[keep != 0]
    ink = np.isin(labels, keep).astype(np.uint8) * 255
    ys, xs = np.where(ink > 0)
    if len(xs):
        x0 = max(0, int(xs.min()) - 12)
        x1 = min(width, int(xs.max()) + 13)
        y0 = max(0, int(ys.min()) - 12)
        y1 = min(height, int(ys.max()) + 13)
        ink = ink[y0:y1, x0:x1]
    Image.fromarray(255 - ink).save(cache)
    return ink


def lineart_contours(ink, epsilon_mm):
    found, hierarchy = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return []
    hierarchy = hierarchy[0]
    result = []
    for index, contour in enumerate(found):
        if cv2.contourArea(contour) < 3:
            continue
        depth = 0
        parent = int(hierarchy[index][3])
        while parent >= 0:
            depth += 1
            parent = int(hierarchy[parent][3])
        simplified = cv2.approxPolyDP(
            contour, epsilon_mm * PX_PER_MM, True
        ).reshape(-1, 2)
        if len(simplified) < 3:
            continue
        result.append({
            "points": [tuple(map(int, point)) for point in simplified],
            "depth": depth,
        })
    return result


def place_lineart(asset, box, width, group, kernel, epsilon_mm):
    ink = load_lineart(asset)
    x_mm, y_mm, w_mm, h_mm = box
    scale = min(w_mm * PX_PER_MM / ink.shape[1], h_mm * PX_PER_MM / ink.shape[0])
    target_w = max(1, round(ink.shape[1] * scale))
    target_h = max(1, round(ink.shape[0] * scale))
    offset_x = x_mm + (w_mm - target_w / PX_PER_MM) / 2
    offset_y = y_mm + (h_mm - target_h / PX_PER_MM) / 2
    resized = cv2.resize(ink, (target_w, target_h), interpolation=cv2.INTER_AREA)
    resized = np.where(resized > 127, 255, 0).astype(np.uint8)
    resized = cv2.morphologyEx(
        resized, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8), iterations=1
    )
    count, labels, stats, _ = cv2.connectedComponentsWithStats(resized)
    keep = [
        index
        for index in range(1, count)
        if stats[index, cv2.CC_STAT_AREA] >= 2
        and max(stats[index, cv2.CC_STAT_WIDTH], stats[index, cv2.CC_STAT_HEIGHT]) >= 2
    ]
    resized = np.isin(labels, keep).astype(np.uint8) * 255
    resized = cv2.dilate(resized, np.ones((kernel, kernel), np.uint8), iterations=1)
    shapes = lineart_contours(resized, epsilon_mm)
    return {
        "contours": [{
            "points": [
                (offset_x + x / PX_PER_MM, offset_y + y / PX_PER_MM)
                for x, y in shape["points"]
            ],
            "depth": shape["depth"],
        } for shape in shapes],
        "closed": True,
        "filled": True,
        "width": 0,
        "group": group,
    }


def decorations(side, width):
    paths = [{
        "points": base.rounded_rect(2.5, 2.5, 95, 65, 2.2),
        "closed": True,
        "filled": False,
        "width": width,
        "group": "border",
    }]
    stars = [(91, 10, 1.5), (7, 60, 1.2)] if side == "front" else [(10, 10, 1.5), (91, 60, 1.2)]
    for x, y, radius in stars:
        paths.append({
            "points": base.star(x, y, radius),
            "closed": True,
            "filled": False,
            "width": width,
            "group": "decor",
        })
    return paths


def make_board(style_key):
    style = STYLES[style_key]
    front = decorations("front", style["width"])
    front.append(place_lineart(
        style["left"], style["left_box"], style["width"], "left",
        style["kernel"], style["epsilon_mm"],
    ))
    front.append(place_lineart(
        style["right"], style["right_box"], style["width"], "right",
        style["kernel"], style["epsilon_mm"],
    ))
    back = decorations("back", style["width"])
    back.append(place_lineart(
        style["back"], style["back_box"], style["width"], style["back"],
        style["kernel"], style["epsilon_mm"],
    ))
    return front, back


def save_variant(style_key, front, back):
    style = STYLES[style_key]
    folder = VERSIONS / style["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    base.ROOT = folder
    back_mirror = base.mirrored(back)
    front_mask = base.render_mask(front)
    back_mask = base.render_mask(back)
    back_mirror_mask = cv2.flip(back_mask, 1)
    base.save_pngs(front_mask, "正面")
    base.save_pngs(back_mask, "背面")
    base.save_pngs(back_mirror_mask, "背面_底面镜像")
    base.save_svg(front, "正面.svg", style["width"])
    base.save_svg(back, "背面.svg", style["width"])
    base.save_svg(back_mirror, "背面_底面镜像.svg", style["width"])
    base.save_dxf(front, "正面.dxf")
    base.save_dxf(back, "背面.dxf")
    base.save_dxf(back_mirror, "背面_底面镜像.dxf")
    base.save_dxf([base.board_outline()], "板框.dxf", layer="EDGE")
    gerber = folder / "gerber"
    gerber.mkdir(parents=True, exist_ok=True)
    base.ROOT = gerber
    base.save_gerber(front, "art-F_Silkscreen.gto", "Legend,Top")
    base.save_gerber(back_mirror, "art-B_Silkscreen.gbo", "Legend,Bot")
    base.save_gerber_pour("art-F_Cu.gtl", "Copper,L1,Top")
    base.save_gerber_pour("art-B_Cu.gbl", "Copper,L2,Bot")
    base.save_gerber_profile("art-Edge_Cuts.gm1")
    base.ROOT = folder
    preview = Image.new("RGB", (2200, 900), "white")
    draw = ImageDraw.Draw(preview)
    for image, x, title in [
        (front_mask, 80, "FRONT"),
        (back_mirror_mask, 1160, "BACK / MIRRORED"),
    ]:
        panel = Image.fromarray(np.where(image == 0, 0, 255).astype(np.uint8))
        panel = panel.resize((960, 672), Image.Resampling.NEAREST)
        preview.paste(panel, (x, 140))
        draw.text((x, 70), title, fill="black")
        draw.text((x, 110), f'100 x 70 mm / 400 dpi / {style["width"]:.2f} mm', fill="black")
    preview.save(folder / "预览_正反面.png", dpi=(base.DPI, base.DPI))
    return front_mask, back_mirror_mask, folder


def save_comparison(rendered):
    canvas = Image.new("RGB", (2400, 2800), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((60, 35), "SILKSCREEN ART / 3 VERSIONS", fill="black")
    draw.text((60, 75), "100 x 70 mm / 400 dpi / pure black and white / no name labels", fill="black")
    for row, (key, front_mask, back_mask, _) in enumerate(rendered):
        style = STYLES[key]
        y = 145 + row * 850
        draw.text((60, y), f'{key.upper()}  line {style["width"]:.2f} mm  /  eps {style["epsilon_mm"]:.2f} mm', fill="black")
        for column, (mask, label) in enumerate([
            (front_mask, "FRONT"),
            (back_mask, "BACK - BOTTOM MIRROR"),
        ]):
            x = 60 + column * 1160
            panel = Image.fromarray(np.where(mask == 0, 0, 255).astype(np.uint8))
            panel = panel.resize((1050, 735), Image.Resampling.NEAREST)
            canvas.paste(panel, (x, y + 52))
            draw.text((x, y + 795), label, fill="black")
    canvas.save(ROOT / "三版对照.png", dpi=(base.DPI, base.DPI))


def main():
    rendered = []
    for key in STYLES:
        front, back = make_board(key)
        rendered.append((key, *save_variant(key, front, back)))
        print(f'{key}: generated {STYLES[key]["folder"]}')
    save_comparison(rendered)
    print(f"comparison: {ROOT / '三版对照.png'}")


if __name__ == "__main__":
    main()
