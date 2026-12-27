"""Draw the liner maps in millimetres. Run with Python, Pillow and NumPy."""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from liner_sheet import RECT, SIZE, SWATCHES


PAINT = {
    "edge": ("#475764", 161), "base": ("#8195a5", 158), "light": ("#a9bbc8", 151),
    "blue": ("#5f7588", 164), "black": ("#222e38", 185), "brass": ("#c9a16b", 109),
    "silver": ("#c9d3d8", 100), "green": ("#99a381", 128), "slate": ("#657988", 152),
    "amber": ("#efb65b", 149), "rubber": ("#353e46", 200), "steel": ("#687683", 111),
    "bone": ("#e1e6de", 151), "collar": ("#87663e", 124), "glint": ("#e2c994", 102),
    "bay": ("#656b70", 167), "rib": ("#787f85", 158), "inset": ("#494f54", 170),
    "shadow": ("#354552", 183), "seat": ("#536776", 162), "rim": ("#93a8b8", 151),
    "hole": ("#15232b", 211), "lip": ("#b5c5ce", 154), "deep": ("#324655", 176),
}
SCHEMES = {"grey": (.95, 1, 1.035), "blue-grey": (.83, 1.022, 1.14)}
EXPOSURE = {
    "roof": .69, "frame": .80, "rack": .85, "door": .78, "well door": .78,
    "brass": 1, "green": 1, "rib": 1.06, "steel": .89, "silver": .95, "guard": .96,
}


def coat(color, key):
    r, g, b = color.transpose(2, 0, 1)
    neutral = (r < b+10) & (g < b+12)
    tint = np.array(SCHEMES[args.scheme], dtype=np.float32)
    value = .2126*r + .7152*g + .0722*b
    color[neutral] = value[neutral, None]*tint
    color *= EXPOSURE.get(key, .73)


class Panel:
    def __init__(self, key, width, height, shade):
        self.key, self.w, self.h = key, width, height
        _, _, w, h = RECT[key]
        self.scale = min(4, 8192 // max(w, h))
        self.size = w, h
        self.sx, self.sy = w * self.scale / width, h * self.scale / height
        size = w * self.scale, h * self.scale
        self.color = Image.new("RGB", size, PAINT[shade][0])
        self.surface = Image.new("LA", size, (128, PAINT[shade][1]))
        self.shade = Image.new("L", size)
        self.layers = [ImageDraw.Draw(i) for i in (self.color, self.surface)]

    def draw(self, method, points, color, height, **options):
        if color == "ao":
            getattr(ImageDraw.Draw(self.shade), method)(points, fill=height, **options)
            return
        rgb, rough = PAINT[color]
        getattr(self.layers[0], method)(points, fill=rgb, **options)
        if height is not None:
            getattr(self.layers[1], method)(points, fill=(height, rough), **options)

    def box(self, x, y, w, h, color, height=128, radius=0):
        p = (round((x-w/2)*self.sx), round((y-h/2)*self.sy),
             round((x+w/2)*self.sx), round((y+h/2)*self.sy))
        self.draw("rounded_rectangle", p, color, height, radius=round(radius*min(self.sx, self.sy)))

    def disc(self, x, y, r, color, height=128):
        self.draw("ellipse", ((x-r)*self.sx, (y-r)*self.sy, (x+r)*self.sx, (y+r)*self.sy), color, height)

    def bolt(self, x, y, r=27):
        self.disc(x, y, r*1.1, "rim", 129)
        self.disc(x, y, r, "seat", 108)
        self.disc(x, y, r*.73, "lip", 146)
        self.disc(x, y, r*.29, "edge", 120)

    def corners(self, x, y, w, h, r):
        for i in (-1, 1):
            for j in (-1, 1):
                self.bolt(x+i*w/2, y+j*h/2, r)

    def recess(self, x, y, w, h, r, color="slate", line=13):
        s = line * args.lines
        self.box(x, y+line*.45, w+line, h+line, "rim", 135, r+line*.4)
        self.box(x, y, w, h, "shadow", 93, r)
        self.box(x, y+line*.45, w-2*s, h-2*s, color, 114, max(0, r-s))

    def plate(self, x, y, w, h, color="base", line=12, rad=34):
        self.box(x, y, w, h, "ao", 80, rad)
        s = line * args.lines
        self.box(x, y+line*.55, w, h, "black", 96, rad)
        self.box(x, y, w-2*s, h-2*s, "lip", 159, rad*.86)
        self.box(x, y+line*.25, w-3*s, h-3*s, color, 151, rad*.78)

    def port(self, x, y, r, key="amber"):
        for scale, c, z in ((1, "black", 96), (.92, "steel", 154), (.79, "light", 168),
                            (.69, "rubber", 116), (.6, "hole", 75), (.42, "deep", 91)):
            self.disc(x, y, r*scale, c, z)
        for a in (0, 2.094, 4.189):
            self.disc(x+.27*r*math.cos(a), y+.27*r*math.sin(a), r*.08, "brass", 138)
        self.box(x, y-r*.795, r*.14, r*.29, key, None)

    def field(self, x, y, w, h, color="slate"):
        self.recess(x, y, w, h, min(88, h*.2), color, 15)
        self.corners(x, y, w-128, h-113, 22)

    def loom(self, points, diameter=42):
        for extra, color, height in ((24, "ao", 90), (12, "edge", 110), (0, "green", 154), (-diameter*.78, "lip", 165)):
            path = [(round(x*self.sx), round(y*self.sy)) for x, y in points]
            self.draw("line", path, color, height, width=round((diameter+extra)*min(self.sx, self.sy)), joint="curve")

    def lamp(self, x, y):
        self.loom([(x, y-311), (x, y-85)], 36)
        self.disc(x, y-311, 54, "rubber", 82)
        self.disc(x, y-311, 42, "steel", 154)
        self.disc(x, y-311, 27, "edge", 126)
        self.box(x, y-194, 100, 41, "rim", 178, 9)
        for u in (x-35, x+35):
            self.bolt(u, y-194, 12)
        self.plate(x, y, 420, 230, "base", 9, 32)
        self.corners(x, y, 354, 163, 15)
        self.recess(x, y, 301, 157, 34, "rubber", 7)
        self.box(x, y, 271, 130, "bone", 162, 22)
        for u in (x-60, x+60):
            self.box(u, y, 16, 159, "steel", 181, 5)

    def finish(self, sheets):
        w, h = self.size
        def raster(im):
            return np.asarray(im.resize(self.size, Image.Resampling.LANCZOS), np.float32)

        hmap, rough = [raster(i) for i in self.surface.split()]
        bevel = Image.fromarray(hmap.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.58))
        dy, dx = np.gradient(np.asarray(bevel, np.float32))
        normal = np.stack((-dx, dy, np.full_like(dx, 32)), axis=2)
        normal /= np.linalg.norm(normal, axis=2, keepdims=True)
        shade = self.shade.resize((w, h), Image.Resampling.LANCZOS)
        ao = np.asarray(shade.filter(ImageFilter.GaussianBlur(max(1, 36*w/self.w))), np.float32)
        fine = np.asarray(shade, np.float32)
        color = raster(self.color) * (1-(ao-.85*fine).clip(0)/250)[:, :, None]
        coat(color, self.key)
        if self.key == "roof":
            yy, xx = np.indices((h, w), dtype=np.float32)
            x = (xx+.5)*self.w/w
            t = ((yy+.5)*self.h/h-990)/39
            line = (x > 4651) & (abs(t) < .96)
            radial = t[line]
            profile = np.sqrt(1-radial**2)
            color[line] *= (.58+.51*profile-.14*radial)[:, None]
            normal[line, 1] = -radial
            normal[line, 2] = profile
            normal[line] /= np.linalg.norm(normal[line], axis=1, keepdims=True)
        if self.key in ("wall", "roof", "main roof", "nose wall", "nose roof", "end"):
            yy, xx = np.indices((h, w), dtype=np.float32)
            distance = np.minimum(np.minimum(xx, w-xx), np.minimum(yy, h-yy))
            color *= (1-.17*np.exp(-distance/18))[:, :, None]
        grain = rng.normal(0, 1, (h, w)).astype(np.float32)
        wear = args.wear * (grain * 2 + (1-normal[:, :, 2])*42*(grain+.6))
        color += wear[:, :, None]
        rough += args.wear * grain * 5
        x, y = RECT[self.key][:2]
        border = 4
        for sheet, data in zip(sheets, (color, (normal+1)*127.5, rough)):
            pad = [(border, border)]*2 + [(0, 0)]*(data.ndim-2)
            img = Image.fromarray(np.pad(np.rint(data).clip(0, 255).astype(np.uint8), pad, mode="edge"))
            sheet.paste(img, (x-border, y-border))


FIELDS = ((660, 872), (1800, 938), (3000, 938), (4200, 938),
          (5400, 938), (6600, 938), (7800, 938), (8720, 437))


def ceiling():
    p = Panel("roof", 9200, 3480, "base")
    for side in (-1, 1):
        for x, w in FIELDS:
            p.field(x, 1740+side*1180, w, 734, "blue")
            if x < 2200 or x > 7000:
                p.field(x, 1740+side*438, 630 if x == 1800 else w, 513)
        y = 1740+side*426
        p.plate(4600, y, 4800, 520, "base", 16, 65)
        for x in (3000, 4200, 5400, 6600):
            p.corners(x, y, 507 if x in (4200, 6600) else 752, 363, 22)
    p.loom([(4600, 1690), (4600, 1080)], 48)
    p.loom([(4600, 1100), (4600, 1056), (4651, 990), (9200, 990)], 78)
    for x in (4920, 6120, 7320, 8520, 9030):
        p.box(x, 990, 118, 110, "rubber", 152, 13)
        p.box(x, 990, 72, 108, "steel", 175, 7)
        p.box(x, 952, 68, 18, "lip", 183)
    p.box(4600, 1140, 112, 74, "steel", 172, 9)
    p.box(4600, 1140, 115, 35, "brass", 179, 6)
    return p


def wall():
    p = Panel("wall", 9200, 2720, "base")
    for x, w in FIELDS:
        p.field(x, 428, w, 475)
        p.field(x, 1276, w, 838, "blue")
        if x in (1800, 6600):
            p.lamp(x, 1365)
        if x not in (1800, 3000, 6600, 7800):
            p.field(x, 2190, w, 324)
    return p


def bulkhead():
    p = Panel("end", 3480, 3240, "base")
    for side in (-1, 1):
        x = 1740+side*377
        p.field(x, 1510, 517, 2510)
        p.recess(x, 1510, 252, 2130, 112, "seat", 17)
        x = 1740+side*1110
        p.field(x, 1290, 524, 2120, "blue")
        p.plate(x, 1420, 415, 910, "base", 18, 48)
        p.corners(x, 1420, 274, 765, 23)
        p.recess(x, 1420, 194, 613, 55, "slate")
    return p


def beam():
    p = Panel("rack", 4800, 200, "rim")
    for y in (12, 188):
        p.box(2400, y, 4800, 17, "steel", 115)
    for x in (400, 1700, 3100, 4400):
        p.plate(x, 100, 188, 143, "steel", 9, 21)
        for dx in (-52, 52):
            p.bolt(x+dx, 100, 25)
    for x in (1940, 2860):
        for r, color, z in ((80, "black", 100), (70, "silver", 174), (58, "steel", 148),
                            (51, "hole", 65)):
            p.disc(x, 100, r, color, z)
        for dx in (-22, 22):
            p.box(x+dx, 100, 19, 67, "brass", 153, 4)
            p.box(x+dx, 100, 8, 48, "lip", 166)
    p.plate(2400, 100, 218, 161, "edge", 9, 36)
    p.port(2400, 100, 56, "silver")
    return p


def gear_doors():
    for key, length, height, spans in (
        ("nose door", 2840, 716, ((395, 425), (1170, 856), (2195, 892))),
        ("well door", 4740, 614, ((1335, 1680), (3405, 1680))),
    ):
        p = Panel(key, length, height, "slate")
        for x, w in spans:
            for y in (height*.25, height*.75):
                p.recess(x, y, w, 205, 50, "blue", 12)
                for u in (x-w/2+67, x+w/2-67):
                    for v in (y-48, y+48):
                        p.disc(u, v, 15, "shadow", 104)
                        p.disc(u, v, 10, "lip", 152)
                        p.box(u, v, 13, 4, "edge", 110)
        yield p


def main_well():
    p = Panel("retainer", 280, 190, "steel")
    p.plate(140, 95, 252, 157, "rim", 8, 23)
    for x in (70, 210):
        p.bolt(x, 95, 28)
    yield p
    p = Panel("guard", 4600, 100, "rib")
    p.box(2300, 50, 2420, 93, "shadow", 110)
    p.box(2300, 50, 2410, 73, "green", 156)
    p.box(2300, 21, 2400, 9, "lip", 166)
    for x in (1265, 3335):
        p.box(x, 50, 101, 100, "rubber", 160)
        p.box(x, 50, 57, 100, "brass", 172)
    yield p
    p = Panel("main roof", 4800, 1750, "base")
    for x, w in ((450, 678), (1650, 1220), (3150, 1220), (4350, 678)):
        p.field(x, 527, w, 831, "slate")
        p.field(x, 1283, w, 307, "blue")
    yield p
    p = Panel("main wall", 4800, 1360, "base")
    for x in (810, 3990):
        p.field(x, 650, 1220, 815, "slate")
        p.recess(x, 650, 805, 410, 109, "blue")
    p.recess(2400, 294, 1370, 301, 63, "seat", 14)
    p.corners(2400, 294, 1226, 179, 27)
    yield p
    p = Panel("inner wall", 4800, 640, "base")
    for x, w in ((800, 760), (2400, 1150), (4000, 760)):
        p.field(x, 330, w, 230)
    yield p
    for key in ("main end", "main aft"):
        p = Panel(key, 1390, 1830, "base")
        p.field(773, 1001, 822, 765)
        if key == "main end":
            p.lamp(773, 1094)
        else:
            p.plate(773, 1001, 588, 486, "base", 17, 59)
            p.corners(773, 1001, 451, 339, 25)
        yield p


def nose_well():
    p = Panel("nose roof", 2900, 1440, "base")
    for y in (412, 1028):
        p.field(1350, y, 1118, 381)
        p.field(2510, y, 509, 381, "blue")
    yield p
    p = Panel("nose wall", 2900, 1490, "base")
    p.field(1350, 845, 1028, 602, "blue")
    p.lamp(1350, 971)
    for x in (408, 2530):
        p.field(x, 834, 384, 441)
    yield p
    p = Panel("nose end", 1440, 1430, "base")
    p.field(720, 583, 1072, 683)
    for x in (456, 720, 984):
        p.recess(x, 583, 148, 406, 61, "seat", 15)
    yield p


def panels():
    yield ceiling()
    yield wall()
    yield bulkhead()
    yield beam()
    p = Panel("door", 9200, 1740, "slate")
    for x, w in FIELDS:
        for y in (404, 1260):
            p.field(x, y, w, 594, "seat")
    yield p
    p = Panel("frame", 80, 3000, "light")
    for x in (5, 75):
        p.box(x, 1500, 10, 3000, "rim", 105)
    for y in range(143, 3000, 455):
        p.bolt(40, y, 18)
    yield p
    p = Panel("shoe", 360, 156, "rim")
    p.recess(180, 78, 328, 125, 24, "steel", 8)
    for x in (50, 310):
        p.bolt(x, 78, 22)
    p.box(180, 78, 135, 71, "rubber", 153, 12)
    yield p
    yield from gear_doors()
    yield from main_well()
    yield from nose_well()


def paint():
    size = (SIZE,)*2
    sheets = (Image.new("RGB", size, "#435564"), Image.new("RGB", size, "#8080ff"),
              Image.new("L", size, 155))
    for key in SWATCHES:
        Panel(key, 150, 183, key).finish(sheets)
    for panel in panels():
        panel.finish(sheets)
    color, normal, roughness = sheets
    metal = Image.new("RGBA", size)
    metal.putalpha(Image.eval(roughness, lambda v: 255-v))
    for image, label in zip((color, normal, metal), ("b", "n", "m")):
        image.save(args.out / f"liner_{label}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--wear", type=float, default=.28)
    parser.add_argument("--lines", type=float, default=1.0)
    parser.add_argument("--scheme", choices=SCHEMES, default="blue-grey")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[2]/"export/textures")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(100)
    paint()
