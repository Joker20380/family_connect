#!/usr/bin/env python3
"""Makes the land of the globe for the Android app from Natural Earth 1:50m. Run by hand, only when the land has to change.

    npm pack world-atlas@2.0.2 && tar -xzf world-atlas-2.0.2.tgz
    python3 -I clients/android/maps/build.py package/land-50m.json clients/android/app/src/main/assets/maps

Needs numpy and shapely. Writes
  land-dots.bin  one bit for each dot of the globe: rows 1.35 degrees apart from south to north, 1 is land;
  coast.bin      the shores: for each ring the number of points, then steps of 1/20 degree, east and north.
Numbers in coast.bin are LEB128, steps are signed the zigzag way. A ring is closed; seas inside a continent are rings too.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import LineString, Polygon, box
from shapely.strtree import STRtree

SOURCE = '619477ff690c086885e45cb91707d783805561bd75ae8e437b7d4694b0204e0f'  # world-atlas 2.0.2, land-50m.json
STEP = 1.35  # degrees between the rows of dots, as on the website
QUANTUM = 20  # steps of the shore in one degree
TOLERANCE = .06  # degrees
SMALLEST = 500  # square kilometres, an isle on the near map
SMALLEST_SEA = 2500


def rings(topology):
    """Outer shores with their inner seas; the longitude goes on past 180 degrees and does not jump."""
    scale, shift = topology['transform']['scale'], topology['transform']['translate']
    arcs = []
    for arc in topology['arcs']:
        x = y = 0
        points = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            points.append((x * scale[0] + shift[0], y * scale[1] + shift[1]))
        arcs.append(points)
    for shape in topology['objects']['land']['geometries']:
        for part in shape['arcs'] if shape['type'] == 'MultiPolygon' else [shape['arcs']]:
            found = []
            for ring in part:
                points = []
                for index in ring:
                    arc = arcs[index] if index >= 0 else arcs[~index][::-1]
                    points += arc if not points else arc[1:]
                smooth = [points[0]]
                for x, y in points[1:]:
                    while x - smooth[-1][0] > 180:
                        x -= 360
                    while x - smooth[-1][0] < -180:
                        x += 360
                    smooth.append((x, y))
                if len(smooth) > 3:
                    found.append(smooth)
            west, east = min(x for x, _ in found[0]), max(x for x, _ in found[0])
            for sea in found[1:]:
                middle = sum(x for x, _ in sea) / len(sea)
                by = 360 if middle < west else -360 if middle > east else 0
                sea[:] = [(x + by, y) for x, y in sea]
            yield found


def around_the_pole(ring):
    return abs(ring[-1][0] - ring[0][0]) > 180


def flat(shore, seas):
    """The same land on a flat map; Antarctica gets its pole."""
    if around_the_pole(shore):
        shore = shore + [(shore[-1][0], -90), (shore[0][0], -90), shore[0]]
    shape = Polygon(shore, seas)
    shape = shape if shape.is_valid else shape.buffer(0)
    return list(getattr(shape, 'geoms', [shape]))


def square_km(shape):
    return 0 if shape.is_empty else shape.area * 111.2 ** 2 * math.cos(math.radians(shape.centroid.y))


def dots(land):
    shapes = []
    for shape in land:
        shapes.append(shape)
        for by in (-360, 360):
            moved = shapely.affinity.translate(shape, by)
            if moved.bounds[2] > -180 and moved.bounds[0] < 180:
                shapes.append(moved)
    cells = []
    for row in range(-66, 67):
        latitude = row * STEP
        count = max(1, math.floor(360 * math.cos(math.radians(latitude)) / STEP + .5))
        for index in range(count):
            longitude = -180 + (index + abs(row % 2) / 2) * 360 / count
            cells.append(box(longitude - 180 / count, max(-90, latitude - STEP / 2),
                             longitude + 180 / count, min(90, latitude + STEP / 2)))
    cells = np.array(cells)
    cell, shape = STRtree(shapes).query(cells, predicate='intersects')
    shared = shapely.area(shapely.intersection(cells[cell], np.array(shapes, dtype=object)[shape]))
    covered = np.zeros(len(cells))
    np.add.at(covered, cell, shared)
    lit = covered / shapely.area(cells) >= .45
    # An isle that would vanish keeps the cell with the most of it.
    for index, one in enumerate(shapes):
        if one.is_empty or square_km(one) < 900 or one.centroid.y < -60:
            continue
        own = cell[shape == index]
        if len(own) and not lit[own].any():
            lit[own[shared[shape == index].argmax()]] = True
    bits = [int(value) for value in lit]
    bits += [0] * (-len(bits) % 8)
    return bytes(sum(bits[index + bit] << bit for bit in range(8)) for index in range(0, len(bits), 8))


def number(value):
    out = bytearray()
    while True:
        value, low = value >> 7, value & 127
        out.append(low | (128 if value else 0))
        if not value:
            return bytes(out)


def coast(source):
    kept = []
    for shore, *seas in source:
        area = max(square_km(shape) for shape in flat(shore, []))
        if area >= SMALLEST:
            kept.append((area, shore))
            kept += [(square_km(Polygon(sea)), sea) for sea in seas if square_km(Polygon(sea)) >= SMALLEST_SEA]
    out, count = bytearray(), 0
    for _, ring in sorted(kept, key=lambda one: -one[0]):
        line = LineString(ring).simplify(TOLERANCE) if around_the_pole(ring) else Polygon(ring).simplify(TOLERANCE).exterior
        points = [(round(x * QUANTUM), round(y * QUANTUM)) for x, y in line.coords]
        points = [point for index, point in enumerate(points) if index == 0 or point != points[index - 1]]
        if (points[0][0] - points[-1][0]) % (360 * QUANTUM) == 0 and points[0][1] == points[-1][1]:
            points.pop()
        if len(points) < 3:
            continue
        out += number(len(points))
        last = (0, 0)
        for point in points:
            for now, before in zip(point, last):
                step = now - before
                out += number(step * 2 if step >= 0 else -step * 2 - 1)
            last = point
        count += len(points)
    return bytes(out), len(kept), count


def main():
    data = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE:
        raise SystemExit('Not land-50m.json of world-atlas 2.0.2')
    source = list(rings(json.loads(data)))
    folder = Path(sys.argv[2])
    land = dots([shape for shore, *seas in source for shape in flat(shore, seas)])
    shores, ring_count, points = coast(source)
    for name, content in (('land-dots.bin', land), ('coast.bin', shores)):
        (folder / name).write_bytes(content)
        print(name, len(content), hashlib.sha256(content).hexdigest())
    print('rings', ring_count, 'points', points)


if __name__ == '__main__':
    main()
