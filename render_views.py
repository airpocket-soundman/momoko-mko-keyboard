#!/usr/bin/env python3
"""Render MKO keyboard views from the KiCad design files.

Outputs (in this directory):
  pcb-3d.png          pseudo-3D isometric rendering (PIL)
  pcb-layers.png      KiCad-editor-style layer panels
  wiring-diagram.png  schematic-style wiring diagram (nets verified vs PCB)

Geometry is parsed from momoko-mko.kicad_pcb S-expressions; nothing is
hand-placed except annotation layout.
"""
import math
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "momoko-mko.kicad_pcb")

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONTM = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def font(size, bold=False, mono=False):
    return ImageFont.truetype(FONTM if mono else (FONTB if bold else FONT), size)


# ---------------------------------------------------------------- S-expr parse
def tokenize(s):
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c.isspace():
            i += 1
        elif c in "()":
            out.append(c); i += 1
        elif c == '"':
            j = i + 1; buf = []
            while j < n and s[j] != '"':
                if s[j] == "\\" and j + 1 < n:
                    j += 1
                buf.append(s[j]); j += 1
            out.append('"' + "".join(buf) + '"'); i = j + 1
        else:
            j = i
            while j < n and not s[j].isspace() and s[j] not in "()":
                j += 1
            out.append(s[i:j]); i = j
    return out


def parse(tokens):
    pos = 0
    def rec():
        nonlocal pos
        t = tokens[pos]; pos += 1
        if t == "(":
            lst = []
            while tokens[pos] != ")":
                lst.append(rec())
            pos += 1
            return lst
        if t.startswith('"'):
            return t[1:-1]
        try:
            return float(t) if re.fullmatch(r"-?\d+\.\d+|-?\d+\.|-?\.\d+", t) else int(t)
        except ValueError:
            return t
    return rec()


def children(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def child(node, name):
    cs = children(node, name)
    return cs[0] if cs else None


# ---------------------------------------------------------------- extract model
class Board:
    def __init__(self, path):
        root = parse(tokenize(open(path).read()))
        self.nets = {c[1]: c[2] for c in children(root, "net") if len(c) > 2}
        self.outline = []          # ordered polygon points
        pts = []
        for gl in children(root, "gr_line"):
            layer = child(gl, "layer")[1]
            if layer == "Edge.Cuts":
                s, e = child(gl, "start"), child(gl, "end")
                pts.append(((s[1], s[2]), (e[1], e[2])))
        # chain segments into a polygon
        poly = [pts[0][0], pts[0][1]]
        rest = pts[1:]
        while rest:
            for i, (a, b) in enumerate(rest):
                if a == poly[-1]:
                    poly.append(b); rest.pop(i); break
                if b == poly[-1]:
                    poly.append(a); rest.pop(i); break
            else:
                break
        if poly[0] == poly[-1]:
            poly.pop()
        self.outline = poly
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        self.minx, self.maxx, self.miny, self.maxy = min(xs), max(xs), min(ys), max(ys)
        self.w, self.h = self.maxx - self.minx, self.maxy - self.miny

        self.segments = []  # (x1,y1,x2,y2,width,layer,netname)
        for sg in children(root, "segment"):
            s, e = child(sg, "start"), child(sg, "end")
            self.segments.append((s[1], s[2], e[1], e[2],
                                  child(sg, "width")[1], child(sg, "layer")[1],
                                  self.nets.get(child(sg, "net")[1], "")))
        self.vias = []      # (x,y,size,drill,netname)
        for v in children(root, "via"):
            at = child(v, "at")
            self.vias.append((at[1], at[2], child(v, "size")[1],
                              child(v, "drill")[1],
                              self.nets.get(child(v, "net")[1], "")))
        self.zones = []     # (layer, netname, polygon)
        for z in children(root, "zone"):
            poly_node = child(child(z, "polygon"), "pts")
            zp = [(xy[1], xy[2]) for xy in children(poly_node, "xy")]
            self.zones.append((child(z, "layer")[1],
                               child(z, "net_name")[1], zp))
        self.gr_texts = []  # (text,x,y,layer,size)
        for gt in children(root, "gr_text"):
            at = child(gt, "at")
            sz = child(child(child(gt, "effects"), "font"), "size")
            self.gr_texts.append((gt[1], at[1], at[2], child(gt, "layer")[1], sz[1]))

        self.footprints = []  # dicts
        for fp in children(root, "footprint"):
            at = child(fp, "at")
            fx, fy = at[1], at[2]
            ref = val = ""
            texts, rects, pads = [], [], []
            for prop in children(fp, "property"):
                pat = child(prop, "at")
                lay = child(prop, "layer")[1]
                if prop[1] == "Reference":
                    ref = prop[2]
                if prop[1] == "Value":
                    val = prop[2]
                if lay.endswith("SilkS"):
                    sz = child(child(child(prop, "effects"), "font"), "size")
                    texts.append((prop[2], fx + pat[1], fy + pat[2], lay, sz[1]))
            for ft in children(fp, "fp_text"):
                fat = child(ft, "at")
                lay = child(ft, "layer")[1]
                if lay.endswith("SilkS"):
                    sz = child(child(child(ft, "effects"), "font"), "size")
                    texts.append((ft[2], fx + fat[1], fy + fat[2], lay, sz[1]))
            for fr in children(fp, "fp_rect"):
                s, e = child(fr, "start"), child(fr, "end")
                rects.append((fx + s[1], fy + s[2], fx + e[1], fy + e[2],
                              child(fr, "layer")[1]))
            for pd in children(fp, "pad"):
                pat = child(pd, "at"); size = child(pd, "size")
                drill = child(pd, "drill")
                net = child(pd, "net")
                layers = child(pd, "layers")[1:]
                pads.append(dict(
                    name=pd[1], type=pd[2], shape=pd[3],
                    x=fx + pat[1], y=fy + pat[2],
                    w=size[1], h=size[2],
                    drill=drill[1] if drill else None,
                    layers=layers,
                    net=net[2] if net and len(net) > 2 else ""))
            self.footprints.append(dict(name=fp[1], ref=ref, value=val,
                                        x=fx, y=fy, layer=child(fp, "layer")[1],
                                        texts=texts, rects=rects, pads=pads))

    def net_members(self, netname):
        out = []
        for fp in self.footprints:
            for p in fp["pads"]:
                if p["net"] == netname:
                    out.append(f"{fp['ref']}.{p['name']}")
        return sorted(out)


B = Board(PCB)
print(f"board {B.w:.3f} x {B.h:.3f} mm, outline {len(B.outline)} pts, "
      f"{len(B.segments)} segments, {len(B.vias)} vias, "
      f"{sum(len(f['pads']) for f in B.footprints)} pads")
for n in ("KEY_M", "KEY_K", "KEY_O", "GND"):
    print(f"  net {n}: {B.net_members(n)}")

# verify expected wiring before drawing the schematic
assert B.net_members("KEY_M") == ["SW1.1", "U1.D0"], B.net_members("KEY_M")
assert B.net_members("KEY_K") == ["SW2.1", "U1.D1"], B.net_members("KEY_K")
assert B.net_members("KEY_O") == ["SW3.1", "U1.D2"], B.net_members("KEY_O")
assert set(B.net_members("GND")) == {"SW1.2", "SW2.2", "SW3.2", "U1.GND"}


# ================================================================ layer panels
KICAD = {
    "F.Cu": (200, 52, 52),      # KiCad red
    "B.Cu": (77, 127, 196),     # KiCad blue
    "F.SilkS": (240, 240, 240),
    "B.SilkS": (240, 200, 90),
    "Edge.Cuts": (230, 200, 60),
    "Mask": (160, 90, 180),
}
CANVAS = (24, 26, 30)
GRID = (44, 48, 54)


def draw_layer_panel(layer):
    """One KiCad-editor-style panel. Same orientation for all layers
    (as in the PCB editor: back layers seen through the board)."""
    s = 10.5
    pad = 46
    W = int(B.w * s) + pad * 2
    H = int(B.h * s) + pad * 2 + 34
    img = Image.new("RGB", (W, H), CANVAS)
    d = ImageDraw.Draw(img, "RGBA")

    def P(x, y):
        return (pad + (x - B.minx) * s, pad + 34 + (y - B.miny) * s)

    # grid dots every 2.54mm
    gx = B.minx
    while gx <= B.maxx:
        gy = B.miny
        while gy <= B.maxy:
            px, py = P(gx, gy)
            d.ellipse([px - 1, py - 1, px + 1, py + 1], fill=GRID)
            gy += 2.54
        gx += 2.54

    col = KICAD.get(layer, KICAD["Mask"])
    outline_px = [P(x, y) for x, y in B.outline]

    if layer in ("F.Cu", "B.Cu"):
        # zone area (unfilled in file): translucent + hatch
        for zlayer, znet, zp in B.zones:
            if zlayer != layer:
                continue
            tint = tuple(int(c * 0.32) + 18 for c in col)
            d.polygon([P(x, y) for x, y in zp], fill=tint)
            mask = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mask).polygon([P(x, y) for x, y in zp], fill=90)
            hatch = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            hd = ImageDraw.Draw(hatch)
            for i in range(-H, W, 16):
                hd.line([i, H, i + H, 0], fill=col + (255,), width=2)
            img.paste(hatch, (0, 0), Image.composite(
                hatch.split()[3], Image.new("L", (W, H), 0), mask))
            d = ImageDraw.Draw(img, "RGBA")
            d.polygon(outline_px, outline=col + (160,), width=2)
        # traces
        for x1, y1, x2, y2, wdt, lay, net in B.segments:
            if lay == layer:
                d.line([P(x1, y1), P(x2, y2)], fill=col, width=max(2, int(wdt * s)))
                for px, py in (P(x1, y1), P(x2, y2)):
                    r = wdt * s / 2
                    d.ellipse([px - r, py - r, px + r, py + r], fill=col)
        # pads on this copper layer
        for fp in B.footprints:
            for p in fp["pads"]:
                on = layer in p["layers"] or "*.Cu" in p["layers"]
                if not on or p["type"] == "np_thru_hole":
                    continue
                cx, cy = P(p["x"], p["y"])
                hw, hh = p["w"] * s / 2, p["h"] * s / 2
                if p["shape"] == "circle":
                    d.ellipse([cx - hw, cy - hh, cx + hw, cy + hh], fill=col)
                else:
                    d.rounded_rectangle([cx - hw, cy - hh, cx + hw, cy + hh],
                                        radius=min(hw, hh) * 0.5, fill=col)
                if p["drill"]:
                    r = p["drill"] * s / 2
                    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CANVAS)
        # NPTH holes
        for fp in B.footprints:
            for p in fp["pads"]:
                if p["type"] == "np_thru_hole" and p["drill"]:
                    cx, cy = P(p["x"], p["y"]); r = p["drill"] * s / 2
                    d.ellipse([cx - r, cy - r, cx + r, cy + r],
                              fill=CANVAS, outline=(150, 156, 164), width=1)
        # vias
        for x, y, size, drill, net in B.vias:
            cx, cy = P(x, y); r = size * s / 2
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
            r = drill * s / 2
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CANVAS)
    elif layer in ("F.SilkS", "B.SilkS"):
        d.polygon(outline_px, outline=(90, 96, 104), width=1)
        for fp in B.footprints:
            for x1, y1, x2, y2, lay in fp["rects"]:
                if lay == layer:
                    d.rectangle([P(x1, y1), P(x2, y2)], outline=col, width=2)
            for text, x, y, lay, sz in fp["texts"]:
                if lay == layer:
                    d.text(P(x, y), text, font=font(max(11, int(sz * s))),
                           fill=col, anchor="mm")
        for text, x, y, lay, sz in B.gr_texts:
            if lay == layer:
                d.text(P(x, y), text, font=font(max(12, int(sz * s)), bold=True),
                       fill=col, anchor="mm")
    elif layer == "Edge.Cuts":
        d.polygon(outline_px, fill=(38, 60, 44))
        d.polygon(outline_px, outline=col, width=3)
        # drill holes
        for fp in B.footprints:
            for p in fp["pads"]:
                if p["drill"]:
                    cx, cy = P(p["x"], p["y"]); r = p["drill"] * s / 2
                    d.ellipse([cx - r, cy - r, cx + r, cy + r],
                              fill=CANVAS, outline=(200, 200, 200), width=1)
        for x, y, size, drill, net in B.vias:
            cx, cy = P(x, y); r = drill * s / 2
            d.ellipse([cx - r, cy - r, cx + r, cy + r],
                      fill=CANVAS, outline=(200, 200, 200), width=1)
    elif layer == "Mask":
        d.polygon(outline_px, fill=(52, 36, 64))
        for fp in B.footprints:
            for p in fp["pads"]:
                cx, cy = P(p["x"], p["y"])
                hw, hh = p["w"] * s / 2, p["h"] * s / 2
                if p["shape"] == "circle":
                    d.ellipse([cx - hw, cy - hh, cx + hw, cy + hh], fill=(210, 180, 230))
                else:
                    d.rounded_rectangle([cx - hw, cy - hh, cx + hw, cy + hh],
                                        radius=min(hw, hh) * 0.5, fill=(210, 180, 230))
                if p["drill"]:
                    r = p["drill"] * s / 2
                    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CANVAS)

    # title bar
    d.rectangle([0, 0, W, 34], fill=(34, 38, 44))
    d.rectangle([10, 9, 26, 25], fill=col)
    label = {"Mask": "F.Mask + B.Mask (openings)"}.get(layer, layer)
    d.text((36, 17), label, font=font(19, bold=True), fill=(235, 238, 242), anchor="lm")
    return img


def render_layers():
    layers = ["F.Cu", "B.Cu", "F.SilkS", "B.SilkS", "Edge.Cuts", "Mask"]
    panels = [draw_layer_panel(l) for l in layers]
    pw, ph = panels[0].size
    title_h, foot_h = 74, 64
    W = pw * 3 + 40
    H = title_h + ph * 2 + 30 + foot_h
    img = Image.new("RGB", (W, H), (16, 18, 21))
    d = ImageDraw.Draw(img)
    d.text((24, 16), "momoko MKO keyboard rev 2 — layer views (KiCad editor style)",
           font=font(30, bold=True), fill=(240, 242, 245))
    d.text((24, 50), f"board {B.w:.3f} x {B.h:.3f} mm   ·   all panels same orientation "
                     "(back layers seen through the board, as in PCB editor)",
           font=font(19), fill=(165, 172, 182))
    for i, p in enumerate(panels):
        x = 10 + (i % 3) * (pw + 10)
        y = title_h + (i // 3) * (ph + 10)
        img.paste(p, (x, y))
    d.text((24, H - foot_h + 10),
           "Copper panels: hatched area = GND zone outline (zone is unfilled in the .kicad_pcb; refill with B in KiCad).",
           font=font(19), fill=(200, 205, 212))
    d.text((24, H - foot_h + 36),
           "Geometry parsed directly from momoko-mko.kicad_pcb (segments, pads, vias, silk, outline).",
           font=font(19), fill=(165, 172, 182))
    out = os.path.join(HERE, "pcb-layers.png")
    img.save(out)
    return out, img.size


# ================================================================ pseudo-3D
def render_3d():
    SS = 2
    W, H = 1900 * SS, 1080 * SS
    img = Image.new("RGB", (W, H), (238, 240, 243))
    d = ImageDraw.Draw(img, "RGBA")

    # isometric projection: board mm coords, z up
    S = 12.0 * SS
    COS, SIN = math.cos(math.radians(30)), math.sin(math.radians(30))
    OX, OY = 880 * SS, 250 * SS

    def P(x, y, z=0.0):
        # x right, y toward viewer-down in board space; rotate so O (top-right
        # of board) goes to the back-right
        bx, by = x - B.minx, y - B.miny
        return (OX + (bx - by * 0.0 - (B.h - by) * 0.0 + (bx) * COS - by * COS * 0.55) * S * 0.72,
                OY + (bx * SIN * 0.72 + by * SIN) * S - z * S)

    # simpler classic iso: screen = ((x-y)cos30, (x+y)sin30 - z)
    def P(x, y, z=0.0):
        bx, by = x - B.minx, y - B.miny   # board top (O) at back-right
        return (OX + (bx - by) * COS * S,
                OY + (bx + by) * SIN * S - z * S)

    GREEN_TOP = (22, 101, 52)
    GREEN_SIDE = (13, 62, 32)
    GREEN_SIDE2 = (17, 80, 41)
    GOLD = (240, 199, 94)
    COPPER = (217, 119, 6)

    def poly(pts, fill, outline=None, width=1):
        d.polygon(pts, fill=fill, outline=outline, width=width)

    def box(cx, cy, w, h, z0, z1, top, left, right):
        # axis-aligned box in board coords centred cx,cy
        x1, x2, y1, y2 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
        # front face (y2 side), left face (x1 side), top
        poly([P(x1, y1, z0), P(x1, y2, z0), P(x1, y2, z1), P(x1, y1, z1)], left)
        poly([P(x1, y2, z0), P(x2, y2, z0), P(x2, y2, z1), P(x1, y2, z1)], right)
        poly([P(x1, y1, z1), P(x2, y1, z1), P(x2, y2, z1), P(x1, y2, z1)], top)

    outline = B.outline
    T = 1.6  # board thickness

    # --- XIAO under O (draw first, peeking below board at back-right)
    u1 = next(f for f in B.footprints if f["ref"] == "U1")
    box(u1["x"], u1["y"], 17.8, 21.0, -7.0, -2.5,
        (52, 56, 64), (30, 33, 39), (40, 44, 51))
    # USB-C shell at top edge (board min y side)
    box(u1["x"], B.miny + 2.2, 8.9, 7.5, -6.4, -3.1,
        (190, 196, 204), (140, 147, 156), (165, 172, 180))

    # --- board side walls (extrusion): draw edges facing viewer
    n = len(outline)
    for i in range(n):
        x1, y1 = outline[i]
        x2, y2 = outline[(i + 1) % n]
        # viewer sees walls whose outward normal has +x or +y(board) component
        # in iso with y flipped, front edges are those going down-screen
        a_top, b_top = P(x1, y1, 0), P(x2, y2, 0)
        if b_top[1] >= a_top[1] - 0.1:  # roughly front-facing
            shade = GREEN_SIDE if abs(x2 - x1) > abs(y2 - y1) else GREEN_SIDE2
            poly([P(x1, y1, -T), P(x2, y2, -T), P(x2, y2, 0), P(x1, y1, 0)], shade)
    # --- board top face
    poly([P(x, y, 0) for x, y in outline], GREEN_TOP, outline=(10, 45, 24), width=2 * SS)

    # GND zone hint: translucent overlay clipped to outline
    zone_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    zd = ImageDraw.Draw(zone_img)
    zd.polygon([P(x, y, 0) for x, y in outline], fill=(120, 220, 160, 46))
    img.paste(Image.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 0)), zone_img),
              (0, 0), zone_img.split()[3])
    d = ImageDraw.Draw(img, "RGBA")

    # F.Cu traces on top face
    for x1, y1, x2, y2, wdt, lay, net in B.segments:
        if lay == "F.Cu":
            d.line([P(x1, y1, 0), P(x2, y2, 0)], fill=COPPER,
                   width=max(2, int(wdt * S)))
    # pads + holes on top
    for fp in B.footprints:
        for p in fp["pads"]:
            cx, cy = P(p["x"], p["y"], 0)
            r = max(2.5 * SS, p["w"] * S * 0.42)
            if p["type"] == "np_thru_hole":
                d.ellipse([cx - r, cy - r * 0.62, cx + r, cy + r * 0.62],
                          fill=(18, 22, 20), outline=(90, 140, 105), width=SS)
            elif "F.Cu" in p["layers"] or "*.Cu" in p["layers"]:
                d.ellipse([cx - r, cy - r * 0.62, cx + r, cy + r * 0.62], fill=GOLD)
                if p["drill"]:
                    rd = p["drill"] * S * 0.42
                    d.ellipse([cx - rd, cy - rd * 0.62, cx + rd, cy + rd * 0.62],
                              fill=(18, 22, 20))
    for x, y, size, drill, net in B.vias:
        cx, cy = P(x, y, 0); r = size * S * 0.42
        d.ellipse([cx - r, cy - r * 0.62, cx + r, cy + r * 0.62], fill=GOLD)

    # silk rects + texts (top)
    for fp in B.footprints:
        for x1, y1, x2, y2, lay in fp["rects"]:
            if lay == "F.SilkS":
                pts = [P(x1, y1, 0), P(x2, y1, 0), P(x2, y2, 0), P(x1, y2, 0)]
                d.line(pts + [pts[0]], fill=(245, 245, 245), width=2 * SS)
    for text, x, y, lay, sz in B.gr_texts:
        if lay == "F.SilkS":
            d.text(P(x, y, 0), text, font=font(int(30 * SS), bold=True),
                   fill=(245, 245, 245), anchor="mm")

    # --- switches + keycaps
    caps = {"SW1": "M", "SW2": "K", "SW3": "O"}
    for fp in B.footprints:
        if fp["ref"] not in caps:
            continue
        cx, cy = fp["x"], fp["y"]
        # switch body 14x14, z 0..6.5 (approx MX)
        box(cx, cy, 14, 14, 0, 5.0, (58, 62, 70), (34, 37, 43), (46, 50, 57))
        # stem
        box(cx, cy, 4, 4, 5.0, 7.5, (200, 60, 60), (150, 42, 42), (175, 50, 50))
        # keycap: tapered box 18.1 base -> 13 top, z 7..15
        bw, tw, z0, z1 = 18.1, 13.5, 5.5, 11.5
        b = [(cx - bw/2, cy - bw/2), (cx + bw/2, cy - bw/2),
             (cx + bw/2, cy + bw/2), (cx - bw/2, cy + bw/2)]
        t = [(cx - tw/2, cy - tw/2), (cx + tw/2, cy - tw/2),
             (cx + tw/2, cy + tw/2), (cx - tw/2, cy + tw/2)]
        poly([P(*b[0], z0), P(*b[3], z0), P(*t[3], z1), P(*t[0], z1)], (214, 210, 200))
        poly([P(*b[3], z0), P(*b[2], z0), P(*t[2], z1), P(*t[3], z1)], (228, 224, 214))
        poly([P(*t[0], z1), P(*t[1], z1), P(*t[2], z1), P(*t[3], z1)],
             (250, 248, 243), outline=(190, 186, 176), width=SS)
        tx, ty = P(cx, cy, z1)
        d.text((tx, ty), caps[fp["ref"]], font=font(int(64 * SS), bold=True),
               fill=(40, 42, 46), anchor="mm")

    # --- annotations
    d.text((48 * SS, 40 * SS), "momoko MKO keyboard rev 2 — 3D rendering (illustration)",
           font=font(int(34 * SS), bold=True), fill=(30, 34, 40))
    d.text((48 * SS, 88 * SS),
           f"staircase board {B.w:.2f} x {B.h:.2f} mm · XIAO RP2040 hidden under O (back) · "
           "M/K hot-swap, O through-hole",
           font=font(int(22 * SS)), fill=(90, 98, 108))
    # callouts
    ux, uy = P(u1["x"], B.miny + 2.2, -4.5)
    d.line([(ux, uy), (ux + 330 * SS, uy - 120 * SS)], fill=(90, 98, 108), width=2 * SS)
    d.text((ux + 340 * SS, uy - 128 * SS), "USB-C (top edge)\nXIAO under O key",
           font=font(int(22 * SS)), fill=(60, 66, 74))
    mx, my = P(25, 60, 11.5)
    d.line([(mx - 110 * SS, my - 30 * SS), (240 * SS, my - 150 * SS)],
           fill=(90, 98, 108), width=2 * SS)
    d.text((48 * SS, my - 190 * SS), "M key\n(hot-swap socket on back)",
           font=font(int(22 * SS)), fill=(60, 66, 74))
    d.text((48 * SS, H - 56 * SS),
           "Pseudo-3D illustration drawn from .kicad_pcb geometry (outline, F.Cu traces, pads, silk). "
           "Component heights approximate.",
           font=font(int(20 * SS)), fill=(120, 128, 138))

    img = img.resize((W // SS, H // SS), Image.LANCZOS)
    out = os.path.join(HERE, "pcb-3d.png")
    img.save(out)
    return out, img.size


# ================================================================ wiring diagram
def render_wiring():
    SS = 2
    W, H = 1800 * SS, 1180 * SS
    img = Image.new("RGB", (W, H), (252, 252, 250))
    d = ImageDraw.Draw(img)
    INK = (30, 34, 40)
    WIRE = (20, 90, 160)
    GNDC = (20, 120, 60)

    d.text((48 * SS, 36 * SS), "momoko MKO keyboard — wiring diagram",
           font=font(int(36 * SS), bold=True), fill=INK)
    d.text((48 * SS, 88 * SS),
           "Connections verified against nets in momoko-mko.kicad_pcb "
           "(KEY_M / KEY_K / KEY_O / GND).",
           font=font(int(21 * SS)), fill=(100, 106, 114))

    # XIAO box
    bx1, by1, bx2, by2 = 980 * SS, 210 * SS, 1420 * SS, 950 * SS
    d.rounded_rectangle([bx1, by1, bx2, by2], radius=18 * SS,
                        fill=(245, 247, 250), outline=INK, width=3 * SS)
    d.text(((bx1 + bx2) / 2, by1 + 52 * SS), "U1  XIAO RP2040",
           font=font(int(30 * SS), bold=True), fill=INK, anchor="mm")
    d.text(((bx1 + bx2) / 2, by1 + 92 * SS), "(back side, under O key)",
           font=font(int(20 * SS)), fill=(100, 106, 114), anchor="mm")
    # USB-C on top of box
    ux = (bx1 + bx2) / 2
    d.rounded_rectangle([ux - 85 * SS, by1 - 46 * SS, ux + 85 * SS, by1 + 4 * SS],
                        radius=16 * SS, fill=(210, 215, 221), outline=INK, width=3 * SS)
    d.text((ux, by1 - 21 * SS), "USB-C", font=font(int(22 * SS), bold=True),
           fill=INK, anchor="mm")
    d.text((ux + 110 * SS, by1 - 21 * SS), "power + HID keyboard",
           font=font(int(20 * SS)), fill=(100, 106, 114), anchor="lm")

    left_pins = [("D0", "GPIO26"), ("D1", "GPIO27"), ("D2", "GPIO28"),
                 ("D3", ""), ("D4", ""), ("D5", ""), ("D6", "")]
    right_pins = [("5V", ""), ("GND", ""), ("3V3", ""), ("D10", ""),
                  ("D9", ""), ("D8", ""), ("D7", "")]
    pin_y = {}
    top_y, step = by1 + 170 * SS, 86 * SS
    for i, (name, gpio) in enumerate(left_pins):
        y = top_y + i * step
        pin_y[name] = y
        d.line([bx1 - 46 * SS, y, bx1, y], fill=INK, width=3 * SS)
        d.ellipse([bx1 - 52 * SS, y - 6 * SS, bx1 - 40 * SS, y + 6 * SS], fill=INK)
        label = name + (f"  ({gpio})" if gpio else "")
        d.text((bx1 + 22 * SS, y), label, font=font(int(24 * SS), bold=bool(gpio)),
               fill=INK, anchor="lm")
    for i, (name, gpio) in enumerate(right_pins):
        y = top_y + i * step
        pin_y[name] = y
        d.line([bx2, y, bx2 + 46 * SS, y], fill=INK, width=3 * SS)
        d.ellipse([bx2 + 40 * SS, y - 6 * SS, bx2 + 52 * SS, y + 6 * SS], fill=INK)
        d.text((bx2 - 22 * SS, y), name, font=font(int(24 * SS)), fill=INK, anchor="rm")

    # NC marks for unused pins
    for name in ("D3", "D4", "D5", "D6"):
        y = pin_y[name]
        d.text((bx1 - 78 * SS, y), "×", font=font(int(30 * SS)), fill=(170, 60, 60),
               anchor="mm")
    for name in ("5V", "3V3", "D10", "D9", "D8", "D7"):
        y = pin_y[name]
        d.text((bx2 + 78 * SS, y), "×", font=font(int(30 * SS)), fill=(170, 60, 60),
               anchor="mm")
    d.text((bx2 + 110 * SS, pin_y["D7"]), "× = not connected",
           font=font(int(20 * SS)), fill=(100, 106, 114), anchor="lm")

    # GND rail: from U1.GND down and across to switches
    gnd_y = 1030 * SS
    gx = bx2 + 46 * SS
    d.line([gx, pin_y["GND"], gx + 60 * SS, pin_y["GND"]], fill=GNDC, width=4 * SS)
    d.line([gx + 60 * SS, pin_y["GND"], gx + 60 * SS, gnd_y], fill=GNDC, width=4 * SS)
    d.line([300 * SS, gnd_y, gx + 60 * SS, gnd_y], fill=GNDC, width=4 * SS)
    d.text((gx + 76 * SS, (pin_y["GND"] + gnd_y) / 2), "GND",
           font=font(int(24 * SS), bold=True), fill=GNDC, anchor="lm")

    # switches
    switches = [("SW1", "M", "D0", "KEY_M", "MX hot-swap"),
                ("SW2", "K", "D1", "KEY_K", "MX hot-swap"),
                ("SW3", "O", "D2", "KEY_O", "MX through-hole")]
    for ref, key, pin, net, note in switches:
        y = pin_y[pin]
        x_sw = 560 * SS          # switch right terminal
        x_gnd = 300 * SS         # switch left terminal -> GND drop
        # wire pin -> switch
        d.line([bx1 - 46 * SS, y, x_sw + 90 * SS, y], fill=WIRE, width=4 * SS)
        d.text(((bx1 - 46 * SS + x_sw + 90 * SS) / 2, y - 26 * SS), net,
               font=font(int(21 * SS), bold=True), fill=WIRE, anchor="mm")
        # switch symbol: two terminals + open lever
        d.ellipse([x_sw + 84 * SS, y - 7 * SS, x_sw + 98 * SS, y + 7 * SS], fill=INK)
        d.ellipse([x_gnd + 84 * SS, y - 7 * SS, x_gnd + 98 * SS, y + 7 * SS], fill=INK)
        d.line([x_gnd + 91 * SS, y, x_sw - 6 * SS, y - 54 * SS], fill=INK, width=5 * SS)
        # wire switch -> GND rail
        d.line([x_gnd + 84 * SS, y, x_gnd, y], fill=GNDC, width=4 * SS)
        d.line([x_gnd, y, x_gnd, gnd_y], fill=GNDC, width=4 * SS)
        d.ellipse([x_gnd - 7 * SS, gnd_y - 7 * SS, x_gnd + 7 * SS, gnd_y + 7 * SS],
                  fill=GNDC)
        # ground symbol on rail
        gy = gnd_y + 26 * SS
        d.line([x_gnd, gnd_y, x_gnd, gy], fill=GNDC, width=4 * SS)
        for i, hw in enumerate((34, 22, 10)):
            yy = gy + i * 11 * SS
            d.line([x_gnd - hw * SS, yy, x_gnd + hw * SS, yy], fill=GNDC, width=4 * SS)
        # labels
        d.text(((x_gnd + x_sw) / 2 + 40 * SS, y + 44 * SS),
               f"{ref}  [{key}]", font=font(int(27 * SS), bold=True), fill=INK, anchor="mm")
        d.text(((x_gnd + x_sw) / 2 + 40 * SS, y + 78 * SS), note,
               font=font(int(19 * SS)), fill=(100, 106, 114), anchor="mm")

    # pull-up note
    nx, ny = 120 * SS, 880 * SS
    d.rounded_rectangle([nx, ny, 860 * SS, 1010 * SS], radius=14 * SS,
                        fill=(255, 248, 225), outline=(200, 170, 80), width=2 * SS)
    d.text((nx + 24 * SS, ny + 16 * SS), "No diodes, no external resistors:",
           font=font(int(22 * SS), bold=True), fill=INK)
    d.text((nx + 24 * SS, ny + 52 * SS),
           "D0/D1/D2 use the RP2040 internal pull-up;\n"
           "pressing a key pulls the pin to GND (active low).",
           font=font(int(21 * SS)), fill=(70, 76, 84))

    img = img.resize((W // SS, H // SS), Image.LANCZOS)
    out = os.path.join(HERE, "wiring-diagram.png")
    img.save(out)
    return out, img.size


if __name__ == "__main__":
    for fn in (render_3d, render_layers, render_wiring):
        path, size = fn()
        print(f"{os.path.basename(path)}: {size[0]}x{size[1]}  "
              f"{os.path.getsize(path)} bytes")
