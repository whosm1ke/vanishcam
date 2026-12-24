"""The frame pipeline on the graphics card: household, the vanishing effect, copies, light, colours.

A frame goes to the graphics card once and comes back once: there are no copies in between.
As in renderer.py, row 0 of any texture is the top of the frame.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import cv2
import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .common import ASPECT, MASK_H, MASK_W
from .effects import Effect
from .light import LAMPS, LightFrame
from .options import LOOKS, opt
from .renderer import GLSL_FULLSCREEN, EffectRenderer
from .settings import HEIGHT, WIDTH

if TYPE_CHECKING:
    from .video import Background, Matte

MAX_SPRITES = 24
GUARD_STYLES = ("room", "blur", "pixels", "ghost", "shadow", "hologram", "frost")
ZONE_STYLES = ("blur", "pixels", "room", "dark")

_NOISE = """
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { return 0.55 * noise(p) + 0.3 * noise(p * 2.1 + 7.3) + 0.15 * noise(p * 4.3 + 1.7); }
"""

# The live frame with strangers and private zones covered.
GLSL_BASE = """
#version 330
const float ASPECT = %(aspect).8f;
uniform sampler2D t_live, t_plate, t_guard, t_mask, t_zones;
uniform vec3 u_gain;
uniform float u_hidden;          // 1 = do not show the person at all
uniform bool u_guard, u_zones;
uniform int u_style, u_zone_style;
uniform float u_strength, u_zone_strength, u_clock;
in vec2 uv;
out vec4 color;
""" % {"aspect": ASPECT} + _NOISE + """
vec3 blurred(sampler2D t, vec2 p, float level) {
    vec3 sum = vec3(0.0);
    float r = exp2(level) / %(height)d.0;
    for (int i = 0; i < 9; i++) sum += textureLod(t, p + vec2((i %% 3 - 1) / ASPECT, i / 3 - 1) * r, level).rgb;
    return sum / 9.0;
}
vec3 blocks(sampler2D t, vec2 p, float size) {
    vec2 cell = vec2(size / ASPECT, size);
    return textureLod(t, (floor(p / cell) + 0.5) * cell, 4.0).rgb;
}
void main() {
    vec3 plate = clamp(texture(t_plate, uv).rgb * u_gain, 0.0, 1.0);
    vec3 live = mix(texture(t_live, uv).rgb, plate, u_hidden);
    vec3 result = live;
    if (u_guard) {
        vec2 g = texture(t_guard, uv).rg;        // r: what to cover, with a margin, g: the silhouette itself
        vec3 cover = plate;
        float light = dot(live, vec3(0.3, 0.59, 0.11));
        if (u_style == 1)      cover = mix(live, blurred(t_live, uv, 3.0 + 3.0 * u_strength), smoothstep(0.0, 0.5, g.r));
        else if (u_style == 2) cover = blocks(t_live, uv, 0.02 + 0.09 * u_strength);
        else if (u_style == 3) cover = mix(plate, live * vec3(0.8, 0.92, 1.1) + 0.05, g.g * 0.55 * u_strength);
        else if (u_style == 4) cover = plate * (1.0 - 0.75 * u_strength * textureLod(t_guard, uv + vec2(0.012, 0.006), 1.0).g);
        else if (u_style == 5) {
            float lines = 0.75 + 0.25 * sin(uv.y * 900.0 + u_clock * 9.0);
            float drop = step(0.04, hash(vec2(floor(uv.y * 60.0), floor(u_clock * 14.0))));
            cover = plate + vec3(0.12, 0.75, 1.0) * (0.18 + light) * lines * drop * g.g * u_strength;
        } else if (u_style == 6) {
            vec2 bend = (vec2(noise(uv * 190.0), noise(uv * 190.0 + 31.0)) - 0.5) * 0.09 * u_strength;
            cover = mix(textureLod(t_live, uv + bend, 3.0).rgb, vec3(0.93), 0.25);
        }
        result = mix(live, cover, g.r);
    }
    if (u_zones) {
        float zone = texture(t_zones, uv).r * (1.0 - texture(t_mask, uv).r * (1.0 - u_hidden));
        vec3 inside = plate;
        if (u_zone_style == 0)      inside = blurred(t_live, uv, 3.5 + 3.0 * u_zone_strength);
        else if (u_zone_style == 1) inside = blocks(t_live, uv, 0.02 + 0.10 * u_zone_strength);
        else if (u_zone_style == 3) inside = plate * (1.0 - u_zone_strength);
        result = mix(result, inside, zone);
    }
    color = vec4(result, 1.0);
}
""" % {"height": HEIGHT}

GLSL_SPRITE_VERTEX = """
#version 330
const float ASPECT = %(aspect).8f;
uniform vec4 u_box;              // where it was cut out: left, top, right, bottom, shares of the frame
uniform vec2 u_foot;             // the point to scale and tilt around
uniform vec2 u_move;             // shift in frame heights
uniform float u_scale, u_angle;
uniform bool u_flip;
out vec2 uv;                     // inside the cutout
out vec2 place;                  // inside the frame
void main() {
    vec2 c = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    uv = vec2(u_flip ? 1.0 - c.x : c.x, c.y);
    vec2 a = vec2(ASPECT, 1.0);
    vec2 foot = u_foot * a;
    vec2 p = mix(u_box.xy, u_box.zw, c) * a - foot;
    float s = sin(u_angle), k = cos(u_angle);
    p = mat2(k, s, -s, k) * p * u_scale + foot + u_move;
    place = p / a;
    gl_Position = vec4(place * 2.0 - 1.0, 0.0, 1.0);
}
""" % {"aspect": ASPECT}

GLSL_SPRITE = """
#version 330
uniform sampler2D t_image, t_alpha, t_body;
uniform vec4 u_part;             // the used part of the textures: image xy, mask zw
uniform vec2 u_texel;
uniform float u_opacity, u_dim, u_clock, u_front, u_body;
uniform vec3 u_tint;
uniform float u_tinted;
uniform int u_look;
in vec2 uv, place;
out vec4 color;
""" + _NOISE + """
float mask(vec2 p) { return all(greaterThan(p, vec2(0.0))) && all(lessThan(p, vec2(1.0))) ? texture(t_alpha, p * u_part.zw).r : 0.0; }
void main() {
    vec3 c = texture(t_image, uv * u_part.xy).rgb;
    float a = mask(uv);
    float light = dot(c, vec3(0.3, 0.59, 0.11));
    float edge = clamp(4.0 * a * (1.0 - a), 0.0, 1.0);
    for (int i = 0; i < 6; i++) {
        float t = 1.0472 * float(i);
        edge = max(edge, abs(a - mask(uv + vec2(cos(t), sin(t)) * u_texel * 3.0)));
    }
    vec3 tint = mix(vec3(0.35, 0.8, 1.0), u_tint, u_tinted);
    if (u_look == 1)      { c = mix(c, tint, 0.45); a *= 0.45 + 0.4 * edge; }
    else if (u_look == 2) {
        float lines = 0.7 + 0.3 * sin(place.y * 800.0 - u_clock * 8.0);
        float drop = step(0.05, hash(vec2(floor(place.y * 50.0), floor(u_clock * 12.0))));
        c = tint * (0.25 + 1.2 * light) * lines + tint * edge * 0.8;
        a *= (0.55 + 0.4 * edge) * drop;
    }
    else if (u_look == 3) c = vec3(light);
    else if (u_look == 4) c = mix(tint * 0.18, mix(tint, vec3(1.0), 0.35), smoothstep(0.1, 0.85, light));
    else if (u_look == 5) { c = tint * 1.5; a = clamp(edge * 1.4, 0.0, 1.0) * step(0.02, a + edge); }
    else if (u_look == 6) c = floor(c * 4.0 + 0.5) / 4.0;
    else if (u_look == 7) { c = tint * 0.25; }
    else if (u_look == 8) c = clamp(vec3(1.5) - abs(4.0 * light - vec3(3.0, 2.0, 1.0)), 0.0, 1.0);
    if (u_tinted > 0.5 && (u_look == 0 || u_look == 3 || u_look == 6)) c = mix(c, c * u_tint * 1.35 + u_tint * 0.08, 0.55);
    c *= 1.0 - u_dim;
    a *= u_opacity * (1.0 - texture(t_body, place).r * u_body * (1.0 - u_front));
    color = vec4(c * a, a);
}
"""

# How much light falls on every point. Computed at a smaller size: light is smooth.
GLSL_ILLUMINATE = """
#version 330
const float ASPECT = %(aspect).8f;
const vec2 A = vec2(ASPECT, 1.0);
uniform sampler2D t_height, t_color;
uniform int u_count;
uniform vec3 u_place[%(lamps)d], u_light[%(lamps)d];
uniform float u_reach[%(lamps)d];
uniform float u_relief, u_shadow, u_soft, u_shine, u_detail, u_room, u_clock;
in vec2 uv;
layout(location = 0) out vec4 diffuse;
layout(location = 1) out vec4 specular;
""" % {"aspect": ASPECT, "lamps": LAMPS} + _NOISE + """
float height(vec2 p) { return texture(t_height, p).r * u_relief; }
float luma(vec2 p) { return dot(textureLod(t_color, p, 1.0).rgb, vec3(0.3, 0.59, 0.11)); }
void main() {
    vec2 e = vec2(1.4) / vec2(%(mw)d.0, %(mh)d.0);
    float raw = texture(t_height, uv).r;
    vec2 slope = vec2(height(uv + vec2(e.x, 0.0)) - height(uv - vec2(e.x, 0.0)),
                      height(uv + vec2(0.0, e.y)) - height(uv - vec2(0.0, e.y))) / (2.0 * e * A);
    slope /= 1.0 + 0.35 * length(slope);         // gaps must not make black seams
    vec2 d = vec2(2.0) / vec2(%(w)d.0, %(h)d.0);
    slope -= vec2(luma(uv + vec2(d.x, 0.0)) - luma(uv - vec2(d.x, 0.0)),
                  luma(uv + vec2(0.0, d.y)) - luma(uv - vec2(0.0, d.y))) * u_detail * 2.2;
    vec3 normal = normalize(vec3(-slope, 1.0));
    vec3 here = vec3(uv * A, raw * u_relief);
    float surface = mix(u_room, 1.0, smoothstep(0.18, 0.40, raw));   // the walls take the light differently from the person
    vec3 sum = vec3(0.0), shine = vec3(0.0);
    float jitter = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    for (int i = 0; i < u_count; i++) {
        vec3 lamp = vec3(u_place[i].xy, u_place[i].z * u_relief);
        vec3 way = lamp - here;
        float far = length(way);
        vec3 l = way / max(far, 1e-4);
        float facing = max((dot(normal, l) + 0.22) / 1.22, 0.0);
        float fall = 1.0 / (1.0 + 5.0 * pow(far / u_reach[i], 2.0));
        float blocked = 0.0;
        if (u_shadow > 0.0) {
            for (int s = 1; s <= 18; s++) {
                float t = (float(s) - jitter) / 18.0;
                vec3 p = here + way * t * t;     // the steps are smaller near the surface
                float above = height(p.xy / A) - p.z - 0.018;
                blocked = max(blocked, smoothstep(0.0, 0.02 + 0.30 * u_soft * t, above) * (1.0 - 0.6 * t * u_soft));
            }
        }
        float lit = facing * fall * (1.0 - u_shadow * blocked) * surface;
        sum += u_light[i] * lit;
        vec3 mid = normalize(l + vec3(0.0, 0.0, 1.0));
        shine += u_light[i] * pow(max(dot(normal, mid), 0.0), 26.0) * lit * u_shine * smoothstep(0.25, 0.45, raw);
    }
    diffuse = vec4(sum, 1.0);
    specular = vec4(shine, 1.0);
}
""" % {"mw": MASK_W, "mh": MASK_H, "w": WIDTH, "h": HEIGHT}

GLSL_LIGHT = """
#version 330
const float ASPECT = %(aspect).8f;
const vec2 A = vec2(ASPECT, 1.0);
uniform sampler2D t_color, t_diffuse, t_specular, t_height;
uniform vec3 u_ambient;
uniform float u_lift, u_strength, u_glow, u_dust, u_clock;
uniform int u_count;
uniform vec3 u_place[%(lamps)d], u_light[%(lamps)d];
uniform float u_size[%(lamps)d], u_visible[%(lamps)d];
uniform int u_kind[%(lamps)d];
in vec2 uv;
out vec4 color;
""" % {"aspect": ASPECT, "lamps": LAMPS} + _NOISE + """
void main() {
    vec3 c = texture(t_color, uv).rgb;
    vec3 around = textureLod(t_color, uv, 7.5).rgb;
    float dark = max(dot(around, vec3(0.3, 0.59, 0.11)), 0.03);
    vec3 surface = c * min(pow(0.5 / dark, u_lift * 0.85), 4.0);     // the colour of the object without the shadows of the room
    vec3 lit = mix(c, surface, u_lift) * u_ambient + surface * texture(t_diffuse, uv).rgb * 1.5 + texture(t_specular, uv).rgb * 0.5;

    vec2 q = uv * A;
    float here = texture(t_height, uv).r;
    for (int i = 0; i < u_count; i++) {
        if (u_visible[i] <= 0.0) continue;
        vec2 d = q - u_place[i].xy;
        float size = u_size[i] * (0.7 + 0.45 * u_place[i].z), r = length(d) / size;
        float behind = smoothstep(-0.04, 0.05, here - u_place[i].z);   // a source behind the person is visible only around them
        vec3 tone = u_light[i] / max(max(u_light[i].r, max(u_light[i].g, u_light[i].b)), 1e-3);
        float core = 0.0, hot = 0.0;
        if (u_kind[i] == 0)      { core = smoothstep(1.0, 0.75, r); hot = exp(-r * r * 2.2); }
        else if (u_kind[i] == 1) {
            vec2 f = d / size;
            f.x += (noise(vec2(u_clock * 2.6, f.y * 1.2 + u_clock * 3.0)) - 0.5) * 0.55 * clamp(-f.y + 0.4, 0.0, 1.6);
            float up = clamp((f.y + 1.9) / 2.7, 0.0, 1.0);
            float wide = 0.62 * sqrt(up) * sqrt(1.0 - up * 0.72);
            core = smoothstep(wide + 0.14, wide - 0.14, abs(f.x)) * step(-1.95, f.y) * smoothstep(0.85, 0.65, f.y);
            hot = core * smoothstep(-1.5, 0.5, f.y);
        }
        else if (u_kind[i] == 2) {
            vec2 f = abs(rotate2(d / size, u_clock * 0.7));
            core = clamp((1.25 - sqrt(f.x) - sqrt(f.y)) * 3.0, 0.0, 1.0); hot = exp(-r * r * 6.0);
        }
        else if (u_kind[i] == 3) { core = smoothstep(0.22, 0.05, abs(r - 1.0)); hot = smoothstep(0.08, 0.0, abs(r - 1.0)); }
        else if (u_kind[i] == 4) {
            float a = atan(d.y, d.x), arcs = 0.0;
            for (int k = 0; k < 4; k++) {
                float bend = a + float(k) * 1.5708 + (noise(vec2(r * 2.4 + float(k) * 9.0, floor(u_clock * 18.0))) - 0.5) * 2.2;
                arcs = max(arcs, smoothstep(0.10, 0.0, abs(sin(bend * 0.5)) * r) * step(r, 2.6 * hash(vec2(float(k), floor(u_clock * 11.0)))));
            }
            core = max(smoothstep(0.8, 0.3, r), arcs); hot = max(exp(-r * r * 5.0), arcs * 0.7);
        }
        float halo = u_glow * (0.55 * exp(-r * 0.75) + 0.20 * exp(-r * 0.22));
        halo *= mix(1.0, 0.35 + 1.3 * fbm(q * 7.0 + vec2(u_clock * 0.09, -u_clock * 0.06)), u_dust);
        float motes = u_dust * smoothstep(0.985, 1.0, noise(q * 95.0 + vec2(u_clock * 0.5, u_clock * 0.35))) * exp(-r * 0.10);
        vec3 body = mix(tone, vec3(1.0), hot * 0.85) * 1.15;
        lit = mix(lit, body, core * min(u_visible[i], 1.0) * (1.0 - behind));
        lit += tone * (halo + motes * 1.4) * u_visible[i] * (1.0 - 0.8 * behind);
    }
    vec3 over = max(lit - 0.78, 0.0);            // bright parts are softly compressed so they do not burn out
    lit = min(lit, 0.78) + 0.22 * (1.0 - exp(-over / 0.22));
    color = vec4(mix(c, lit, u_strength), 1.0);
}
"""
GLSL_LIGHT = GLSL_LIGHT.replace("void main() {", """vec2 rotate2(vec2 v, float a) { float c = cos(a), s = sin(a); return vec2(c * v.x - s * v.y, s * v.x + c * v.y); }
void main() {""", 1)

GLSL_FINISH = """
#version 330
const float ASPECT = %(aspect).8f;
uniform sampler2D t_color, t_text;
uniform vec4 u_window;           // the visible part of the frame: left, top, width, height
uniform float u_brightness, u_contrast, u_gamma, u_saturation, u_warmth, u_tint, u_sharpen, u_vignette, u_grain;
uniform float u_bars, u_scanlines, u_mirror, u_clock, u_text;
in vec2 uv;
out vec4 color;
""" % {"aspect": ASPECT} + _NOISE + """
void main() {
    vec2 screen = uv;
    vec2 s = vec2(u_mirror > 0.5 ? 1.0 - screen.x : screen.x, screen.y);
    vec2 p = u_window.xy + s * u_window.zw;
    vec3 c = texture(t_color, p).rgb;
    if (u_sharpen > 0.0) {
        vec2 d = vec2(1.2) / vec2(%(w)d.0, %(h)d.0);
        vec3 soft = (texture(t_color, p + vec2(d.x, 0.0)).rgb + texture(t_color, p - vec2(d.x, 0.0)).rgb
                   + texture(t_color, p + vec2(0.0, d.y)).rgb + texture(t_color, p - vec2(0.0, d.y)).rgb) * 0.25;
        c += clamp(c - soft, -0.12, 0.12) * u_sharpen * 1.6;
    }
    c = pow(max(c, 0.0), vec3(1.0 / u_gamma));
    c = (c - 0.5) * u_contrast + 0.5 + u_brightness;
    c *= vec3(1.0 + 0.16 * u_warmth + 0.05 * u_tint, 1.0 - 0.10 * u_tint, 1.0 - 0.16 * u_warmth + 0.05 * u_tint);
    c = mix(vec3(dot(c, vec3(0.3, 0.59, 0.11))), c, u_saturation);
    vec2 centered = (screen - 0.5) * vec2(ASPECT, 1.0);
    c *= 1.0 - u_vignette * smoothstep(0.35, 1.05, length(centered));
    c *= 1.0 - u_scanlines * 0.45 * (0.5 + 0.5 * sin(screen.y * %(h)d.0 * 1.5708));
    c += (hash(gl_FragCoord.xy + fract(u_clock) * 971.0) - 0.5) * 0.22 * u_grain;
    if (u_text > 0.0) { vec4 t = texture(t_text, screen); c = mix(c, t.rgb, t.a * u_text); }
    if (screen.y < u_bars || screen.y > 1.0 - u_bars) c = vec3(0.0);
    color = vec4(clamp(c, 0.0, 1.0).bgr, 1.0);
}
""" % {"w": WIDTH, "h": HEIGHT}


@dataclass
class Sprite:
    """A copy of the person: a cutout of a frame with a mask and where to put it."""

    image: np.ndarray            # BGR
    alpha: np.ndarray            # uint8, can have another size
    box: tuple[float, float, float, float]   # left, top, right, bottom in shares of the frame
    foot: tuple[float, float] = (0.5, 1.0)   # the pivot of the scale and the tilt
    move: tuple[float, float] = (0.0, 0.0)
    scale: float = 1.0
    angle: float = 0.0
    flip: bool = False
    opacity: float = 1.0
    dim: float = 0.0
    look: str = "normal"
    tint: tuple[float, float, float] | None = None
    front: bool = False
    depth: float = 0.0           # less = farther, drawn earlier


@dataclass
class SceneJob:
    """Everything one frame needs."""

    matte: Matte | None
    image: np.ndarray            # the original camera frame or the captured room
    hidden: float = 0.0          # 0 the person is visible, 1 they are gone
    effect: tuple[float, bool] | None = None         # the second of the animation and whether it is vanishing
    sprites: list[Sprite] = field(default_factory=list)
    light: LightFrame | None = None
    height: np.ndarray | None = None
    caption: str = ""


def picture_window(center: tuple[float, float] | None) -> tuple[float, float, float, float]:
    """Which part of the frame to show. center: where to follow, or None."""
    zoom = opt["picture.zoom"]
    size = 1.0 / zoom
    if center is not None and opt["picture.follow"]:
        x, y = center[0] - size / 2, center[1] - size / 2
    else:
        x, y = (1.0 - size) * (0.5 + opt["picture.x"] / 2), (1.0 - size) * (0.5 + opt["picture.y"] / 2)
    return min(max(x, 0.0), 1.0 - size), min(max(y, 0.0), 1.0 - size), size, size


def picture_changed() -> bool:
    """Whether anything is changed in the Picture section."""
    return any(opt[key] != value for key, value in _PLAIN.items())


_PLAIN = {"picture.zoom": 1.0, "picture.mirror": False, "picture.brightness": 0.0, "picture.contrast": 1.0,
          "picture.gamma": 1.0, "picture.saturation": 1.0, "picture.warmth": 0.0, "picture.tint": 0.0,
          "picture.sharpen": 0.0, "picture.vignette": 0.0, "picture.grain": 0.0, "picture.bars": 0.0,
          "picture.scanlines": 0.0}


class SceneRenderer:
    """One OpenGL context for everything. Create and call it from one thread."""

    def __init__(self) -> None:
        self._ctx = ctx = moderngl.create_context(standalone=True, require=330)
        self.gpu_name: str = ctx.info["GL_RENDERER"]
        self.effects = EffectRenderer(ctx)
        self._live = self._texture((WIDTH, HEIGHT), 3, swizzle="BGR1", mipmaps=True)
        self._plate = self._texture((WIDTH, HEIGHT), 3, swizzle="BGR1")
        self._mask = self._texture((MASK_W, MASK_H), 1)
        self._guard = self._texture((MASK_W, MASK_H), 2, mipmaps=True)
        self._zones = self._texture((MASK_W, MASK_H), 1)
        self._height = self._texture((MASK_W, MASK_H), 1, dtype="f2")
        self._text = self._texture((WIDTH, HEIGHT), 4)
        self._text_shown = ""
        self._work = [self._texture((WIDTH, HEIGHT), 4, mipmaps=True) for _ in range(2)]
        self._work_targets = [ctx.framebuffer([texture]) for texture in self._work]
        self._output = ctx.framebuffer([ctx.texture((WIDTH, HEIGHT), 3)])
        self._light_size = 0
        self._light_textures: list[moderngl.Texture] = []
        self._light_target: moderngl.Framebuffer | None = None
        self._sprite_slots: list[tuple[moderngl.Texture, moderngl.Texture]] = []
        self._zones_version: Any = object()

        def program(fragment: str, vertex: str = GLSL_FULLSCREEN) -> tuple[moderngl.Program, moderngl.VertexArray]:
            built = ctx.program(vertex, fragment)
            return built, ctx.vertex_array(built, [])

        self._base = program(GLSL_BASE)
        self._sprite = program(GLSL_SPRITE, GLSL_SPRITE_VERTEX)
        self._illuminate = program(GLSL_ILLUMINATE)
        self._light = program(GLSL_LIGHT)
        self._finish = program(GLSL_FINISH)

    def _texture(self, size: tuple[int, int], components: int, dtype: str = "f1", swizzle: str = "",
                 mipmaps: bool = False) -> moderngl.Texture:
        texture = self._ctx.texture(size, components, dtype=dtype, alignment=1)
        texture.filter = (moderngl.LINEAR_MIPMAP_LINEAR if mipmaps else moderngl.LINEAR, moderngl.LINEAR)
        texture.repeat_x = texture.repeat_y = False
        if swizzle:
            texture.swizzle = swizzle
        if mipmaps:
            texture.build_mipmaps()
        return texture

    @staticmethod
    def _run(stage: tuple[moderngl.Program, moderngl.VertexArray], target: moderngl.Framebuffer,
             textures: dict[str, moderngl.Texture], uniforms: dict[str, Any]) -> None:
        built, pass_ = stage
        for unit, (name, texture) in enumerate(textures.items()):
            if name in built:
                texture.use(unit)
                built[name] = unit
        for name, value in uniforms.items():
            if name in built:
                built[name] = value
        target.use()
        pass_.render(moderngl.TRIANGLES, vertices=3)

    def set_background(self, background: Background) -> None:
        self._plate.write(background.image)
        self.effects.set_background(background)

    def set_zones(self, zones: list[list[float]]) -> None:
        """Rectangles in shares of the frame: left, top, right, bottom."""
        if zones == self._zones_version:
            return
        mask = np.zeros((MASK_H, MASK_W), np.uint8)
        for x0, y0, x1, y1 in zones:
            mask[int(y0 * MASK_H):int(np.ceil(y1 * MASK_H)), int(x0 * MASK_W):int(np.ceil(x1 * MASK_W))] = 255
        self._zones.write(np.ascontiguousarray(cv2.GaussianBlur(mask, (0, 0), 1.2)))
        self._zones_version = [list(zone) for zone in zones]

    def render(self, job: SceneJob, effect: Effect | None = None, center: tuple[float, float] | None = None) -> np.ndarray:
        ctx, clock, matte = self._ctx, time.perf_counter() % 1000.0, job.matte
        ctx.disable(moderngl.BLEND)
        zones = opt.extra("zones", [])
        guard_on = matte is not None and matte.hide is not None and job.hidden < 1.0
        gain = tuple(float(g) for g in matte.gain[::-1]) if matte is not None else (1.0, 1.0, 1.0)

        # 1. The frame without strangers.
        self._live.write(np.ascontiguousarray(job.image))
        styled = guard_on and opt["guard.style"] in ("blur", "pixels", "frost")
        if zones or styled:
            self._live.build_mipmaps()
        body = np.zeros((MASK_H, MASK_W), np.float32) if matte is None else matte.body
        self._mask.write((body * 255.0 + 0.5).astype(np.uint8))
        if guard_on:
            self._guard.write((np.dstack((matte.hide, matte.intruder)) * 255.0 + 0.5).astype(np.uint8))
            self._guard.build_mipmaps()
        if zones:
            self.set_zones(zones)
        self._run(self._base, self._work_targets[0],
                  {"t_live": self._live, "t_plate": self._plate, "t_guard": self._guard, "t_mask": self._mask,
                   "t_zones": self._zones},
                  {"u_gain": gain, "u_hidden": 0.0, "u_guard": guard_on, "u_zones": bool(zones),
                   "u_style": GUARD_STYLES.index(opt["guard.style"]), "u_strength": opt["guard.strength"],
                   "u_zone_style": ZONE_STYLES.index(opt["guard.zone_style"]),
                   "u_zone_strength": opt["guard.zone_strength"], "u_clock": clock})
        current = 0
        source = self._work[0]

        # 2. The vanishing animation.
        if job.effect is not None and matte is not None:
            self.effects.draw(source, matte, *job.effect)
            source = self.effects.result

        # 3. Copies of the person.
        if job.sprites:
            if source is not self._work[0]:
                self._copy(source, self._work_targets[0])
                source = self._work[0]
            self._draw_sprites(job, self._work_targets[0], clock)

        # 4. Light.
        if job.light is not None and job.light.strength > 0.0 and job.height is not None:
            target = 1 if source is self._work[0] else 0
            self._draw_light(job, source, self._work_targets[target], clock)
            current = target
            source = self._work[current]

        # 5. Colours, framing, the caption.
        if job.caption:
            self._write_caption(job.caption)
        self._run(self._finish, self._output, {"t_color": source, "t_text": self._text}, {
            "u_window": picture_window(center), "u_brightness": opt["picture.brightness"],
            "u_contrast": opt["picture.contrast"], "u_gamma": opt["picture.gamma"],
            "u_saturation": opt["picture.saturation"], "u_warmth": opt["picture.warmth"], "u_tint": opt["picture.tint"],
            "u_sharpen": opt["picture.sharpen"], "u_vignette": opt["picture.vignette"], "u_grain": opt["picture.grain"],
            "u_bars": opt["picture.bars"], "u_scanlines": opt["picture.scanlines"],
            "u_mirror": float(opt["picture.mirror"]), "u_clock": clock, "u_text": 1.0 if job.caption else 0.0})
        output = np.empty((HEIGHT, WIDTH, 3), np.uint8)
        self._output.read_into(output, components=3, alignment=1)
        if ctx.error != "GL_NO_ERROR":
            raise RuntimeError("OpenGL reported an error while rendering")
        return output

    def _copy(self, source: moderngl.Texture, target: moderngl.Framebuffer) -> None:
        self._run(self._base, target, {"t_live": source, "t_plate": self._plate},
                  {"u_hidden": 0.0, "u_guard": False, "u_zones": False, "u_gain": (1.0, 1.0, 1.0)})

    def _draw_sprites(self, job: SceneJob, target: moderngl.Framebuffer, clock: float) -> None:
        built, pass_ = self._sprite
        self._ctx.enable(moderngl.BLEND)
        self._ctx.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA)
        target.use()
        self._mask.use(2)
        built["t_image"], built["t_alpha"], built["t_body"] = 0, 1, 2
        built["u_clock"], built["u_body"] = clock, 1.0 - job.hidden
        for number, sprite in enumerate(sorted(job.sprites, key=lambda s: s.depth)[-MAX_SPRITES:]):
            if number >= len(self._sprite_slots):
                self._sprite_slots.append((self._texture((WIDTH, HEIGHT), 3, swizzle="BGR1"),
                                           self._texture((WIDTH, HEIGHT), 1)))
            image, alpha = self._sprite_slots[number]
            h, w = sprite.image.shape[:2]
            mh, mw = sprite.alpha.shape[:2]
            image.write(np.ascontiguousarray(sprite.image), viewport=(0, 0, w, h))
            alpha.write(np.ascontiguousarray(sprite.alpha), viewport=(0, 0, mw, mh))
            image.use(0)
            alpha.use(1)
            built["u_part"] = ((w - 0.5) / WIDTH, (h - 0.5) / HEIGHT, (mw - 0.5) / WIDTH, (mh - 0.5) / HEIGHT)
            built["u_texel"] = (1.0 / mw, 1.0 / mh)
            built["u_box"], built["u_move"], built["u_scale"] = sprite.box, sprite.move, sprite.scale
            built["u_foot"] = sprite.foot
            built["u_angle"], built["u_flip"] = sprite.angle, sprite.flip
            built["u_opacity"], built["u_dim"] = sprite.opacity, sprite.dim
            built["u_front"] = 1.0 if sprite.front else 0.0
            built["u_tint"], built["u_tinted"] = sprite.tint or (1.0, 1.0, 1.0), 1.0 if sprite.tint else 0.0
            built["u_look"] = LOOKS.index(sprite.look)
            pass_.render(moderngl.TRIANGLE_STRIP, vertices=4)
        self._ctx.disable(moderngl.BLEND)

    def _draw_light(self, job: SceneJob, source: moderngl.Texture, target: moderngl.Framebuffer, clock: float) -> None:
        light = job.light
        divider = {"third": 3, "half": 2, "full": 1}[opt["light.quality"]]
        if divider != self._light_size:
            for item in (*self._light_textures, *([self._light_target] if self._light_target else [])):
                item.release()
            self._light_textures = [self._texture((WIDTH // divider, HEIGHT // divider), 4, dtype="f2") for _ in range(2)]
            self._light_target = self._ctx.framebuffer(self._light_textures)
            self._light_size = divider
        self._height.write(job.height.astype(np.float16).tobytes())
        if source.swizzle != "RGBA":             # the effect result has no mipmaps
            free = self._work[0] if target is self._work_targets[1] else self._work[1]
            self._copy(source, self._work_targets[self._work.index(free)])
            source = free
        source.build_mipmaps()
        look, lamps = light.look, light.lamps
        pad = LAMPS - len(lamps)
        places = [lamp.position for lamp in lamps] + [(0.0, 0.0, 1.0)] * pad
        colors = [lamp.color for lamp in lamps] + [(0.0, 0.0, 0.0)] * pad
        shared = {"u_count": len(lamps), "u_place": places, "u_light": colors, "u_clock": clock}
        self._run(self._illuminate, self._light_target, {"t_height": self._height, "t_color": source}, shared | {
            "u_reach": [lamp.reach for lamp in lamps] + [1.0] * pad, "u_relief": look.relief, "u_shadow": look.shadow,
            "u_soft": look.shadow_soft, "u_shine": look.shine, "u_detail": look.detail, "u_room": look.room})
        ambient = tuple(look.ambient * c / 255 for c in look.ambient_color)
        self._run(self._light, target,
                  {"t_color": source, "t_diffuse": self._light_textures[0], "t_specular": self._light_textures[1],
                   "t_height": self._height},
                  shared | {"u_ambient": ambient, "u_lift": look.lift, "u_strength": light.strength, "u_glow": look.glow,
                            "u_dust": look.dust, "u_size": [lamp.size for lamp in lamps] + [0.05] * pad,
                            "u_visible": [lamp.visible for lamp in lamps] + [0.0] * pad,
                            "u_kind": [lamp.kind for lamp in lamps] + [0] * pad})

    def _write_caption(self, caption: str) -> None:
        if caption == self._text_shown:
            return
        size = int(HEIGHT * 0.06)
        try:
            font = ImageFont.truetype("segoeuib.ttf", size)
        except OSError:
            font = ImageFont.load_default(size)
        picture = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(picture)
        left, top, right, bottom = draw.textbbox((WIDTH / 2, HEIGHT * 0.82), caption, font=font, anchor="mm")
        pad = size * 0.55
        draw.rounded_rectangle((left - pad, top - pad * 0.7, right + pad, bottom + pad * 0.7), radius=size * 0.5,
                               fill=(15, 18, 26, 205))
        draw.text((WIDTH / 2, HEIGHT * 0.82), caption, font=font, fill=(255, 255, 255, 255), anchor="mm")
        self._text.write(picture.tobytes())
        self._text_shown = caption

    def release(self) -> None:
        self._ctx.release()
