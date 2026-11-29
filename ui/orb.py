
"""
SYNA 2.0 - Plasma Orb Component

Reusable shader-based orb widget for the main SYNA application.

Usage:
    from ui.orb import PlasmaOrb

    orb = PlasmaOrb()
    orb.set_state("listening")

Supported states:
    idle, listening, thinking, speaking, processing, error

Compatibility:
    AnimatedOrb is retained as an alias of PlasmaOrb.
"""

import logging
from math import exp

from kivy.clock import Clock
from kivy.graphics import Color, RenderContext, Rectangle
from kivy.uix.widget import Widget


# ---------------------------------------------------------
# PLASMA FRAGMENT SHADER
# PRESERVED FROM EXISTING IMPLEMENTATION
# ---------------------------------------------------------

FRAGMENT_SHADER = """
#ifdef GL_ES
precision highp float;
#endif

varying vec2 tex_coord0;

uniform float u_time;
uniform vec2 u_resolution;
uniform vec3 u_state_color;
uniform float u_state_mix;
uniform float u_state_pulse;
uniform float u_pulse_rate;

#define PI 3.14159265

vec3 rotateY(vec3 p, float a) {
    float c = cos(a);
    float s = sin(a);
    return vec3(p.x*c - p.z*s, p.y, p.x*s + p.z*c);
}

vec3 rotateX(vec3 p, float a) {
    float c = cos(a);
    float s = sin(a);
    return vec3(p.x, p.y*c - p.z*s, p.y*s + p.z*c);
}

float plasmaPattern(vec3 p, float t) {
    float a = sin(p.x*15.0 + t*1.8);
    float b = sin(p.y*18.0 - t*1.5);
    float c = sin(p.z*17.0 + t*1.3);
    float d = sin((p.x+p.y+p.z)*22.0
                  + sin(p.y*10.0+t)*2.0);

    return (a+b+c+d)*0.25;
}

void main() {

    vec2 uv = (tex_coord0 - 0.5)*2.0;

    float aspect = u_resolution.x / max(u_resolution.y, 1.0);
    uv.x *= aspect;

    vec3 ro = vec3(0.0, 0.0, 3.0);
    vec3 rd = normalize(vec3(uv, -1.9));

    float radius = 0.83;

    float b = dot(ro, rd);
    float c = dot(ro, ro) - radius*radius;
    float h = b*b-c;

    vec3 color = vec3(0.0);
    float alpha = 0.0;

    float screenDist = length(uv);

    // Soft aura outside the sphere
    float aura = exp(-abs(screenDist-0.75)*9.0);
    color += vec3(0.015, 0.20, 0.50)*aura*0.65;
    alpha = aura*0.40;

    if (h > 0.0) {

        float t = -b-sqrt(h);
        vec3 p = ro+rd*t;
        vec3 normal = normalize(p);

        vec3 q = rotateY(p, u_time*0.32);
        q = rotateX(q, sin(u_time*0.25)*0.25);

        float pattern = plasmaPattern(q, u_time);

        // Flowing plasma veins
        float veins = pow(
            max(0.0, 1.0-abs(pattern)),
            5.0
        );

        // Electric filaments
        float lightningWave = sin(
            q.x*34.0 + q.y*27.0 + q.z*31.0
            + sin(q.y*18.0+u_time*2.0)*2.0
            + u_time*3.0
        );

        float lightning = pow(
            max(0.0, 1.0-abs(lightningWave)),
            16.0
        );

        lightning *= 0.35 + veins;

        vec3 viewDir = normalize(ro-p);
        vec3 lightDir = normalize(vec3(-0.6,0.8,1.5));

        float diffuse = max(dot(normal,lightDir),0.0);

        float fresnel = pow(
            1.0-max(dot(normal,viewDir),0.0),
            2.5
        );

        float specular = pow(
            max(dot(reflect(-lightDir,normal),viewDir),0.0),
            30.0
        );

        // Original plasma surface
        vec3 base = vec3(0.008,0.035,0.13);
        vec3 cyan = vec3(0.015,0.55,0.95);
        vec3 electricBlue = vec3(0.18,0.75,1.0);

        vec3 surface = base;
        surface += cyan*veins*1.8;
        surface += electricBlue*lightning*2.2;

        surface *= 0.35+diffuse*0.9;

        // Central energy core
        float corePulse = 0.82+0.18*sin(
            u_time*3.0*u_pulse_rate
        );

        float core = exp(-dot(p.xy,p.xy)*13.0);

        surface += vec3(0.04,0.48,0.95)
                   *core*1.8*corePulse;

        surface += vec3(0.40,0.85,1.0)
                   *pow(core,3.0)*1.8;

        // Outer electric rim
        surface += vec3(0.02,0.55,1.0)*fresnel*1.5;
        surface += vec3(0.65,0.90,1.0)*specular*1.2;

        color = surface;
        alpha = 1.0;
    }

    // State-specific colour
    color *= mix(
        vec3(1.0),
        u_state_color,
        u_state_mix
    );

    // State-specific breathing pulse
    float pulse = 0.94 + (0.06 + u_state_pulse)
                  * sin(u_time*2.0*u_pulse_rate);

    color *= pulse;

    // Tone mapping
    color = color/(vec3(1.0)+color);
    color = pow(color,vec3(0.85));

    gl_FragColor = vec4(color,alpha);
}
"""


# ---------------------------------------------------------
# PLASMA ORB WIDGET
# ---------------------------------------------------------

class _LegacyPlasmaOrb(Widget):

    FRAME_INTERVAL = 1.0 / 30.0
    MAX_DELTA = 0.05

    # Original state profiles preserved
    STATE_PROFILES = {

        "idle": {
            "speed": 1.00,
            "color": (1.00, 1.00, 1.00),
            "mix": 0.00,
            "pulse": 0.00,
            "pulse_rate": 1.00,
        },

        "listening": {
            "speed": 1.55,
            "color": (0.42, 0.92, 1.00),
            "mix": 0.32,
            "pulse": 0.12,
            "pulse_rate": 1.65,
        },

        "thinking": {
            "speed": 0.72,
            "color": (0.70, 0.43, 1.00),
            "mix": 0.48,
            "pulse": 0.08,
            "pulse_rate": 0.72,
        },

        "speaking": {
            "speed": 1.25,
            "color": (0.34, 1.00, 0.88),
            "mix": 0.34,
            "pulse": 0.27,
            "pulse_rate": 2.25,
        },

        "processing": {
            "speed": 2.10,
            "color": (0.48, 0.52, 1.00),
            "mix": 0.52,
            "pulse": 0.18,
            "pulse_rate": 2.80,
        },

        "error": {
            "speed": 1.05,
            "color": (1.00, 0.055, 0.10),
            "mix": 0.94,
            "pulse": 0.48,
            "pulse_rate": 2.60,
        },
    }

    TRANSITION_SPEED = 3.8

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.time = 0.0
        self.state = "idle"

        self._current_profile = self._copy_profile(
            self.STATE_PROFILES["idle"]
        )

        self._target_profile = self._copy_profile(
            self.STATE_PROFILES["idle"]
        )

        self._time_speed = self._current_profile["speed"]

        # Lifecycle management
        self._running = True
        self._disposed = False
        self._clock_event = None

        # Shader canvas
        self.canvas = RenderContext(
            use_parent_projection=True,
            use_parent_modelview=True,
        )

        self.canvas.shader.fs = FRAGMENT_SHADER

        # Uniform initialization
        self.canvas["u_time"] = 0.0

        self.canvas["u_state_color"] = (
            1.0, 1.0, 1.0
        )

        self.canvas["u_state_mix"] = 0.0
        self.canvas["u_state_pulse"] = 0.0
        self.canvas["u_pulse_rate"] = 1.0

        with self.canvas:

            self.rect = Rectangle(
                pos=self.pos,
                size=self.size,
            )

        # Widget synchronization
        self.bind(
            pos=self.update_rect,
            size=self.update_rect,
        )

        self.update_rect()

        # Clock starts when the widget gets a parent.
        # This avoids scheduling an animation for an unattached widget.

    # -----------------------------------------------------
    # RESOLUTION AND POSITION
    # -----------------------------------------------------

    def update_rect(self, *_args):

        if self._disposed:
            return

        self.rect.pos = self.pos
        self.rect.size = self.size

        self.canvas["u_resolution"] = (
            max(float(self.width), 1.0),
            max(float(self.height), 1.0),
        )

    # -----------------------------------------------------
    # CLOCK SCHEDULER
    # -----------------------------------------------------

    def _schedule_animation(self):

        if self._disposed:
            return False

        if not self._running:
            return False

        if self.parent is None:
            return False

        # Prevent duplicate Clock events
        if self._clock_event is not None:
            return True

        self._clock_event = Clock.schedule_interval(
            self.update_shader,
            self.FRAME_INTERVAL,
        )

        return True

    # -----------------------------------------------------
    # CLOCK CANCELLATION
    # -----------------------------------------------------

    def _cancel_animation(self):

        event = self._clock_event

        # Clear reference before cancellation
        self._clock_event = None

        if event is not None:
            event.cancel()

    # -----------------------------------------------------
    # SHADER UPDATE
    # -----------------------------------------------------

    def update_shader(self, dt):

        # Protect against callbacks after stop/disposal/detach
        if (
            self._disposed
            or not self._running
            or self.parent is None
        ):
            self._clock_event = None
            return False

        # Bound delta time
        dt = max(
            0.0,
            min(float(dt), self.MAX_DELTA)
        )

        # Smooth state transition
        amount = 1.0 - exp(
            -self.TRANSITION_SPEED * dt
        )

        current = self._current_profile
        target = self._target_profile

        # Numeric profile interpolation
        current["speed"] += (
            target["speed"] - current["speed"]
        ) * amount

        current["mix"] += (
            target["mix"] - current["mix"]
        ) * amount

        current["pulse"] += (
            target["pulse"] - current["pulse"]
        ) * amount

        current["pulse_rate"] += (
            target["pulse_rate"] - current["pulse_rate"]
        ) * amount

        # RGB interpolation
        current_color = current["color"]
        target_color = target["color"]

        red = current_color[0] + (
            target_color[0] - current_color[0]
        ) * amount

        green = current_color[1] + (
            target_color[1] - current_color[1]
        ) * amount

        blue = current_color[2] + (
            target_color[2] - current_color[2]
        ) * amount

        current["color"] = (red, green, blue)

        # Animation time
        self._time_speed = current["speed"]
        self.time += dt * self._time_speed

        # Shader uniforms
        self.canvas["u_time"] = self.time
        self.canvas["u_state_color"] = current["color"]
        self.canvas["u_state_mix"] = current["mix"]
        self.canvas["u_state_pulse"] = current["pulse"]
        self.canvas["u_pulse_rate"] = current["pulse_rate"]

        return True

    # -----------------------------------------------------
    # PROFILE UTILITIES
    # -----------------------------------------------------

    @staticmethod
    def _copy_profile(profile):

        return {
            key: tuple(value) if isinstance(value, tuple) else value
            for key, value in profile.items()
        }

    # -----------------------------------------------------
    # STATE CONTROL
    # -----------------------------------------------------

    def set_state(self, state_name):

        if self._disposed:
            return False

        if not isinstance(state_name, str):
            return False

        state_name = state_name.strip().lower()

        if state_name not in self.STATE_PROFILES:
            return False

        self.state = state_name

        self._target_profile = self._copy_profile(
            self.STATE_PROFILES[state_name]
        )

        return True

    # -----------------------------------------------------
    # STOP ANIMATION
    # -----------------------------------------------------

    def stop_animation(self):

        if self._disposed:
            return

        self._running = False
        self._cancel_animation()

    # -----------------------------------------------------
    # START ANIMATION
    # -----------------------------------------------------

    def start_animation(self):

        if self._disposed:
            return False

        self._running = True

        return self._schedule_animation()

    # -----------------------------------------------------
    # PARENT / ATTACHMENT LIFECYCLE
    # -----------------------------------------------------

    def on_parent(self, _widget, parent):

        if self._disposed:
            self._cancel_animation()
            return

        if parent is None:

            # Detach: cancel event but retain running intent.
            # Reattachment can resume automatically.
            self._cancel_animation()

        elif self._running:

            # Attach or reattach: schedule one event.
            self._schedule_animation()

    # -----------------------------------------------------
    # PERMANENT DISPOSAL
    # -----------------------------------------------------

    def dispose(self):

        if self._disposed:
            return

        self._disposed = True
        self._running = False

        self._cancel_animation()


# Backward-compatible class name
FRAGMENT_SHADER_V2 = """
$HEADER$
uniform vec2 u_resolution;
uniform float u_time;
uniform vec3 u_core_col;
uniform vec3 u_outer_col;
uniform float u_energy;
uniform float u_state_mode;

float hash21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise2d(vec2 p) {
    vec2 i = floor(p); vec2 f = fract(p); vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x), mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x), u.y);
}
void main(void) {
    vec2 res = max(u_resolution, vec2(1.0)); float min_dim = max(1.0, min(res.x, res.y));
    vec2 uv = (gl_FragCoord.xy - 0.5 * res) / min_dim; float r = length(uv); float angle = atan(uv.y, uv.x);
    float state_wave = 0.0;
    if (u_state_mode < 0.5) state_wave = 0.010 * sin(u_time * 1.7);
    else if (u_state_mode < 1.5) state_wave = 0.018 * sin(r * 32.0 - u_time * 4.8) * smoothstep(0.28, 0.02, r);
    else if (u_state_mode < 2.5) state_wave = 0.022 * sin(angle * 3.0 + r * 20.0 - u_time * 6.2);
    else { float beat = 0.5 + 0.5 * sin(u_time * 8.5) * cos(u_time * 3.6); state_wave = 0.026 * beat * sin(r * 18.0 - u_time * 7.2); }
    float r_eff = max(0.001, r - state_wave); float swirl = angle + 2.4 * r_eff - u_time * (0.65 + 0.45 * u_energy);
    vec2 q = vec2(cos(swirl), sin(swirl)) * (r_eff * 5.2 + 0.65);
    float n1 = noise2d(q + vec2(u_time * 0.22, -u_time * 0.18)) * 0.65 + noise2d(q * 2.0 - vec2(u_time * 0.30, u_time * 0.20)) * 0.35;
    float core_glow = exp(-r_eff * r_eff * 42.0) * (0.85 + 0.32 * sin(u_time * 2.2));
    float inner_band = smoothstep(0.25, 0.02, r_eff) * pow(clamp(n1 * 1.2, 0.0, 1.0), 1.5);
    float arc_wave = exp(-pow((r_eff - 0.130 - 0.028 * sin(angle * 2.0 + u_time)), 2.0) * 240.0) * smoothstep(0.1, 0.9, sin(angle + 0.8));
    vec3 cyan_part = u_core_col * (core_glow * 1.35 + inner_band * 0.95 + arc_wave * 0.72);
    float sphere_mask = smoothstep(0.24, 0.13, r_eff); float rim_ring = exp(-pow((r_eff - 0.198), 2.0) * 420.0) * (0.65 + 0.45 * n1);
    float outer_bloom = exp(-r_eff * r_eff * 14.0) * (0.42 + 0.25 * u_energy);
    vec3 violet_part = u_outer_col * (rim_ring * 1.25 + outer_bloom * 0.60 * sphere_mask);
    gl_FragColor = vec4(clamp(vec3(0.012, 0.014, 0.032) + cyan_part + violet_part, 0.0, 1.0), 1.0);
}
"""


class PlasmaOrb(Widget):
    """Compact cyan/violet GLSL Orb driven by ``AnimationController``."""

    FRAME_INTERVAL = 1.0 / 30.0
    MAX_DELTA = 0.05
    TRANSITION_SPEED = 4.5
    TEST_STATES = ("idle", "listening", "thinking", "speaking")
    STATE_PROFILES = {
        "idle": {"mode": 0.0, "core": (0.20, 0.82, 1.00), "outer": (0.72, 0.22, 1.00), "energy": 0.25},
        "listening": {"mode": 1.0, "core": (0.12, 0.95, 0.88), "outer": (0.62, 0.30, 1.00), "energy": 0.58},
        "thinking": {"mode": 2.0, "core": (0.45, 0.58, 1.00), "outer": (0.85, 0.20, 0.95), "energy": 0.78},
        "speaking": {"mode": 3.0, "core": (0.30, 0.88, 1.00), "outer": (0.78, 0.26, 1.00), "energy": 0.96},
        "processing": {"mode": 2.0, "core": (0.38, 0.56, 1.00), "outer": (0.90, 0.24, 0.94), "energy": 0.88},
        "error": {"mode": 3.0, "core": (1.00, 0.18, 0.30), "outer": (1.00, 0.12, 0.58), "energy": 0.72},
    }

    def __init__(self, auto_cycle_sec=None, **kwargs):
        super().__init__(**kwargs)
        self.time = 0.0; self.state = "idle"; self._disposed = False; self._running = True
        self._clock_event = None; self._auto_cycle_event = None; self._test_state_index = 0
        self._shader_ok = False; self._shader_ctx = None
        profile = self.STATE_PROFILES[self.state]
        self._current_core = list(profile["core"]); self._current_outer = list(profile["outer"])
        self._current_energy = profile["energy"]; self._current_mode = profile["mode"]; self._target_profile = profile
        self._build_canvas(); self.bind(pos=self.update_rect, size=self.update_rect); self.update_rect()
        if auto_cycle_sec is not None and float(auto_cycle_sec) > 0.0:
            self._auto_cycle_event = Clock.schedule_interval(self._advance_test_state, float(auto_cycle_sec))

    def _build_canvas(self):
        try:
            self.canvas = RenderContext(use_parent_projection=True, use_parent_modelview=True)
            self.canvas.shader.fs = FRAGMENT_SHADER_V2
            if not getattr(self.canvas.shader, "success", True): raise RuntimeError("Orb shader did not compile")
            self._shader_ctx = self.canvas; self._shader_ok = True
            with self.canvas: self.rect = Rectangle(pos=self.pos, size=self.size)
        except Exception:
            logging.getLogger(__name__).exception("Orb shader unavailable; using static fallback")
            self._shader_ok = False; self._shader_ctx = None
            try:
                self.canvas.clear()
                with self.canvas:
                    Color(0.012, 0.014, 0.032, 1.0)
                    self.rect = Rectangle(pos=self.pos, size=self.size)
            except Exception: logging.getLogger(__name__).exception("Orb fallback initialization failed")

    def update_rect(self, *_args):
        if self._disposed or not hasattr(self, "rect"): return
        self.rect.pos = self.pos; self.rect.size = self.size
        if self._shader_ok and self._shader_ctx is not None:
            self._shader_ctx["u_resolution"] = (max(float(self.width), 1.0), max(float(self.height), 1.0))

    def _schedule_animation(self):
        if self._disposed or not self._running or self.parent is None: return False
        if self._clock_event is None: self._clock_event = Clock.schedule_interval(self.update_shader, self.FRAME_INTERVAL)
        return True

    def _cancel_animation(self):
        event, self._clock_event = self._clock_event, None
        if event is not None: event.cancel()

    def update_shader(self, dt):
        if self._disposed or not self._running or self.parent is None:
            self._clock_event = None; return False
        dt = max(0.0, min(float(dt), self.MAX_DELTA)); amount = 1.0 - exp(-self.TRANSITION_SPEED * dt); target = self._target_profile
        for index in range(3):
            self._current_core[index] += (target["core"][index] - self._current_core[index]) * amount
            self._current_outer[index] += (target["outer"][index] - self._current_outer[index]) * amount
        self._current_energy += (target["energy"] - self._current_energy) * amount; self._current_mode = target["mode"]; self.time += dt
        if self._shader_ok and self._shader_ctx is not None:
            try:
                self._shader_ctx["u_resolution"] = (max(float(self.width), 1.0), max(float(self.height), 1.0))
                self._shader_ctx["u_time"] = self.time; self._shader_ctx["u_core_col"] = tuple(self._current_core)
                self._shader_ctx["u_outer_col"] = tuple(self._current_outer); self._shader_ctx["u_energy"] = self._current_energy; self._shader_ctx["u_state_mode"] = self._current_mode
            except Exception:
                logging.getLogger(__name__).exception("Orb shader update failed")
                self._shader_ok = False
        return True

    def set_state(self, state_name):
        if self._disposed or not isinstance(state_name, str): return False
        profile = self.STATE_PROFILES.get(state_name.strip().lower())
        if profile is None: return False
        self.state = state_name.strip().lower(); self._target_profile = profile; return True

    def _advance_test_state(self, _dt):
        self._test_state_index = (self._test_state_index + 1) % len(self.TEST_STATES)
        self.set_state(self.TEST_STATES[self._test_state_index])

    def stop_animation(self):
        if not self._disposed: self._running = False; self._cancel_animation()

    def start_animation(self):
        if self._disposed: return False
        self._running = True; return self._schedule_animation()

    def on_parent(self, _widget, parent):
        if self._disposed or parent is None: self._cancel_animation()
        elif self._running: self._schedule_animation()

    def dispose(self):
        if self._disposed: return
        self._disposed = True; self._running = False; self._cancel_animation()
        if self._auto_cycle_event is not None: self._auto_cycle_event.cancel(); self._auto_cycle_event = None


AnimatedOrb = PlasmaOrb
