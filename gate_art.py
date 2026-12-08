"""Render antialiased circuit symbols for Tk's PNG PhotoImage."""

from functools import lru_cache
import math
import struct
import zlib


GATE_IMAGE_WIDTH = 100
LAMP_IMAGE_WIDTH = 40
LAMP_LIT_CENTER = "#f5c62d"
INVERTED_GATES = frozenset({"NOT", "NAND", "NOR", "XNOR"})
EXCLUSIVE_GATES = frozenset({"XOR", "XNOR"})
_SAMPLES = 4
_STROKE = 1.8
_OR_CONTOUR = (
    (-39, -25), (-4, -27), (22, -18), (35, 0),
    (22, 18), (-4, 27), (-39, 25),
    (-21, 13), (-21, -13), (-39, -25),
)
_XOR_ARC = ((-47, 25), (-29, 13), (-29, -13), (-47, -25))


def _bezier_points(points):
    path = [points[0]]
    for start, control1, control2, end in zip(points[::3], points[1::3], points[2::3], points[3::3]):
        for step in range(1, 25):
            t = step / 24
            u = 1 - t
            path.append(tuple(u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d
                              for a, b, c, d in zip(start, control1, control2, end)))
    return tuple(path)


@lru_cache(maxsize=7)
def _gate_contour(kind):
    if kind == "NOT":
        return ((-35, -24), (-35, 24), (25, 0))
    if kind in {"AND", "NAND"}:
        angles = (math.pi * step / 24 for step in range(-12, 13))
        return ((-38, -25), *((8 + 27 * math.cos(a), 25 * math.sin(a)) for a in angles), (-38, 25))
    return _bezier_points(_OR_CONTOUR)[:-1]


def _fill_span(pixels, stride, y, left, right, color):
    start = max(0, math.ceil(left - 0.5))
    end = min(stride, math.ceil(right - 0.5))
    if start < end:
        offset = y * stride
        pixels[offset + start:offset + end] = bytes((color,)) * (end - start)


def _fill_polygon(pixels, stride, height, points, color):
    first = max(0, math.ceil(min(y for _, y in points) - 0.5))
    last = min(height, math.ceil(max(y for _, y in points) - 0.5))
    intersections = [[] for _ in range(first, last)]
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        if y1 == y2:
            continue
        start = max(first, math.ceil(min(y1, y2) - 0.5))
        end = min(last, math.ceil(max(y1, y2) - 0.5))
        gradient = (x2 - x1) / (y2 - y1)
        for row in range(start, end):
            intersections[row - first].append(x1 + (row + 0.5 - y1) * gradient)
    for row, crossings in enumerate(intersections, first):
        crossings.sort()
        for left, right in zip(crossings[::2], crossings[1::2]):
            _fill_span(pixels, stride, row, left, right, color)


def _fill_circle(pixels, stride, height, center, radius, color):
    x, y = center
    first = max(0, math.ceil(y - radius - 0.5))
    last = min(height, math.ceil(y + radius - 0.5))
    for row in range(first, last):
        half_width = math.sqrt(max(0, radius * radius - (row + 0.5 - y) ** 2))
        _fill_span(pixels, stride, row, x - half_width, x + half_width, color)


def _stroke(pixels, stride, height, points, radius):
    for start, end in zip(points, points[1:]):
        x1, y1 = start
        x2, y2 = end
        length = math.dist(start, end)
        if length == 0:
            continue
        dx, dy = (y1 - y2) * radius / length, (x2 - x1) * radius / length
        _fill_polygon(pixels, stride, height, (
            (x1 + dx, y1 + dy), (x2 + dx, y2 + dy), (x2 - dx, y2 - dy), (x1 - dx, y1 - dy),
        ), 2)
    for point in points:
        _fill_circle(pixels, stride, height, point, radius, 2)


def _png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def _downsample(pixels, width, height, rgb):
    count = _SAMPLES**2
    stride = width * _SAMPLES
    palette = [bytes(4), *(bytes((*color, 255)) for color in rgb)]
    mixed = {}
    raw = bytearray()
    for row in range(height):
        raw.append(0)
        start = row * _SAMPLES * stride
        rows = [pixels[offset:offset + stride] for offset in range(start, start + _SAMPLES * stride, stride)]
        for x in range(0, stride, _SAMPLES):
            block = b"".join(line[x:x + _SAMPLES] for line in rows)
            if block.count(block[0]) == count:
                raw.extend(palette[block[0]])
                continue
            weights = (block.count(1), block.count(2), block.count(3))
            if weights not in mixed:
                opaque = sum(weights)
                channels = (round(sum(w * c for w, c in zip(weights, channel)) / opaque) for channel in zip(*rgb))
                mixed[weights] = bytes((*channels, round(255 * opaque / count)))
            raw.extend(mixed[weights])
    return raw


def _encode_png(pixels, width, height, colors):
    rgb = tuple(bytes.fromhex(color[1:]) for color in colors)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", header) + _png_chunk(
        b"IDAT", zlib.compress(_downsample(pixels, width, height, rgb))
    ) + _png_chunk(b"IEND", b"")


@lru_cache(maxsize=96)
def gate_png(kind, width, fill, outline):
    """Draw at four samples per axis, then average coverage to produce smooth edges."""
    height = max(1, round(width * 0.6))
    stride, sample_height = width * _SAMPLES, height * _SAMPLES
    pixels = bytearray(stride * sample_height)
    scale = stride / GATE_IMAGE_WIDTH

    def into_image(points):
        return tuple((stride / 2 + x * scale, sample_height / 2 + y * scale) for x, y in points)

    contour = into_image(_gate_contour(kind))
    radius = _STROKE * scale / 2
    _fill_polygon(pixels, stride, sample_height, contour, 1)
    _stroke(pixels, stride, sample_height, contour + contour[:1], radius)
    if kind in EXCLUSIVE_GATES:
        _stroke(pixels, stride, sample_height, into_image(_bezier_points(_XOR_ARC)), radius)
    if kind in INVERTED_GATES:
        center = into_image(((31 if kind == "NOT" else 41, 0),))[0]
        _fill_circle(pixels, stride, sample_height, center, 6 * scale + radius, 2)
        _fill_circle(pixels, stride, sample_height, center, 6 * scale - radius, 3)

    return _encode_png(pixels, width, height, (fill, outline, "#ffffff"))


@lru_cache(maxsize=64)
def lamp_png(width, lit, off_color, off_background):
    colors = ("#fff2bf", "#ad7507", LAMP_LIT_CENTER) if lit else (off_background, off_color, off_color)
    size = width * _SAMPLES
    pixels = bytearray(size * size)
    scale = size / LAMP_IMAGE_WIDTH
    center = (size / 2, size / 2)
    _fill_circle(pixels, size, size, center, 18 * scale, 2)
    _fill_circle(pixels, size, size, center, 16 * scale, 1)
    _fill_circle(pixels, size, size, center, 8 * scale, 3)
    return _encode_png(pixels, width, width, colors)
