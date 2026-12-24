"""Draws an effect on the graphics card. One set of shaders, the look comes from the effect parameters.

In all textures row 0 is the top of the frame, so uv.y grows downwards and nothing has to be flipped.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

import moderngl
import numpy as np

from .common import ASPECT, MASK_H, MASK_W
from .effects import ASH, FRONTS, SHAPES, SLIDERS, Effect
from .settings import HEIGHT, PARTICLE_SCALE, WIDTH

if TYPE_CHECKING:
    from .video import Background, Matte

MAX_PARTICLES = max(1, int(next(s.high for s in SLIDERS["particles"] if s.key == "particles") * max(PARTICLE_SCALE, 0)))

GLSL_COMMON = """
#version 330
const float ASPECT = %(aspect).8f;
const vec2  A = vec2(ASPECT, 1.0);
uniform vec2  u_origin;      // the point of the hand or the centre of the body
uniform vec4  u_box;         // body bounds: left, top, right, bottom
uniform float u_reach;       // distance from u_origin to the farthest point of the silhouette
uniform float u_wave;        // how many seconds the wave needs to cross the body
uniform float u_pace;        // multiplier of durations: 1 for a 2-second effect
uniform int   u_front;       // position in FRONTS
uniform float u_rough;
uniform float u_block;       // side of a square in frame heights, 0 = no squares
uniform float u_shrink, u_twist;
uniform float u_time;        // animation seconds: 0 the person is whole, the end means they are gone
uniform float u_clock;       // time for flicker and turbulence

float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
float value_noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
    float sum = 0.0, weight = 0.5;
    for (int i = 0; i < 4; i++) {
        sum += weight * value_noise(p);
        p = mat2(1.6, 1.2, -1.2, 1.6) * p + 17.3;
        weight *= 0.5;
    }
    return sum / 0.9375;
}
vec2 rotate(vec2 v, float a) {
    float c = cos(a), s = sin(a);
    return vec2(c * v.x - s * v.y, s * v.x + c * v.y);
}
vec2 snap(vec2 q) {
    return u_block > 0.0 ? (floor(q / u_block) + 0.5) * u_block : q;
}
// The moment when a point of the body crumbles. The same for the mask, the glow and the particles.
float release_time(vec2 uv) {
    vec2 q = snap(uv * A);
    vec2 p = q / A;
    float radial = length(q - u_origin * A) / u_reach;
    vec2 size = max(u_box.zw - u_box.xy, vec2(0.05));
    float noise_part = u_block > 0.0 ? hash(floor(q / u_block))
                                     : clamp((0.65 * fbm(q * 5.0) + 0.35 * fbm(q * 19.0)), 0.0, 1.0);
    float way;
    if (u_front <= 1)      way = radial;
    else if (u_front == 2) way = 1.0 - radial;
    else if (u_front == 3) way = (u_box.w - p.y) / size.y;
    else if (u_front == 4) way = (p.y - u_box.y) / size.y;
    else if (u_front == 5) way = (p.x - u_box.x) / size.x;
    else if (u_front == 6) way = (u_box.z - p.x) / size.x;
    else return (u_block > 0.0 ? noise_part : clamp((noise_part - 0.22) / 0.56, 0.0, 1.0)) * u_wave;
    return clamp(mix(clamp(way, 0.0, 1.0), noise_part, u_rough), 0.0, 1.0) * u_wave;
}
// How far the body has already shrunk and twisted at the moment t.
float warp_amount(float t) {
    return smoothstep(0.0, 1.0, t / (u_wave * 1.15));
}
float twist_angle(float radius, float amount) {
    return u_twist * amount * exp(-2.0 * radius / u_reach);
}
""" % {"aspect": ASPECT}

GLSL_FULLSCREEN = """
#version 330
out vec2 uv;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

# Remembers what every point of the body looked like when the wave reached it: particles take their colour from here.
GLSL_MEMORY = GLSL_COMMON + """
uniform sampler2D t_live, t_mask, t_previous;
uniform bool u_freeze;
in vec2 uv;
out vec4 color;
void main() {
    if (u_freeze && u_time > release_time(uv))
        color = texelFetch(t_previous, ivec2(gl_FragCoord.xy), 0);
    else
        color = vec4(texture(t_live, uv).rgb, texture(t_mask, uv).r);
}
"""

GLSL_COMPOSITE = GLSL_COMMON + """
uniform sampler2D t_live, t_background, t_mask, t_memory;
uniform vec3 u_gain, u_glow1, u_glow2;
uniform float u_glow, u_glow_width, u_haze, u_duration, u_wave_share;
uniform float u_ripple, u_scorch, u_stain, u_glitch;
in vec2 uv;
out vec4 color;
void main() {
    vec2 q = uv * A, o = u_origin * A;
    float progress = u_time / u_duration;
    float fade_in = smoothstep(0.0, 0.12, progress);

    // Where to take the point of the body for this place of the frame. At the start it is the same place.
    vec2 s = q;
    if (u_shrink > 0.0 || u_twist != 0.0) {
        float amount = warp_amount(u_time);
        vec2 r = q - o;
        r = rotate(r, twist_angle(length(r), amount)) / max(1.0 - u_shrink * amount, 0.02);
        s = o + r;
    }
    vec2 split = vec2(0.0);
    if (u_glitch > 0.0) {
        float force = u_glitch * smoothstep(0.0, 0.5, progress / u_wave_share);
        float tick = floor(u_clock * 13.0);
        float strip = floor(q.y * mix(14.0, 46.0, hash(vec2(tick, 3.0))));
        float hit = step(1.0 - 0.55 * force, hash(vec2(strip, tick)));
        s.x += (hash(vec2(strip, tick + 7.0)) - 0.5) * 0.34 * force * hit;
        split = vec2((0.004 + 0.018 * hit) * force, 0.0);
    }
    float age = (u_time - release_time(s / A)) / u_pace;        // < 0: the wave has not arrived yet
    float ahead = smoothstep(-0.32, 0.0, age) * step(age, 0.0) * fade_in;
    s += normalize(s - o + 1e-5) * sin(age * 42.0) * 0.007 * u_ripple * ahead;
    if (u_block > 0.0 && age > -0.30 * fade_in) s = snap(s);

    vec2 b = s / A;
    bool inside = all(greaterThanEqual(b, vec2(0.0))) && all(lessThanEqual(b, vec2(1.0)));
    vec2 body_mask = inside ? texture(t_mask, b).rg : vec2(0.0);
    vec3 body = texture(t_live, b).rgb;
    if (u_glitch > 0.0) {
        body.r = texture(t_live, b + split).r;
        body.b = texture(t_live, b - split).b;
    }
    vec3 tint = mix(u_glow1, u_glow2, smoothstep(0.35, 0.65, fbm(q * 4.0 + u_clock * 0.5)));
    float light = dot(body, vec3(0.3, 0.59, 0.11));
    body = mix(body, vec3(light) * (0.85 - 1.2 * max(u_scorch - 0.45, 0.0)), ahead * u_scorch);
    float colored = u_stain * smoothstep(-0.60, -0.05, age) * fade_in;
    body = mix(body, tint * (0.25 + 0.95 * light), colored);

    // Hot air where the person has just been. It is gone together with the last particles: a room that keeps
    // waving by itself would show where the person is.
    float ghost = 0.0;
    for (int i = 0; i < 8; i++) {
        float a = 0.7854 * float(i);
        ghost += texture(t_memory, uv + vec2(cos(a), sin(a)) / A * 0.035).a;
    }
    float heat = u_haze * sin(3.14159 * clamp((progress - 0.25) / 0.53, 0.0, 1.0)) * ghost / 8.0;
    vec2 swirl = vec2(fbm(q * 8.0 + vec2(0.0, u_clock * 1.7)), fbm(q * 8.0 + vec2(9.1, u_clock * 2.1))) - 0.5;
    vec3 background = clamp(texture(t_background, uv + swirl * 0.030 * heat).rgb * u_gain, 0.0, 1.0);

    // The lower layer: the room. The place of the person is covered with the captured room at once,
    // and after the wave has passed the whole frame fades into it.
    float room = smoothstep(u_wave_share, 1.0, progress);
    vec3 result = mix(texture(t_live, uv).rgb, background, max(room, fade_in * texture(t_mask, uv).g));

    // The upper layer: the part of the body that is still whole. With fade_in = 0 both layers match the live video.
    float gone = smoothstep(0.0, 0.05, age);
    result = mix(result, body, mix(1.0, body_mask.r, fade_in) * float(inside) * (1.0 - gone) * (1.0 - room));

    // The glow of the edge.
    float edge = exp(-pow(age / (0.030 * u_glow_width), 2.0)) * body_mask.r;
    float halo = 0.35 * exp(-pow(age / (0.110 * u_glow_width), 2.0)) * mix(body_mask.g, body_mask.r, 0.6);
    float cracks = 0.55 + 0.9 * fbm(q * 26.0 + u_clock * 0.8);
    float glow = (edge * cracks + halo) * fade_in * (1.0 - room) * u_glow;
    result = mix(result, tint, min(glow * 0.9, 0.92)) + tint * glow * 0.22;
    color = vec4(result.bgr, 1.0);               // the app works with BGR frames
}
"""

GLSL_PARTICLE_VERTEX = GLSL_COMMON + """
uniform sampler2D t_memory;
uniform vec3 u_glow1, u_glow2;
uniform vec2 u_wind;
uniform float u_life, u_size, u_glow, u_tint, u_turbulence, u_burst, u_pull, u_swirl;
in vec2 in_home;
in vec4 in_random;
out vec4 v_color;
void main() {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);      // outside the frame: the particle is invisible
    gl_PointSize = 1.0;
    v_color = vec4(0.0);
    float released = release_time(in_home);
    float age = u_time - released;
    float k = age / (u_life * mix(0.65, 1.0, in_random.x));
    vec4 source = textureLod(t_memory, in_home, 0.0);
    if (k <= 0.0 || k >= 1.0 || source.a < 0.3) return;

    // Starts where this point of the body was visible when it crumbled.
    vec2 o = u_origin * A;
    vec2 r = in_home * A - o;
    float amount = warp_amount(released);
    r *= 1.0 - u_shrink * amount;
    r = rotate(r, -twist_angle(length(r), amount));
    vec2 q = o + r;

    vec2 outward = normalize(r + 1e-5);
    float flight = k * k * (1.6 - 0.6 * k);      // slow at first, then the wind picks it up
    vec2 wind = u_wind * vec2(0.35 + 1.1 * in_random.y, 0.35 + 1.1 * in_random.z);
    vec2 turbulence = vec2(fbm(q * 6.0 + vec2(u_clock * 0.5, in_random.w * 2.0)),
                           fbm(q * 6.0 + vec2(in_random.w * 2.0, 7.7 - u_clock * 0.5))) - 0.5;
    vec2 position = q + outward * u_burst * (0.4 + 1.2 * in_random.z) * (1.0 - exp(-7.0 * k))
                  + (wind + turbulence * u_turbulence) * flight;
    if (u_pull > 0.0 || u_swirl != 0.0) {
        vec2 d = position - o;
        d *= 1.0 - u_pull * smoothstep(0.0, 1.0, k);
        position = o + rotate(d, -u_swirl * k * k / (1.0 + 2.5 * length(d)));
    }

    vec3 tint = mix(u_glow1, u_glow2, in_random.w);
    float ember = step(0.90, in_random.w) * (0.6 + 0.4 * sin(u_clock * 25.0 + in_random.x * 40.0));
    float hot = min(u_glow * (0.85 * exp(-7.0 * k) + 0.75 * ember), 1.0);
    hot = max(hot, u_tint * (0.75 + 0.25 * sin(u_clock * 18.0 + in_random.y * 60.0)));
    float alpha = smoothstep(0.0, 0.05, k) * pow(1.0 - k, 1.25);
    vec3 ash = source.rgb * mix(1.0, 0.72, k);
    v_color = vec4(mix(ash, tint * 1.15, hot) * alpha, alpha * (1.0 - 0.7 * u_tint));
    gl_PointSize = u_size * (0.55 + 1.1 * in_random.y * in_random.x) * (1.0 - 0.55 * k);
    gl_Position = vec4(position / A * 2.0 - 1.0, 0.0, 1.0);
}
"""

GLSL_PARTICLE_FRAGMENT = """
#version 330
uniform int u_shape;             // position in SHAPES
in vec4 v_color;
out vec4 color;
void main() {
    vec2 c = gl_PointCoord * 2.0 - 1.0;
    float shape;
    if (u_shape == 1)      shape = 1.0 - smoothstep(0.72, 0.86, max(abs(c.x), abs(c.y)));
    else if (u_shape == 2) shape = 1.0 - smoothstep(0.35, 1.0, length(vec2(c.x * 7.0, c.y)));
    else if (u_shape == 3) shape = clamp((1.0 - sqrt(abs(c.x)) - sqrt(abs(c.y))) * 3.5, 0.0, 1.0)
                                 + 0.25 * exp(-6.0 * dot(c, c));
    else                   shape = 1.0 - smoothstep(0.55, 1.0, length(c));
    if (shape <= 0.0) discard;
    color = vec4(v_color.bgr, v_color.a) * min(shape, 1.0);
}
"""


class EffectRenderer:
    """Draws a frame of the animation. Create and call it from one thread."""

    def __init__(self, ctx: moderngl.Context | None = None) -> None:
        self._owns_ctx = ctx is None
        self._ctx = ctx or moderngl.create_context(standalone=True, require=330)
        self.gpu_name: str = self._ctx.info["GL_RENDERER"]
        ctx = self._ctx
        self._live = self._video_texture()
        self._background = self._video_texture()
        self._mask = ctx.texture((MASK_W, MASK_H), 2, dtype="f1")
        self._memory = [ctx.texture((WIDTH // 2, HEIGHT // 2), 4) for _ in range(2)]
        for texture in (self._mask, *self._memory):
            texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
            texture.repeat_x = texture.repeat_y = False
        self._memory_targets = [ctx.framebuffer([texture]) for texture in self._memory]
        self.result = self._video_texture()                          # the finished frame for the next passes
        self._target = ctx.framebuffer([self.result])

        self._memory_program = ctx.program(GLSL_FULLSCREEN, GLSL_MEMORY)
        self._composite_program = ctx.program(GLSL_FULLSCREEN, GLSL_COMPOSITE)
        self._particle_program = ctx.program(GLSL_PARTICLE_VERTEX, GLSL_PARTICLE_FRAGMENT)
        self._particle_buffer = ctx.buffer(reserve=MAX_PARTICLES * 6 * 4)
        self._memory_pass = ctx.vertex_array(self._memory_program, [])
        self._composite_pass = ctx.vertex_array(self._composite_program, [])
        self._particle_pass = ctx.vertex_array(
            self._particle_program, [(self._particle_buffer, "2f 4f", "in_home", "in_random")])
        self._set(t_live=0, t_background=1, t_mask=2, t_memory=3, t_previous=3,
                  u_origin=(0.5, 0.5), u_box=(0.0, 0.0, 1.0, 1.0), u_reach=1.0)
        self._current = 0
        self._particles = 0
        self._has_body = False
        self._random = np.random.default_rng()
        self.effect = ASH
        self.use_effect(ASH)

    def _video_texture(self) -> moderngl.Texture:
        texture = self._ctx.texture((WIDTH, HEIGHT), 3)
        texture.swizzle = "BGR1"  # OpenCV frames are in BGR order
        texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
        texture.repeat_x = texture.repeat_y = False
        return texture

    def _set(self, **uniforms: Any) -> None:
        for program in (self._memory_program, self._composite_program, self._particle_program):
            for name, value in uniforms.items():
                if name in program:
                    program[name] = value

    def use_effect(self, effect: Effect) -> None:
        """Passes the parameters to the shaders. Can be called in the middle of an animation: the test in the window does it."""
        self.effect = effect
        self._particles = min(int(effect.particles * PARTICLE_SCALE), MAX_PARTICLES)
        wave = effect.seconds * effect.wave
        self._set(
            u_duration=effect.seconds, u_wave=wave, u_wave_share=effect.wave, u_life=effect.seconds - wave,
            u_pace=effect.seconds / 2.0, u_front=FRONTS.index(effect.front), u_rough=effect.roughness,
            u_block=effect.block / HEIGHT, u_glow1=tuple(c / 255 for c in effect.glow1),
            u_glow2=tuple(c / 255 for c in effect.glow2), u_glow=effect.glow, u_glow_width=effect.glow_width,
            u_ripple=effect.ripple, u_scorch=effect.scorch, u_stain=effect.stain, u_shrink=effect.shrink,
            u_twist=effect.twist, u_glitch=effect.glitch, u_haze=effect.haze,
            u_wind=(effect.wind_side, -effect.wind_up), u_turbulence=effect.turbulence, u_burst=effect.burst,
            u_pull=effect.pull, u_swirl=effect.swirl, u_size=effect.size, u_tint=effect.tint,
            u_shape=SHAPES.index(effect.shape))

    def set_background(self, background: Background) -> None:
        self._background.write(background.image)

    def begin(self, matte: Matte, origin: tuple[float, float] | None, effect: Effect) -> None:
        """Prepares an animation: where the wave starts, how far it reaches and where particles are born."""
        self.use_effect(effect)
        rows, columns = np.nonzero(matte.body > 0.4)
        self._has_body = len(rows) > 50
        reach, box = 1.0, (0.0, 0.0, 1.0, 1.0)
        if self._has_body:
            x, y = columns / MASK_W, rows / MASK_H
            if origin is None or effect.front == "center":  # no hand: start from the body centre
                origin = (float(x.mean()), float(y.mean()))
            reach = max(0.15, float(np.percentile(np.hypot((x - origin[0]) * ASPECT, y - origin[1]), 99.5)))
            box = tuple(float(v) for v in (*np.percentile(x, (0.5,)), *np.percentile(y, (0.5,)),
                                           *np.percentile(x, (99.5,)), *np.percentile(y, (99.5,))))
            pick = self._random.integers(0, len(rows), MAX_PARTICLES)
            data = self._random.random((MAX_PARTICLES, 6), dtype=np.float32)
            data[:, 0] = (columns[pick] + data[:, 0]) / MASK_W
            data[:, 1] = (rows[pick] + data[:, 1]) / MASK_H
            self._particle_buffer.write(data)
        self._set(u_origin=origin or (0.5, 0.5), u_reach=reach, u_box=box)

    def render(self, matte: Matte, seconds: float, vanishing: bool) -> np.ndarray:
        self._live.write(np.ascontiguousarray(matte.frame.image))
        self.draw(self._live, matte, seconds, vanishing)
        output = np.empty((HEIGHT, WIDTH, 3), np.uint8)
        self._target.read_into(output, components=3, alignment=1)
        if self._ctx.error != "GL_NO_ERROR":
            raise RuntimeError("OpenGL reported an error while rendering")
        return output

    def draw(self, live: moderngl.Texture, matte: Matte, seconds: float, vanishing: bool) -> None:
        """Draws a frame into self.result and copies nothing to the main memory."""
        ctx = self._ctx
        masks = np.dstack((matte.body, matte.erase))
        self._mask.write((masks * 255.0 + 0.5).astype(np.uint8))
        blue, green, red = (float(g) for g in matte.gain)
        self._set(u_time=float(seconds), u_clock=time.perf_counter() % 1000.0, u_gain=(red, green, blue),
                  u_freeze=vanishing)

        ctx.disable(moderngl.BLEND)
        live.use(0)
        self._background.use(1)
        self._mask.use(2)
        self._memory[self._current].use(3)
        self._current ^= 1
        self._memory_targets[self._current].use()
        self._memory_pass.render(moderngl.TRIANGLES, vertices=3)

        self._memory[self._current].use(3)
        self._target.use()
        self._composite_pass.render(moderngl.TRIANGLES, vertices=3)
        if self._has_body and self._particles:
            ctx.enable(moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)
            ctx.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA)
            self._particle_pass.render(moderngl.POINTS, vertices=self._particles)
            ctx.disable(moderngl.BLEND)

    def release(self) -> None:
        if self._owns_ctx:
            self._ctx.release()
