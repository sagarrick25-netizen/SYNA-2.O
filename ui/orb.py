"""
SYNA 2.0 - Plasma Orb Component

Reusable shader-based orb widget for the main SYNA application.

Usage:
    from ui.orb import PlasmaOrb

    orb = PlasmaOrb()
    orb.set_state("listening")

Supported states:
    idle, listening, thinking, speaking, error

Compatibility:
    AnimatedOrb is retained as an alias of PlasmaOrb.
"""

import logging

from kivy.clock import Clock
from kivy.graphics import Color, Rectangle, RenderContext
from kivy.uix.widget import Widget

log = logging.getLogger(__name__)


# ---------------------------------------------------------
# PLASMA FRAGMENT SHADER
# ---------------------------------------------------------

FRAGMENT_SHADER = """
$HEADER$

uniform vec2 u_resolution;
uniform vec2 u_orb_pos;
uniform float u_time;
uniform vec3 u_core_col;
uniform vec3 u_outer_col;
uniform float u_energy;
uniform float u_state_mode;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise2d(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

void main(void) {
    vec2 res = max(u_resolution, vec2(1.0, 1.0));
    float min_dim = max(1.0, min(res.x, res.y));
    vec2 center = u_orb_pos + 0.5 * res;
    vec2 uv = (gl_FragCoord.xy - center) / min_dim;
    
    float r = length(uv);
    float angle = atan(uv.y, uv.x);
    
    float state_wave = 0.0;
    float error_pulse = 1.0;
    if (u_state_mode < 0.5) {
        state_wave = 0.010 * sin(u_time * 1.7);
    } else if (u_state_mode < 1.5) {
        state_wave = 0.018 * sin(r * 32.0 - u_time * 4.8) * smoothstep(0.28, 0.02, r);
    } else if (u_state_mode < 2.5) {
        state_wave = 0.022 * sin(angle * 3.0 + r * 20.0 - u_time * 6.2);
    } else if (u_state_mode < 3.5) {
        float beat = 0.5 + 0.5 * sin(u_time * 8.5) * cos(u_time * 3.6);
        state_wave = 0.026 * beat * sin(r * 18.0 - u_time * 7.2);
    } else {
        // ERROR: distinct red/orange warning pulse and radial/angular energy wave
        error_pulse = 0.68 + 0.32 * sin(u_time * 6.5);
        float warn_ring = sin(r * 28.0 - u_time * 9.5) * smoothstep(0.32, 0.01, r);
        float warn_arc = cos(angle * 4.0 + u_time * 4.5);
        state_wave = (0.028 * warn_ring + 0.010 * warn_arc * smoothstep(0.28, 0.04, r)) * error_pulse;
    }
    
    float r_eff = max(0.001, r - state_wave);
    float swirl = angle + 2.4 * r_eff - u_time * (0.65 + 0.45 * u_energy);
    vec2 q = vec2(cos(swirl), sin(swirl)) * (r_eff * 5.2 + 0.65);
    
    float n1 = noise2d(q + vec2(u_time * 0.22, -u_time * 0.18)) * 0.65
             + noise2d(q * 2.0 - vec2(u_time * 0.30, u_time * 0.20)) * 0.35;
             
    // Compact centered cyan/blue core (or red/orange energy in ERROR mode)
    float core_glow = exp(-r_eff * r_eff * 42.0) * (0.85 + 0.32 * sin(u_time * 2.2));
    float inner_band = smoothstep(0.25, 0.02, r_eff) * pow(clamp(n1 * 1.2, 0.0, 1.0), 1.5);
    float arc_wave = exp(-pow((r_eff - 0.130 - 0.028 * sin(angle * 2.0 + u_time)), 2.0) * 240.0);
    arc_wave *= smoothstep(0.1, 0.9, sin(angle + 0.8));
    
    float primary_boost = (u_state_mode >= 3.5) ? (0.85 + 0.45 * error_pulse) : 1.0;
    vec3 cyan_part = u_core_col * (core_glow * 1.35 + inner_band * 0.95 + arc_wave * 0.72) * primary_boost;
    
    // Compact centered violet/magenta rim & bloom (or orange warning bloom in ERROR mode)
    float sphere_mask = smoothstep(0.24, 0.13, r_eff);
    float rim_ring = exp(-pow((r_eff - 0.198), 2.0) * 420.0) * (0.65 + 0.45 * n1);
    float outer_bloom = exp(-r_eff * r_eff * 14.0) * (0.42 + 0.25 * u_energy);
    
    float outer_boost = (u_state_mode >= 3.5) ? (0.90 + 0.40 * error_pulse) : 1.0;
    vec3 violet_part = u_outer_col * (rim_ring * 1.25 + outer_bloom * 0.60 * sphere_mask) * outer_boost;
    
    // Combine the glowing parts
    vec3 emission = clamp(cyan_part + violet_part, 0.0, 1.0);
    
    // --- ALPHA BLENDING CORRECTION ---
    // Use the max color channel to determine the glow's brightness
    float brightness = max(emission.r, max(emission.g, emission.b));
    
    // Keep the very center of the orb completely solid
    float core_alpha = smoothstep(0.22, 0.05, r_eff);
    
    // Fade out at the widget boundaries to prevent a hard rectangular box
    // r_eff goes from 0 at center to 0.5 at the shorter edge.
    float edge_fade = 1.0 - smoothstep(0.38, 0.48, r_eff);
    
    // Combine the bright glow and the solid core
    float alpha = clamp(max(brightness * 1.5, core_alpha) * edge_fade, 0.0, 1.0);
    
    // Add the dark background color back to match the original look, without creating a box
    vec3 bg = vec3(0.012, 0.014, 0.032);
    vec3 final_col = emission + bg;
    
    // Use straight alpha output (Kivy's default GL blending handles this correctly)
    gl_FragColor = vec4(clamp(final_col, 0.0, 1.0), alpha);
}
"""


# ---------------------------------------------------------
# PLASMA ORB WIDGET
# ---------------------------------------------------------

class PlasmaOrb(Widget):
    """New shader-based visual orb."""

    FRAME_INTERVAL = 1.0 / 30.0
    MAX_DELTA = 0.05

    # Visual states supported by PlasmaOrb
    STATE_CONFIG = {
        "idle": {
            "mode": 0.0,
            "core": (0.20, 0.82, 1.00),
            "outer": (0.72, 0.22, 1.00),
            "energy": 0.25,
        },
        "listening": {
            "mode": 1.0,
            "core": (0.12, 0.95, 0.88),
            "outer": (0.62, 0.30, 1.00),
            "energy": 0.58,
        },
        "thinking": {
            "mode": 2.0,
            "core": (0.45, 0.58, 1.00),
            "outer": (0.85, 0.20, 0.95),
            "energy": 0.78,
        },
        "speaking": {
            "mode": 3.0,
            "core": (0.30, 0.88, 1.00),
            "outer": (0.78, 0.26, 1.00),
            "energy": 0.96,
        },
        "error": {
            "mode": 4.0,
            "core": (1.00, 0.14, 0.08),
            "outer": (1.00, 0.44, 0.05),
            "energy": 0.90,
        },
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self._time = 0.0
        self._shader_ok = True
        self._shader_ctx = None
        self._bg_rect = None
        self._clock_event = None
        self._disposed = False
        self._running = True

        # Start in idle state
        self.current_state = "idle"
        self._cur_core = list(self.STATE_CONFIG["idle"]["core"])
        self._cur_outer = list(self.STATE_CONFIG["idle"]["outer"])
        self._cur_energy = self.STATE_CONFIG["idle"]["energy"]
        self._cur_mode = self.STATE_CONFIG["idle"]["mode"]

        self._build_canvas()

        self.bind(pos=self._sync_geometry, size=self._sync_geometry)
        self._sync_geometry()

        # Schedule animation if attached to parent
        self.bind(parent=self._on_parent)

    def _build_canvas(self):
        self.canvas.clear()
        self._bg_rect = None
        try:
            self._shader_ctx = RenderContext(
                use_parent_projection=True, use_parent_modelview=True
            )
            self._shader_ctx.shader.fs = FRAGMENT_SHADER
            with self._shader_ctx:
                Color(1, 1, 1, 1)
                self._bg_rect = Rectangle(pos=self.pos, size=self.size)
            self.canvas.add(self._shader_ctx)
            self._shader_ok = True
        except Exception as exc:
            self._shader_ok = False
            self._shader_ctx = None
            self._bg_rect = None
            log.exception(
                "PlasmaOrb shader initialization failed (%s); leaving background transparent",
                exc,
            )

    def _sync_geometry(self, *_args):
        if self._bg_rect:
            self._bg_rect.pos = self.pos
            self._bg_rect.size = self.size

    def _on_parent(self, _instance, parent):
        if self._disposed:
            self._cancel_animation()
            return

        if parent is None:
            self._cancel_animation()
        elif self._running:
            self._schedule_animation()

    def _schedule_animation(self):
        if self._disposed or not self._running or self.parent is None:
            return
        if self._clock_event is None:
            self._clock_event = Clock.schedule_interval(
                self._update, self.FRAME_INTERVAL
            )

    def _cancel_animation(self):
        if self._clock_event is not None:
            self._clock_event.cancel()
            self._clock_event = None

    def _update_shader_uniforms(self, w: float, h: float) -> None:
        if not self._shader_ok or self._shader_ctx is None:
            return
        try:
            self._shader_ctx["u_resolution"] = (float(w), float(h))
            self._shader_ctx["u_orb_pos"] = (float(self.x), float(self.y))
            self._shader_ctx["u_time"] = float(self._time)
            self._shader_ctx["u_core_col"] = tuple(self._cur_core)
            self._shader_ctx["u_outer_col"] = tuple(self._cur_outer)
            self._shader_ctx["u_energy"] = float(self._cur_energy)
            self._shader_ctx["u_state_mode"] = float(self._cur_mode)
        except Exception as exc:
            self._shader_ok = False
            log.exception("PlasmaOrb shader uniform update failed (%s)", exc)

    def _update(self, dt):
        if self._disposed or not self._running or self.parent is None:
            self._clock_event = None
            return False

        try:
            dt = min(dt, self.MAX_DELTA)
            self._time += dt

            cfg = self.STATE_CONFIG.get(self.current_state, self.STATE_CONFIG["idle"])
            lerp = min(1.0, dt * 4.5)

            for i in range(3):
                self._cur_core[i] += (cfg["core"][i] - self._cur_core[i]) * lerp
                self._cur_outer[i] += (cfg["outer"][i] - self._cur_outer[i]) * lerp

            self._cur_energy += (cfg["energy"] - self._cur_energy) * lerp
            self._cur_mode += (cfg["mode"] - self._cur_mode) * min(1.0, dt * 12.0)

            w, h = self.size
            if w <= 1 or h <= 1:
                return True

            if self._bg_rect:
                self._bg_rect.pos = self.pos
                self._bg_rect.size = (w, h)

            self._update_shader_uniforms(float(w), float(h))

        except Exception as exc:
            log.exception("PlasmaOrb._update failed (%s)", exc)

        return True

    def set_state(self, state_name):
        """Accepts native and operational states, mapping them safely."""
        if self._disposed:
            return False

        if not isinstance(state_name, str):
            log.warning("PlasmaOrb.set_state ignored non-string state: %r", state_name)
            return False

        normalized = state_name.strip().lower()

        if normalized == "processing":
            normalized = "thinking"

        if normalized not in self.STATE_CONFIG:
            log.warning("PlasmaOrb.set_state ignored unknown state: %r", state_name)
            return False

        self.current_state = normalized
        return True

    def stop_animation(self):
        if self._disposed:
            return
        self._running = False
        self._cancel_animation()

    def start_animation(self):
        if self._disposed:
            return False
        self._running = True
        self._schedule_animation()
        return True

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        self._running = False
        self._cancel_animation()
        self.canvas.clear()


# Backward-compatible alias
AnimatedOrb = PlasmaOrb