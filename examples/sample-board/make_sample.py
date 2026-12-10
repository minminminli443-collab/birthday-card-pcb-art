
# -*- coding: utf-8 -*-
"""生成示例板的 1-bit 排版图与 Gerber（100 × 70 mm、双面丝印、无电路）。

图形是自己画的抽象花枝，不涉及任何第三方素材。
"""
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

MM = 15.748031496  # 400 dpi: px / mm
W_MM, H_MM = 100.0, 70.0
W_PX, H_PX = round(W_MM * MM), round(H_MM * MM)
SS = 4  # 超采样
LW = 0.40  # 丝印线宽 mm


def bez(p0, c1, c2, p1, n=200):
    return [((1-t)**3*p0[0] + 3*(1-t)**2*t*c1[0] + 3*(1-t)*t*t*c2[0] + t**3*p1[0],
             (1-t)**3*p0[1] + 3*(1-t)**2*t*c1[1] + 3*(1-t)*t*t*c2[1] + t**3*p1[1])
            for t in (i/n for i in range(n + 1))]


def star_pts(cx, cy, r, inner=0.44, n=5):
    pts = [(cx + (r if i % 2 == 0 else r*inner) * math.cos(-math.pi/2 + i*math.pi/n),
            cy + (r if i % 2 == 0 else r*inner) * math.sin(-math.pi/2 + i*math.pi/n)) for i in range(n*2)]
    return pts + [pts[0]]


def leaf(pen, base, tip, bulge=0.22, n=120):
    """两段对称弧组成一片叶子（闭合）。"""
    (x0, y0), (x1, y1) = base, tip
    mx, my = (x0+x1)/2, (y0+y1)/2
    dx, dy = x1-x0, y1-y0
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy/L, dx/L
    k = bulge * L
    a = (mx + nx*k, my + ny*k)
    b = (mx - nx*k, my - ny*k)
    pts = bez(base, a, a, tip, n//2)[:-1] + bez(tip, b, b, base, n//2)
    pen.line(pts)


class Pen:
    """按毫米坐标画线，内部换算成超采样像素。"""

    def __init__(self, w_mm=W_MM, h_mm=H_MM):
        self.img = Image.new("L", (int(w_mm*MM*SS), int(h_mm*MM*SS)), 0)
        self.d = ImageDraw.Draw(self.img)
        self.k = MM * SS

    def line(self, pts, width_mm=LW):
        p = [(x*self.k, y*self.k) for x, y in pts]
        self.d.line(p, fill=255, width=max(1, int(round(width_mm*self.k))), joint="curve")

    def circle(self, cx, cy, r, width_mm=LW):
        self.d.ellipse([((cx-r)*self.k, (cy-r)*self.k), ((cx+r)*self.k, (cy+r)*self.k)],
                       outline=255, width=max(1, int(round(width_mm*self.k))))

    def filled(self, pts):
        self.d.polygon([(x*self.k, y*self.k) for x, y in pts], fill=255)

    def rounded_rect(self, x0, y0, x1, y1, r, width_mm=LW):
        seg = 60
        pts = []
        for cx, cy, a0 in [(x0+r, y0+r, 180), (x1-r, y0+r, 270), (x1-r, y1-r, 0), (x0+r, y1-r, 90)]:
            for i in range(seg + 1):
                a = math.radians(a0 + 90*i/seg)
                pts.append((cx + r*math.cos(a), cy + r*math.sin(a)))
        pts.append(pts[0])
        self.line(pts, width_mm)

    def bitmap(self):
        small = self.img.resize((W_PX, H_PX), Image.LANCZOS)
        return (np.array(small) > 110)


def flower(pen, cx, cy, r, petals=6):
    for i in range(petals):
        a = i * 2 * math.pi / petals
        pen.circle(cx + r*1.06*math.cos(a), cy + r*1.06*math.sin(a), r*0.52)
    pen.circle(cx, cy, r*0.26)


def front():
    p = Pen()
    p.rounded_rect(2.5, 2.5, W_MM-2.5, H_MM-2.5, 4.0)
    p.line(bez((17, 57), (23, 43), (30, 38), (38, 30)))
    p.line(bez((38, 30), (43, 25), (47, 22), (50, 21)))
    leaf(p, (22, 50), (30, 40))
    leaf(p, (31, 38), (39, 30))
    flower(p, 55, 20, 7.4)
    p.line(star_pts(82, 37, 8.4))
    p.line(star_pts(24, 26, 5.2))
    p.line([(14 + 72*i/240, 60 + 2.0*math.sin(i/240*4*math.pi)) for i in range(241)])
    return p.bitmap()


def back():
    p = Pen()
    p.rounded_rect(2.5, 2.5, W_MM-2.5, H_MM-2.5, 4.0)
    flower(p, 50, 31, 11.5)
    p.line(star_pts(16, 42, 6.4))
    p.line(star_pts(83, 20, 7.0))
    p.line(bez((15, 55), (30, 50), (40, 57), (52, 53)))
    p.line(bez((52, 53), (63, 49), (71, 55), (86, 51)))
    return p.bitmap()


def contours(mask, eps_mm=0.05, min_area=2.0):
    """提取轮廓，按面积从大到小排序返回（偶数层填、奇数层挖）。

    顺序很关键：大的先画、小的后画。否则一个外轮廓的大内孔会把先前
    画好的小图形整片擦掉。
    """
    ink = (mask.astype(np.uint8)) * 255
    cnts, hier = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    hier = hier[0]
    items = []
    for i, c in enumerate(cnts):
        area = abs(cv2.contourArea(c))
        if area < min_area:
            continue
        ap = cv2.approxPolyDP(c, eps_mm * MM, True)
        if len(ap) < 3:
            continue
        depth, par = 0, hier[i][3]
        while par != -1:
            depth += 1
            par = hier[par][3]
        ring = [(pt[0][0] / MM, (H_PX - pt[0][1]) / MM) for pt in ap]
        items.append((area, depth % 2 == 0, ring))
    items.sort(key=lambda t: -t[0])
    return [(ring, is_outer) for _, is_outer, ring in items]


def gerber_regions(mask, mirror_x=False):
    """把位图写成 Gerber 区域（G36/G37），孔用 %LPC*% 挖。"""
    lines = ["%FSLAX46Y46*%", "%MOMM*%", "G75*", "%LPD*%"]
    for ring, is_outer in contours(mask):
        pts = [((W_MM - x) if mirror_x else x, y) for x, y in ring]
        lines.append("%LPD*%" if is_outer else "%LPC*%")
        lines.append("G36*")
        lines.append("G01X%dY%dD02*" % (round(pts[0][0]*1e6), round(pts[0][1]*1e6)))
        for x, y in pts[1:]:
            lines.append("G01X%dY%dD01*" % (round(x*1e6), round(y*1e6)))
        lines.append("G01X%dY%dD01*" % (round(pts[0][0]*1e6), round(pts[0][1]*1e6)))
        lines.append("G37*")
    lines += ["%LPD*%", "M02*"]
    return "\n".join(lines) + "\n"


def gerber_copper(inset=0.3, r=4.0):
    p = Pen()
    pts = []
    seg = 80
    x0, y0, x1, y1 = inset, inset, W_MM-inset, H_MM-inset
    rr = max(r - inset, 0.5)
    for cx, cy, a0 in [(x0+rr, y0+rr, 180), (x1-rr, y0+rr, 270), (x1-rr, y1-rr, 0), (x0+rr, y1-rr, 90)]:
        for i in range(seg + 1):
            a = math.radians(a0 + 90*i/seg)
            pts.append((cx + rr*math.cos(a), cy + rr*math.sin(a)))
    lines = ["%FSLAX46Y46*%", "%MOMM*%", "G75*", "%LPD*%", "G36*",
             "G01X%dY%dD02*" % (round(pts[0][0]*1e6), round(pts[0][1]*1e6))]
    for x, y in pts[1:]:
        lines.append("G01X%dY%dD01*" % (round(x*1e6), round(y*1e6)))
    lines += ["G01X%dY%dD01*" % (round(pts[0][0]*1e6), round(pts[0][1]*1e6)), "G37*", "M02*"]
    return "\n".join(lines) + "\n"


def gerber_outline(width_mm=0.1, r=2.0):
    seg = 80
    pts = []
    for cx, cy, a0 in [(r, r, 180), (W_MM-r, r, 270), (W_MM-r, H_MM-r, 0), (r, H_MM-r, 90)]:
        for i in range(seg + 1):
            a = math.radians(a0 + 90*i/seg)
            pts.append((cx + r*math.cos(a), cy + r*math.sin(a)))
    pts.append(pts[0])
    lines = ["%FSLAX46Y46*%", "%MOMM*%", "G75*", "%ADD10C," + ("%.6f" % width_mm) + "*%", "G54D10*",
             "G01X%dY%dD02*" % (round(pts[0][0]*1e6), round(pts[0][1]*1e6))]
    for x, y in pts[1:]:
        lines.append("G01X%dY%dD01*" % (round(x*1e6), round(y*1e6)))
    lines.append("M02*")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    out = Path("gerber")
    out.mkdir(exist_ok=True)
    f, b = front(), back()
    Image.fromarray((~f).astype(np.uint8)*255).save("front_1bit.png")
    Image.fromarray((~b).astype(np.uint8)*255).save("back_1bit.png")
    files = {
        "art-F_Silkscreen.gto": gerber_regions(f),
        "art-B_Silkscreen.gbo": gerber_regions(b, mirror_x=True),
        "art-F_Cu.gtl": gerber_copper(),
        "art-B_Cu.gbl": gerber_copper(),
        "art-Edge_Cuts.gm1": gerber_outline(),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8")
    print("front ink %.4f%%  back ink %.4f%%" % (f.mean()*100, b.mean()*100))
    for name, text in files.items():
        print("  %-24s %6d bytes" % (name, len(text)))
