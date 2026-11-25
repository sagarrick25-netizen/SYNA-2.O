"""SYNA 2.0 atmospheric background — soft radial blue/cyan glow.

Stars and orbital particles are intentionally handled by ui/particles.py.
This module paints only the deep navy base and the soft light behind the Orb.
"""
from __future__ import annotations

import math

from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.graphics.texture import Texture
from kivy.uix.widget import Widget

__all__ = ("AnimatedBackground",)

_FRAME_INTERVAL = 1.0 / 30.0
_MAX_DT = 0.05
_BASE_RGBA = (0.004, 0.009, 0.022, 1.0)
_TEXTURE_SIZE = 256
_OUTER_SCALE = 2.25
_INNER_SCALE = 1.28
_GLOW_CENTER_X = 0.50
_GLOW_CENTER_Y = 0.51


def _smoothstep(edge0, edge1, value):
    if value <= edge0:
        return 0.0
    if value >= edge1:
        return 1.0
    t = (value - edge0) / (edge1 - edge0)
    return t * t * (3.0 - 2.0 * t)


def _make_radial_texture(kind):
    """Build a transparent-edge radial gradient once, not on every frame."""
    size = _TEXTURE_SIZE
    pixels = bytearray(size * size * 4)

    for py in range(size):
        ny = (py / (size - 1)) * 2.0 - 1.0
        for px in range(size):
            nx = (px / (size - 1)) * 2.0 - 1.0
            radius = math.sqrt(nx * nx + ny * ny)

            if kind == "outer":
                falloff = (1.0 - _smoothstep(0.04, 1.0, radius)) ** 2.0
                rgb = (8, 48, 112)
                alpha = int(48 * falloff)
            else:
                falloff = (1.0 - _smoothstep(0.02, 1.0, radius)) ** 2.4
                rgb = (8, 112, 178)
                alpha = int(34 * falloff)

            i = (py * size + px) * 4
            pixels[i:i + 4] = bytes((*rgb, alpha))

    texture = Texture.create(size=(size, size), colorfmt="rgba")
    texture.blit_buffer(bytes(pixels), colorfmt="rgba", bufferfmt="ubyte")
    texture.wrap = "clamp_to_edge"
    texture.mag_filter = "linear"
    texture.min_filter = "linear"
    return texture


class AnimatedBackground(Widget):
    """Dark backdrop with a broad blue halo and a subtle cyan core glow."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._disposed = False
        self._running = True
        self._event = None
        self.animation_time = 0.0

        self._outer_texture = _make_radial_texture("outer")
        self._inner_texture = _make_radial_texture("inner")

        with self.canvas.before:
            self.bg_color = Color(*_BASE_RGBA)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)

            self.outer_glow_color = Color(1, 1, 1, 0.86)
            self.outer_glow = Rectangle(
                texture=self._outer_texture, pos=(0, 0), size=(0, 0)
            )

            self.inner_glow_color = Color(1, 1, 1, 0.84)
            self.inner_glow = Rectangle(
                texture=self._inner_texture, pos=(0, 0), size=(0, 0)
            )

        self.bind(pos=self.update_layout, size=self.update_layout)
        self.update_layout()
        self._event = Clock.schedule_interval(self.animate, _FRAME_INTERVAL)

    def update_layout(self, *_args):
        if self._disposed:
            return

        x, y = self.pos
        width, height = self.size
        self.bg_rect.pos = (x, y)
        self.bg_rect.size = (width, height)

        short_side = min(width, height)
        if short_side <= 0:
            return

        cx = x + width * _GLOW_CENTER_X
        cy = y + height * _GLOW_CENTER_Y

        outer_d = short_side * _OUTER_SCALE
        self.outer_glow.size = (outer_d, outer_d)
        self.outer_glow.pos = (cx - outer_d / 2, cy - outer_d / 2)

        inner_d = short_side * _INNER_SCALE
        self.inner_glow.size = (inner_d, inner_d)
        self.inner_glow.pos = (cx - inner_d / 2, cy - inner_d / 2)

    def animate(self, dt):
        if self._disposed or not self._running:
            self._event = None
            return False
        if dt <= 0:
            return True

        self.animation_time += min(dt, _MAX_DT)
        t = self.animation_time
        self.outer_glow_color.a = 0.86 + 0.05 * math.sin(t * 0.34)
        self.inner_glow_color.a = 0.84 + 0.045 * math.sin(t * 0.43 + 1.1)
        return True

    def stop_animation(self):
        if self._disposed:
            return
        self._running = False
        self._cancel_event()

    def start_animation(self):
        if self._disposed:
            return False
        self._running = True
        if self._event is None:
            self._event = Clock.schedule_interval(self.animate, _FRAME_INTERVAL)
        return self._event is not None

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        self._running = False
        self._cancel_event()
        self.unbind(pos=self.update_layout, size=self.update_layout)
        self._outer_texture = None
        self._inner_texture = None

    def _cancel_event(self):
        event = self._event
        self._event = None
        if event is not None:
            event.cancel()
