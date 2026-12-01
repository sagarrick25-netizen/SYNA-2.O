"""tools/nebula_generator.py — bake the SYNA nebula backdrop to a PNG.

The nebula is generated once (on a PC or in Termux) and shipped as
``assets/images/nebula_bg.png``.  Rendering it at runtime would cost
several seconds of pure-Python noise on a phone, so the app only loads
the baked texture and animates stars on top of it.

Usage::

    python tools/nebula_generator.py                     # 480x960 -> assets
    python tools/nebula_generator.py --size 360x720 --preview out.png
    python tools/nebula_generator.py --seed 12

Pure Python 3, no third-party packages.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import struct
import time
import zlib

_MASK = 0xFFFFFFFF

# ---------------------------------------------------------------------------
# Value noise + fBm
# ---------------------------------------------------------------------------


def _hash(ix: int, iy: int, seed: int) -> float:
    n = (ix * 0x1F1F1F1F) ^ (iy * 0x3B9ACA07) ^ (seed * 0x9E3779B1)
    n = ((n ^ (n >> 15)) * 0x85EBCA6B) & _MASK
    n = ((n ^ (n >> 13)) * 0xC2B2AE35) & _MASK
    return ((n ^ (n >> 16)) & _MASK) * (1.0 / 4294967295.0)


def _value_noise(x: float, y: float, seed: int) -> float:
    x0 = math.floor(x)
    y0 = math.floor(y)
    fx = x - x0
    fy = y - y0
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)
    n00 = _hash(x0, y0, seed)
    n10 = _hash(x0 + 1, y0, seed)
    n01 = _hash(x0, y0 + 1, seed)
    n11 = _hash(x0 + 1, y0 + 1, seed)
    a = n00 + (n10 - n00) * sx
    b = n01 + (n11 - n01) * sx
    return a + (b - a) * sy


def _fbm(x: float, y: float, seed: int, octaves: int = 4) -> float:
    amp = 0.5
    freq = 1.0
    total = 0.0
    norm = 0.0
    for i in range(octaves):
        total += amp * _value_noise(x * freq, y * freq, seed + i * 131)
        norm += amp
        amp *= 0.5
        freq *= 2.03
    return total / norm


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

# magenta / violet family (dominant cloud colour)
_MAGENTA = (
    (0.00, (3, 4, 12)),
    (0.22, (14, 10, 38)),
    (0.42, (42, 22, 82)),
    (0.58, (110, 46, 150)),
    (0.72, (180, 78, 188)),
    (0.84, (228, 140, 220)),
    (1.00, (250, 210, 245)),
)

# indigo / blue family (cooler patches, like the mockup's upper-left)
_BLUE = (
    (0.00, (3, 4, 12)),
    (0.22, (10, 12, 42)),
    (0.42, (28, 30, 92)),
    (0.58, (52, 58, 140)),
    (0.74, (96, 104, 190)),
    (0.87, (150, 160, 220)),
    (1.00, (206, 214, 245)),
)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ramp(d: float, stops) -> tuple:
    d = 0.0 if d < 0.0 else (1.0 if d > 1.0 else d)
    for i in range(1, len(stops)):
        p0, c0 = stops[i - 1]
        p1, c1 = stops[i]
        if d <= p1:
            t = (d - p0) / (p1 - p0)
            return (
                _lerp(c0[0], c1[0], t),
                _lerp(c0[1], c1[1], t),
                _lerp(c0[2], c1[2], t),
            )
    return stops[-1][1]


# ---------------------------------------------------------------------------
# Nebula
# ---------------------------------------------------------------------------


def build_nebula(width: int, height: int, seed: int = 7) -> bytearray:
    """Return an opaque RGB buffer: deep space + nebula + core glow."""
    pixels = bytearray(width * height * 3)
    inv_x = 2.0 / (width - 1)
    inv_y = 2.0 / (height - 1)
    i = 0

    for py in range(height):
        v = py * inv_y - 1.0
        for pxi in range(width):
            u = pxi * inv_x - 1.0

            # --- domain warp (keeps the cloud billowy, not blobby) -------
            wx = _fbm(u * 1.9 + 5.2, v * 1.9 + 1.3, seed + 11, 3) - 0.5
            wy = _fbm(u * 1.9 - 3.4, v * 1.9 + 8.1, seed + 23, 3) - 0.5
            # y is scaled by the screen aspect so cloud shapes stay round
            px_ = u * 1.2 + wx * 1.2
            py_ = v * 2.4 + wy * 1.2

            base = _fbm(px_, py_, seed + 31, 4)
            detail = _fbm(px_ * 4.2 + 2.0, py_ * 4.2 - 4.0, seed + 41, 3)
            lane = _fbm(px_ * 1.7 - 7.0, py_ * 1.7 + 2.0, seed + 53, 3)
            fine = _fbm(px_ * 9.0 + 7.0, py_ * 9.0 - 2.0, seed + 83, 2)

            # --- elliptical nebula mask --------------------------------
            ru = u / 1.06
            rv = (v + 0.03) / 0.99
            r = math.sqrt(ru * ru + rv * rv)
            mask = 1.0 - r
            if mask < 0.0:
                mask = 0.0
            else:
                mask = mask * mask * (3.0 - 2.0 * mask)

            # --- density ------------------------------------------------
            d = (base - 0.42) * 5.4
            if d < 0.0:
                d = 0.0
            d += (detail - 0.5) * 1.55 * d

            # dark dust lanes cut through the cloud
            if lane < 0.30:
                d *= 0.60 + 0.6 * lane

            # soft fog body
            fog = (base - 0.40) * 1.8
            if fog < 0.0:
                fog = 0.0
            d = d * 0.95 + fog * 0.06
            d *= 0.72 + 0.62 * fine

            # keep the cloud filled behind the Orb
            core = math.exp(-(u * u * 3.2 + v * v * 2.4)) * 0.62
            if d < core:
                d = core
            d *= mask

            # --- colour: magenta <-> indigo patches ---------------------
            h = _fbm(u * 1.4 + 9.0, v * 2.8 - 3.0, seed + 71, 2)
            if h < 0.42:
                h = 0.0
            elif h > 0.58:
                h = 1.0
            else:
                h = (h - 0.42) / 0.16
                h = h * h * (3.0 - 2.0 * h)
            cm = _ramp(d, _MAGENTA)
            cb = _ramp(d, _BLUE)
            col = (
                cb[0] + (cm[0] - cb[0]) * h,
                cb[1] + (cm[1] - cb[1]) * h,
                cb[2] + (cm[2] - cb[2]) * h,
            )

            # bright ridges
            if d > 0.78:
                hi = (d - 0.78) * 3.6
                if hi > 1.0:
                    hi = 1.0
                col = (col[0] + 40 * hi, col[1] + 24 * hi, col[2] + 34 * hi)

            # cool core glow (the Orb sits on top of it)
            g = math.exp(-(u * u * 120.0 + v * v * 95.0))
            col = (col[0] + 90 * g, col[1] + 115 * g, col[2] + 165 * g)

            # magenta halo around the core
            ring = math.exp(-((r - 0.38) ** 2) * 18.0)
            col = (col[0] + 38 * ring, col[1] + 6 * ring, col[2] + 44 * ring)

            # faint bloom high in the frame
            g2 = math.exp(-((u + 0.05) ** 2 * 5.0 + (v + 0.45) ** 2 * 6.0))
            col = (col[0] + 26 * g2, col[1] + 6 * g2, col[2] + 34 * g2)

            # --- base gradient + vignette -------------------------------
            bg = 1.0 - 0.8 * (r * r if r < 1.0 else 1.0)
            top = 0.5 * (1.0 - (v + 1.0) * 0.5)
            r0 = (7 + 9 * top) * bg
            g0 = (7 + 6 * top) * bg
            b0 = (20 + 18 * top) * bg

            pixels[i] = min(255, int(col[0] + r0))
            pixels[i + 1] = min(255, int(col[1] + g0))
            pixels[i + 2] = min(255, int(col[2] + b0))
            i += 3

    return pixels


# ---------------------------------------------------------------------------
# PNG output (no Pillow)
# ---------------------------------------------------------------------------


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & _MASK)
    )


def write_png(path: str, width: int, height: int, rgb: bytes) -> None:
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(png)


def add_preview_stars(rgb: bytearray, width: int, height: int, seed: int = 3) -> None:
    """Bake a few stars into a preview only (the app animates its own)."""
    rnd = random.Random(seed)
    for _ in range(140):
        x = rnd.randrange(width)
        y = rnd.randrange(height)
        size = rnd.choice((1, 1, 1, 2, 2, 3))
        tint = rnd.choice(
            ((255, 255, 255), (190, 235, 255), (255, 200, 245), (200, 210, 255))
        )
        for dy in range(-size, size + 1):
            for dx in range(-size, size + 1):
                xx, yy = x + dx, y + dy
                if not (0 <= xx < width and 0 <= yy < height):
                    continue
                dist = math.hypot(dx, dy)
                f = max(0.0, 1.0 - dist / (size + 0.7))
                f = f * f * 0.9
                idx = (yy * width + xx) * 3
                rgb[idx] = min(255, int(rgb[idx] + tint[0] * f))
                rgb[idx + 1] = min(255, int(rgb[idx + 1] + tint[1] * f))
                rgb[idx + 2] = min(255, int(rgb[idx + 2] + tint[2] * f))


def _parse_size(text: str) -> tuple:
    w, _, h = text.lower().partition("x")
    return int(w), int(h)


def main() -> None:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="Bake the SYNA nebula backdrop")
    parser.add_argument("--size", default="480x960", help="WIDTHxHEIGHT")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", default=os.path.join(here, "assets", "images", "nebula_bg.png"))
    parser.add_argument("--preview", default=None, help="extra PNG with stars baked in")
    args = parser.parse_args()

    width, height = _parse_size(args.size)
    started = time.time()
    print(f"rendering {width}x{height} nebula (seed {args.seed}) ...")
    rgb = build_nebula(width, height, args.seed)
    write_png(args.out, width, height, rgb)
    print(f"wrote {args.out} in {time.time() - started:.1f}s")

    if args.preview:
        preview = bytearray(rgb)
        add_preview_stars(preview, width, height, args.seed + 1)
        write_png(args.preview, width, height, preview)
        print(f"wrote {args.preview}")


if __name__ == "__main__":
    main()
