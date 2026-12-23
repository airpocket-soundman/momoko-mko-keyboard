#!/usr/bin/env python3
"""Grid autorouter for the MKO board: writes routes.json.

Placement comes from generate.py.  Two-layer A* on a 0.1 mm grid with
rip-up: a net may cross others at a price, and whatever it crosses is
torn out and routed again.  Several seeded net orders run in parallel
and the shortest complete result is kept.  GND is left to the pours,
helped by stitching vias.  Coordinates are keyboard coords (y up).
"""

import heapq
import json
import math
import multiprocessing
import os
import random

import numpy as np
from scipy import ndimage

import generate as g

GRID = 0.1
CLEAR = 0.21        # copper to copper (design rule 0.2)
HOLE_CLEAR = 0.26   # copper to hole wall (rule 0.25)
EDGE_CLEAR = 0.52   # copper to board edge / light cutout (rule 0.5)
VIA_R, VIA_DRILL_R = g.VIA_SIZE / 2, g.VIA_DRILL / 2
VIA_COST = 25
STITCH_PITCH = 5.0
SEEDS = 12          # net orders to try
MAX_ROUTES = 35     # give up on an order after this many (re)routes
CROSS_COST = 40     # per cell, for crossing a net that must then move
WIDTH = {"LED_PWR": 0.4, "LED_VDD": 0.4,
         "BAT_P": 0.5, "BAT_N": 0.5, "BAT_SW": 0.5}
DEFAULT_WIDTH = 0.25
F, B = 0, 1

XS = [p[0] for p in g.OUTLINE_KB]
YS = [p[1] for p in g.OUTLINE_KB]
X0, Y0 = min(XS), min(YS)
NX = int(round((max(XS) - X0) / GRID)) + 1
NY = int(round((max(YS) - Y0) / GRID)) + 1


def build_items():
    """Pads as (net, layers, cx, cy, half_x, half_y); holes as
    (net, x, y, radius, keepout radius for tracks)."""
    pads, holes = [], []
    for key in "MKO":
        cx, cy = g.KEYS_KB[key]
        for (x, y), net in ((g.TH_PIN1, f"KEY_{key}"), (g.TH_PIN2, "GND")):
            r = g.TH_PAD_DIA / 2
            pads.append((net, (F, B), cx + x, cy - y, r, r))
            holes.append((net, cx + x, cy - y, g.TH_DRILL / 2))
        for x, y, d in g.NPTH:
            holes.append((None, cx + x, cy - y, d / 2))
        din, dout = g.LED_CHAIN_NET[key]
        nets = {"DIN": din, "DOUT": dout, "VDD": "LED_VDD", "GND": "GND"}
        for pin, net in nets.items():
            x, y = g.led_pad_kb(key, pin)
            pads.append((net, (B,), x, y, g.LED_PAD_SIZE[0] / 2,
                         g.LED_PAD_SIZE[1] / 2))
        x, y = g.cap_centre_kb(key)
        for dy, net in ((g.CAP_PAD_DY, "LED_VDD"), (-g.CAP_PAD_DY, "GND")):
            pads.append((net, (B,), x, y + dy, g.CAP_PAD_SIZE[0] / 2,
                         g.CAP_PAD_SIZE[1] / 2))
    for pin in g.RIGHT_PINS + g.LEFT_PINS:
        x, y = g.xiao_pad_kb(pin)
        side = 1 if pin in g.RIGHT_PINS else -1
        net = g.XIAO_NET.get(pin)
        pads.append((net, (F, B), x + side * g.HEADER_PAD_SHIFT, y,
                     g.HEADER_PAD_SIZE[0] / 2, g.HEADER_PAD_SIZE[1] / 2))
        holes.append((net, x, y, g.HEADER_DRILL / 2))
    for pin, (dx, dy) in g.DIODE_PADS_KB.items():
        pads.append((g.DIODE_NET[pin], (B,), g.DIODE_KB[0] + dx,
                     g.DIODE_KB[1] + dy, g.DIODE_PAD_SIZE[0] / 2,
                     g.DIODE_PAD_SIZE[1] / 2))
    for ref, (_, _, drill, pins) in g.WIRE_PARTS.items():
        for _, _, net, x, y in pins:
            r = g.WIRE_PAD_DIA / 2
            pads.append((net, (F, B), x, y, r, r))
            holes.append((net, x, y, drill / 2))
    for x, y in g.MOUNT_HOLES_KB.values():
        # Keep tracks out from under the screw head.
        holes.append((None, x, y, g.SCREW_HEAD_R))
    return pads, holes


PADS, HOLES = build_items()
CUTOUTS = [(*g.led_centre_kb(k), *g.LED_CUTOUT_HALF) for k in "MKO"]


def edge_distance_mask(margin):
    """1 where a point is closer than margin to the board edge/cutouts."""
    mask = np.zeros((NY, NX), np.uint8)
    n = len(g.OUTLINE_KB)
    segs = [(g.OUTLINE_KB[i], g.OUTLINE_KB[(i + 1) % n]) for i in range(n)]
    for j in range(NY):
        y = Y0 + j * GRID
        cross = sorted(a[0] for a, b in segs
                       if (a[1] > y) != (b[1] > y))
        for i in range(NX):
            x = X0 + i * GRID
            if sum(c > x for c in cross) % 2 == 0:
                mask[j, i] = 1
    for (ax, ay), (bx, by) in segs:
        block_rect(mask, (ax + bx) / 2, (ay + by) / 2,
                   abs(ax - bx) / 2, abs(ay - by) / 2, margin)
    for x, y, hx, hy in CUTOUTS:
        block_rect(mask, x, y, hx, hy, margin)
    x1, y1, x2, y2 = g.ANTENNA_KEEPOUT_KB
    block_rect(mask, (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / 2,
               (y2 - y1) / 2, margin - EDGE_CLEAR + 0.02)
    return mask


def block_rect(mask, cx, cy, hx, hy, margin):
    j0 = max(0, math.floor((cy - hy - margin - Y0) / GRID))
    j1 = min(NY, math.ceil((cy + hy + margin - Y0) / GRID) + 1)
    i0 = max(0, math.floor((cx - hx - margin - X0) / GRID))
    i1 = min(NX, math.ceil((cx + hx + margin - X0) / GRID) + 1)
    if j0 >= j1 or i0 >= i1:
        return
    dy = np.maximum(0, abs(Y0 + np.arange(j0, j1) * GRID - cy) - hy)
    dx = np.maximum(0, abs(X0 + np.arange(i0, i1) * GRID - cx) - hx)
    mask[j0:j1, i0:i1] |= (
        dy[:, None] ** 2 + dx[None, :] ** 2 < margin * margin - 1e-9)


def block_segment(mask, a, b, margin):
    (ax, ay), (bx, by) = a, b
    i0 = max(0, math.floor((min(ax, bx) - margin - X0) / GRID))
    i1 = min(NX, math.ceil((max(ax, bx) + margin - X0) / GRID) + 1)
    j0 = max(0, math.floor((min(ay, by) - margin - Y0) / GRID))
    j1 = min(NY, math.ceil((max(ay, by) + margin - Y0) / GRID) + 1)
    px = X0 + np.arange(i0, i1)[None, :] * GRID - ax
    py = Y0 + np.arange(j0, j1)[:, None] * GRID - ay
    dx, dy = bx - ax, by - ay
    t = np.clip((px * dx + py * dy) / ((dx * dx + dy * dy) or 1), 0, 1)
    mask[j0:j1, i0:i1] |= (
        (px - t * dx) ** 2 + (py - t * dy) ** 2 < margin * margin - 1e-9)


EDGE_CACHE = {}


def masks(net, routes, half):
    """Blocked masks for a track (or via when half == VIA_R)."""
    via = half == VIA_R
    if half not in EDGE_CACHE:
        EDGE_CACHE[half] = edge_distance_mask(half + EDGE_CLEAR)
    out = [EDGE_CACHE[half].copy(), EDGE_CACHE[half].copy()]
    for pnet, layers, x, y, hx, hy in PADS:
        for layer in layers:
            if pnet != net:
                block_rect(out[layer], x, y, hx, hy, half + CLEAR)
            elif via:  # no via in pad
                block_rect(out[layer], x, y, hx, hy, half + 0.05)
    for hnet, x, y, r in HOLES:
        if hnet != net or via or hnet is None:
            for m in out:
                block_rect(m, x, y, 0, 0, r + half + HOLE_CLEAR)
    for rnet, r in routes.items():
        for layer, width, pts in r["tracks"]:
            if rnet != net:
                for a, b in zip(pts, pts[1:]):
                    block_segment(out[layer], a, b, half + width / 2 + CLEAR)
        for v in r["vias"]:
            if rnet != net:
                for m in out:
                    block_rect(m, *v, 0, 0, half + VIA_R + CLEAR)
            elif via:
                for m in out:
                    block_rect(m, *v, 0, 0, 2 * VIA_DRILL_R + 0.3)
    if via:
        return out[0] | out[1]
    return out


def cell(x, y):
    return round((y - Y0) / GRID) * NX + round((x - X0) / GRID)


def point(c):
    return (round(X0 + (c % NX) * GRID, 4), round(Y0 + (c // NX) * GRID, 4))


STEPS = [(1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10),
         (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14)]


def search(sources, targets, track, via, soft):
    """sources/targets: {(layer, cell)}.  Returns the node path."""
    tx = [c % NX for _, c in targets]
    ty = [c // NX for _, c in targets]
    lox, hix, loy, hiy = min(tx), max(tx), min(ty), max(ty)

    def h(c):
        i, j = c % NX, c // NX
        dx = max(lox - i, i - hix, 0)
        dy = max(loy - j, j - hiy, 0)
        return 10 * max(dx, dy) + 4 * min(dx, dy)

    best = {s: 0 for s in sources}
    prev = {}
    heap = [(h(c), 0, (layer, c)) for layer, c in sources]
    heapq.heapify(heap)
    while heap:
        _, cost, node = heapq.heappop(heap)
        if cost > best[node]:
            continue
        if node in targets:
            path = [node]
            while node in prev:
                node = prev[node]
                path.append(node)
            return path[::-1]
        layer, c = node
        m = track[layer]
        i, j = c % NX, c // NX
        nxt = []
        for dx, dy, w in STEPS:
            if 0 <= i + dx < NX and 0 <= j + dy < NY:
                n = c + dx + dy * NX
                if not m[n]:
                    nxt.append(((layer, n), cost + w + soft[layer][n]))
        if not via[c] and not track[1 - layer][c]:
            nxt.append(((1 - layer, c), cost + 10 * VIA_COST
                        + 4 * (soft[0][c] + soft[1][c])))
        for n, nc in nxt:
            if nc < best.get(n, 1 << 60):
                best[n] = nc
                prev[n] = node
                heapq.heappush(heap, (nc + h(n[1]), nc, n))
    return None


def simplify(pts):
    out = [pts[0]]
    for p, q in zip(pts[1:], pts[2:] + [None]):
        if q is not None:
            a = out[-1]
            cross = ((p[0] - a[0]) * (q[1] - p[1])
                     - (p[1] - a[1]) * (q[0] - p[0]))
            if abs(cross) < 1e-9:
                continue
        out.append(p)
    return out


def route_net(net, routes, soft):
    """Route one net around the copper in routes; soft is the extra cost
    per cell and layer (other nets that may be torn out, history)."""
    half = WIDTH.get(net, DEFAULT_WIDTH) / 2
    track = [m.tobytes() for m in masks(net, routes, half)]
    via = masks(net, routes, VIA_R).tobytes()
    terms = [(layers, x, y) for pnet, layers, x, y, _, _ in PADS
             if pnet == net]
    centre = {}
    for layers, x, y in terms:
        for layer in layers:
            centre[(layer, cell(x, y))] = (x, y)
    groups = [{(layer, cell(x, y)) for layer in layers}
              for layers, x, y in terms]
    tree = set(groups.pop(0))
    result = {"tracks": [], "vias": []}
    while groups:
        path = search(tree, set().union(*groups), track, via,
                      soft)
        if path is None:
            return None
        groups = [q for q in groups if path[-1] not in q]
        for q in [{n for n in centre if centre[n] == centre[path[-1]]}]:
            tree |= q
        tree |= set(path)
        run = [path[0]]
        for a, b in zip(path, path[1:] + [None]):
            if b is not None and b[0] == a[0]:
                run.append(b)
                continue
            pts = [point(c) for _, c in run]
            for end, node in ((0, run[0]), (-1, run[-1])):
                if node in centre and node in (path[0], path[-1]):
                    exact = tuple(round(v, 4) for v in centre[node])
                    if exact != pts[end]:
                        pts.insert(0 if end == 0 else len(pts), exact)
            if len(pts) > 1:
                result["tracks"].append([a[0], half * 2, simplify(pts)])
            if b is not None:
                if list(point(a[1])) not in result["vias"]:
                    result["vias"].append(list(point(a[1])))
                run = [b]
    return result


def gnd_stubs():
    """A short track and via at each LED GND pad, reserved up front so
    signal routing cannot cut the pad off from the pours."""
    tracks, vias = [], []
    for key in "MKO":
        x, y = g.led_pad_kb(key, "GND")
        end = [round(x + 1.8, 4), round(y, 4)]
        tracks.append([B, 0.4, [[round(x, 4), round(y, 4)], end]])
        vias.append(end)
    return {"tracks": tracks, "vias": vias}


def stitch(routes):
    """Add GND vias so that the pours on both layers form one piece.

    Returns False if a GND pad would still be cut off."""
    free = [m == 0 for m in masks("GND", routes, 0.13)]
    vias_ok = masks("GND", routes, VIA_R) == 0
    labels = []
    count = 0
    for m in free:
        lab, n = ndimage.label(m)
        labels.append(np.where(m, lab + count, 0))
        count += n
    parent = list(range(count + 1))

    def find(a):
        while parent[a] != a:
            a = parent[a]
        return a

    pad_nodes = []
    for net, layers, x, y, _, _ in PADS:
        if net == "GND":
            j, i = divmod(cell(x, y), NX)
            nodes = [int(labels[layer][j, i]) for layer in layers]
            pad_nodes += nodes
            for n in nodes[1:]:
                parent[find(n)] = find(nodes[0])
    chosen = routes["GND"]["vias"]
    for x, y in chosen:
        j, i = divmod(cell(x, y), NX)
        parent[find(int(labels[F][j, i]))] = find(int(labels[B][j, i]))
    # Vias that join separate pieces, only where each piece is sizeable.
    size = np.bincount(np.concatenate([l.ravel() for l in labels]),
                       minlength=count + 1)
    spots = [divmod(int(c), NX) for c in np.flatnonzero(vias_ok)]
    random.Random(1).shuffle(spots)

    def clear_of(p, gap):
        return all(math.dist(p, q) >= gap for q in chosen)

    for j, i in spots:
        a, b = int(labels[F][j, i]), int(labels[B][j, i])
        if min(size[a], size[b]) > 100 and find(a) != find(b):
            p = point(j * NX + i)
            if clear_of(p, 1.0):
                chosen.append(list(p))
                parent[find(a)] = find(b)
    main_piece = find(pad_nodes[0])
    if any(n == 0 or find(n) != main_piece for n in pad_nodes):
        return False
    for j, i in sorted(spots):
        p = point(j * NX + i)
        if (clear_of(p, STITCH_PITCH)
                and find(int(labels[F][j, i])) == main_piece
                and find(int(labels[B][j, i])) == main_piece):
            chosen.append(list(p))
    return True


def width_of(net):
    return WIDTH.get(net, DEFAULT_WIDTH)


def footprint_of(net, routes, half):
    """Cells per layer that `net`'s copper denies to a track of half."""
    out = [np.zeros((NY, NX), np.uint8) for _ in range(2)]
    for layer, width, pts in routes[net]["tracks"]:
        for a, b in zip(pts, pts[1:]):
            block_segment(out[layer], a, b, half + width / 2 + CLEAR)
    for v in routes[net]["vias"]:
        for m in out:
            block_rect(m, *v, 0, 0, half + VIA_R + CLEAR)
    return out


def conflicts(net, other, routes):
    denied = footprint_of(other, routes, width_of(net) / 2)
    for layer, _, pts in routes[net]["tracks"]:
        own = np.zeros((NY, NX), np.uint8)
        for a, b in zip(pts, pts[1:]):
            block_segment(own, a, b, 0.06)
        if (own & denied[layer]).any():
            return True
    denied = footprint_of(other, routes, VIA_R)
    return any(m[divmod(cell(*v), NX)] for v in routes[net]["vias"]
               for m in denied)


def attempt(seed):
    """Route everything from a seeded order; (score, routes) or None."""
    rng = random.Random(seed)
    queue = [n for n in g.NET_ID if n != "GND" and "(" not in n]
    rng.shuffle(queue)
    fixed = {"GND": gnd_stubs()}
    routes = {}
    history = np.zeros((2, NY, NX))
    for _ in range(MAX_ROUTES):
        if not queue:
            break
        net = queue.pop(0)
        soft = history.copy()
        for other in routes:
            for layer, m in enumerate(
                    footprint_of(other, routes, width_of(net) / 2)):
                soft[layer] += m * CROSS_COST
        result = route_net(net, fixed, [m.ravel().tolist() for m in soft])
        if result is None:
            return None
        routes[net] = result
        for other in [o for o in routes if o != net]:
            if conflicts(net, other, routes):
                for layer, m in enumerate(
                        footprint_of(other, routes, width_of(net) / 2)):
                    history[layer] += m * 2
                del routes[other]
                queue.append(other)
    if queue:
        return None
    routes = {**fixed, **routes}
    if not stitch(routes):
        return "GND"
    vias = sum(len(r["vias"]) for n, r in routes.items() if n != "GND")
    length = sum(math.dist(a, b) for r in routes.values()
                 for _, _, p in r["tracks"] for a, b in zip(p, p[1:]))
    return length + 3 * vias, routes


def main():
    workers = max(1, min(6, (os.cpu_count() or 2) // 2))
    with multiprocessing.Pool(workers) as pool:
        results = pool.map(attempt, range(SEEDS), chunksize=1)
    done = [r for r in results if isinstance(r, tuple)]
    print(f"{results.count('GND')} rejected for a split ground")
    print(f"{len(done)} of {SEEDS} net orders routed completely")
    if not done:
        raise SystemExit("no complete routing found")
    routes = min(done, key=lambda r: r[0])[1]
    for r in routes.values():
        for t in r["tracks"]:
            t[0] = ("F.Cu", "B.Cu")[t[0]]
    with open(os.path.join(g.OUT_DIR, "routes.json"), "w",
              newline="\n") as f:
        f.write("{\n" + ",\n".join(
            f'"{net}": {json.dumps(routes[net])}' for net in sorted(routes))
            + "\n}\n")
    print("wrote routes.json")


if __name__ == "__main__":
    main()
