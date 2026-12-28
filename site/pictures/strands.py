"""Draws the strand pictures of the landing page. Needs Python 3.13 and Blender's own renderer:

    uv run --python 3.13 --with bpy==5.3.1 --with pillow strands.py hero 2400 1250 72
    uv run --python 3.13 --with bpy==5.3.1 --with pillow strands.py record 1600 1190 72     (also: refine, teach)

The numbers are width, height and quality. It writes a WebP with a see-through background next to this file.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image


def lin(h):
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]


def reset(bg, w, h, samples, env=(0.6, 0.65, 0.7), strength=0.35):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.samples = samples
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 6
    c.adaptive_threshold = 0.02
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "PNG"
    wd = bpy.data.worlds.new("w")
    s.world = wd
    wd.use_nodes = True
    n = wd.node_tree
    n.nodes.clear()
    o = n.nodes.new("ShaderNodeOutputWorld")
    m = n.nodes.new("ShaderNodeMixShader")
    lp = n.nodes.new("ShaderNodeLightPath")
    a = n.nodes.new("ShaderNodeBackground")
    b = n.nodes.new("ShaderNodeBackground")
    a.inputs[0].default_value = [*env, 1]
    a.inputs[1].default_value = strength
    b.inputs[0].default_value = lin(bg)
    b.inputs[1].default_value = 1
    n.links.new(lp.outputs["Is Camera Ray"], m.inputs[0])
    n.links.new(a.outputs[0], m.inputs[1])
    n.links.new(b.outputs[0], m.inputs[2])
    n.links.new(m.outputs[0], o.inputs[0])
    return s


def look(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()


def camera(s, loc, target, lens=70, fstop=None, focus=None, shift=(0, 0)):
    c = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", c)
    s.collection.objects.link(o)
    o.location = loc
    look(o, target)
    c.lens = lens
    s.camera = o
    c.shift_x, c.shift_y = shift
    if fstop:
        c.dof.use_dof = True
        c.dof.aperture_fstop = fstop
        c.dof.focus_distance = focus or (Vector(target) - o.location).length
    return o


def softbox(s, loc, target, size, power, color=(1, 1, 1), sy=None):
    l = bpy.data.lights.new("l", "AREA")
    l.shape = "RECTANGLE"
    l.size = size
    l.size_y = sy or size
    l.energy = power
    l.color = color
    o = bpy.data.objects.new("l", l)
    s.collection.objects.link(o)
    o.location = loc
    look(o, target)
    return o


def mat(color, rough=0.4, metal=0, coat=0, emit=0, **k):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = lin(color)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.05
    if emit:
        p.inputs["Emission Color"].default_value = lin(color)
        p.inputs["Emission Strength"].default_value = emit
    for a, b in k.items():
        p.inputs[a.replace("_", " ")].default_value = b
    return m


def threads(s, lines, radius, material):
    cu = bpy.data.curves.new("t", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    for p in lines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(p) - 1)
        q = np.ones((len(p), 4), np.float32)
        q[:, :3] = p
        sp.points.foreach_set("co", q.ravel())
        sp.use_smooth = True
    o = bpy.data.objects.new("t", cu)
    cu.materials.append(material)
    s.collection.objects.link(o)
    return o


which = sys.argv[1]
W, H, S = map(int, sys.argv[2:5])


def noise(P, seed, octs=2):
    r = np.random.default_rng(seed)
    out = np.zeros_like(P)
    for k in range(octs * 5):
        f = 0.35 * 1.45 ** (k // 2.5)
        d = r.normal(size=3)
        d /= np.linalg.norm(d)
        a = r.normal(size=3)
        a -= d * (a @ d)
        out += np.sin(P @ d * f * 2.2 + r.uniform(0, 6.28))[..., None] * a / (1 + k * 0.35)
    return out


smooth = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
t = np.linspace(-1, 1, 260)


def disc(n):
    k = np.arange(n)
    return np.sqrt((k + 0.5) / n), k * 2.39996


def split(s, L, lime, r, a, b, rl=None):
    threads(s, [L[i] for i in range(len(L)) if i not in lime], r, a)
    threads(s, [L[i] for i in lime], rl or r, b)


LIME = lambda e=0.35: mat("#c6f35e", 0.38, 0, emit=e, coat=0.3)


def frame(path):  # a frame carried along a closed path without sudden turns
    T = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    v = np.cross(T[0], [0, 1.0, 0])
    v /= np.linalg.norm(v)
    V = [v]
    for k in range(1, len(T) + 1):
        q = T[k % len(T)]
        v = V[-1] - q * (V[-1] @ q)
        V.append(v / np.linalg.norm(v))
    off = math.atan2(np.cross(V[0], V[-1]) @ T[0], V[0] @ V[-1])
    N = []
    for k in range(len(T)):
        c = -off * k / len(T)
        B = np.cross(T[k], V[k])
        N.append(V[k] * math.cos(c) + B * math.sin(c))
    N = np.array(N)
    return N, np.cross(T, N)


STEEL = lambda: mat("#8fa3af", 0.3, 0.35, coat=0.5)
if which == "hero":
    s = reset("#13202a", W, H, S, strength=0.12)
    n = 210
    rad, ang = disc(n)
    L = []
    for i in range(n):
        sp = 0.66 + 1.9 * smooth((-t + 0.25) / 1.25)
        w = 1.35 * smooth((-t + 0.10) / 1.05)
        th = ang[i] + t * 2.2
        p = np.stack([t * 10, rad[i] * sp * np.cos(th), rad[i] * sp * np.sin(th) + 0.25 * np.sin(t * 2.2)], 1)
        q = p * [0.5, 1, 1]
        L.append(
            p + noise(q * 0.75 + rad[i] * 0.25, 11) * w[:, None] + noise(q * 1.5 + i * 0.13, 12) * w[:, None] * 0.28
        )
    i = 209
    th = 3.0 - (t - 0.35) * 0.9
    sp = 0.68 + 1.35 * smooth((-t + 0.25) / 1.25)
    w = 0.55 * smooth((-t + 0.10) / 1.05)
    p = np.stack([t * 10, sp * np.cos(th), sp * np.sin(th) + 0.25 * np.sin(t * 2.2)], 1) + np.stack(
        [0 * t, -0.05 - 0.5 * w, 0 * t], 1
    )
    q = p * [0.5, 1, 1]
    L[i] = p + noise(q * 0.75 + 0.25, 11) * w[:, None]
    split(s, L, {3, 77, 160, 209}, 0.036, STEEL(), LIME(0.4), 0.042)
    camera(s, (1.2, -15, 3.2), (0.1, 0, 0.0), 50, 0.8, 14.4)
    softbox(s, (3, -3, 8), (0, 0, 0), 5, 1100, sy=3)
    softbox(s, (10, 7, 3), (1, 0, 0), 5, 1700, (0.72, 0.88, 1))
    softbox(s, (-8, 6, 4), (-3, 0, 0), 5, 1000, (0.72, 0.88, 1))
    softbox(s, (0, -10, -6), (0, 0, 0), 6, 120)
elif which == "record":
    s = reset("#ffffff", W, H, S, env=(0.93, 0.97, 1), strength=0.38)
    n = 80
    L = []
    rad, ang = disc(n)  # the same strands before anyone has sorted them
    for i in range(n):
        sp = 1.75 + 0.35 * np.sin(t * 2 + 1)
        th = ang[i] + t * 1.1
        p = np.stack([rad[i] * sp * np.cos(th), rad[i] * sp * np.sin(th), -t * 7], 1)
        q = p * [1, 1, 0.62]
        L.append(p + noise(q * 0.62 + rad[i] * 0.45, 31) * 1.05 + noise(q * 1.15 + i * 0.23, 32) * 0.42)
    front = min(range(n), key=lambda i: L[i][110:150, 1].mean() + abs(L[i][110:150, 0].mean()))
    split(s, L, {front}, 0.056, mat("#aebcc5", 0.3, 0.1, coat=0.5), LIME(0.1), 0.062)
    cam = camera(s, (2.4, -13, 2.2), (0, 0, 0), 56, 0.8, 12.0)
    cam.rotation_euler.rotate_axis("Z", math.radians(-16))
    softbox(s, (-5, -5, 7), (0, 0, 0), 5, 900)
    softbox(s, (8, 4, 2), (0, 0, 0), 5, 600)
elif which == "refine":
    s = reset("#13202a", W, H, S, strength=0.12)
    n = 130
    rad, ang = disc(n)
    L = []
    for i in range(n):
        w = 1.15 * smooth((-t - 0.02) / 0.8)
        sp = 0.80 + 1.6 * smooth((-t - 0.02) / 0.85)
        th = ang[i] + t * 1.7
        p = np.stack([rad[i] * sp * np.cos(th), rad[i] * sp * np.sin(th), -t * 6.5], 1)
        q = p * [1, 1, 0.6]
        L.append(
            p + noise(q * 0.85 + rad[i] * 0.3, 31) * w[:, None] + noise(q * 1.6 + i * 0.17, 32) * w[:, None] * 0.28
        )
    th = -1.2 + (t - 0.2) * 1.3
    sp = 0.84 + 1.3 * smooth((-t - 0.02) / 0.85)
    w = 0.5 * smooth((-t - 0.02) / 0.8)
    L[129] = (
        np.stack([sp * np.cos(th), sp * np.sin(th) - 0.03, -t * 6.5], 1)
        + noise(np.stack([sp * 0.8 * np.cos(th), sp * np.sin(th), -t * 3.3], 1), 31) * w[:, None]
    )
    split(s, L, {60, 129}, 0.052, STEEL(), LIME(0.4), 0.056)
    prof = [
        (1.0, -0.30),
        (1.0, 0.30),
        (1.03, 0.36),
        (1.10, 0.38),
        (1.17, 0.36),
        (1.20, 0.30),
        (1.20, -0.30),
        (1.17, -0.36),
        (1.10, -0.38),
        (1.03, -0.36),
    ]
    m = 240
    vs = [
        (r0 * math.cos(a), r0 * math.sin(a), z - 0.45)
        for a in np.linspace(0, 2 * np.pi, m, endpoint=False)
        for r0, z in prof
    ]
    q = len(prof)
    fs = [
        (i * q + j, i * q + (j + 1) % q, ((i + 1) % m) * q + (j + 1) % q, ((i + 1) % m) * q + j)
        for i in range(m)
        for j in range(q)
    ]
    me = bpy.data.meshes.new("r")
    me.from_pydata(vs, [], fs)
    me.validate()
    o = bpy.data.objects.new("r", me)
    s.collection.objects.link(o)
    me.materials.append(mat("#e8eef1", 0.2, 1))
    for f in me.polygons:
        f.use_smooth = True
    bv = o.modifiers.new("n", "WEIGHTED_NORMAL")
    cam = camera(s, (3.6, -10, 2.9), (0, 0, -0.25), 62, 0.9)
    cam.rotation_euler.rotate_axis("Z", math.radians(-16))
    softbox(s, (-6, -6, 3), (0, 0, 0), 5, 900, sy=7)
    softbox(s, (7, 4, 3), (0, 0, 0), 5, 1700, (0.72, 0.88, 1))
    softbox(s, (6, -8, 1), (0, 0, -0.5), 1.2, 260, sy=6)
elif which == "teach":
    s = reset("#c6f35e", W, H, S, env=(0.85, 1, 0.6), strength=0.4)
    n = 61
    L = []
    th = np.linspace(0, 2 * np.pi, 600, endpoint=False)
    path = np.stack([2.45 * np.cos(th), 0.75 * np.sin(2 * th), 1.8 * np.sin(th)], 1)
    N, B = frame(path)
    rad, ang = disc(n)
    for i in range(n):
        a = ang[i] + th * 2
        L.append(path + 0.58 * rad[i] * (np.cos(a)[:, None] * N + np.sin(a)[:, None] * B))
    o = threads(s, L, 0.064, mat("#14212b", 0.26, 0.15, coat=0.6))
    for sp in o.data.splines:
        sp.use_cyclic_u = True
    camera(s, (1.2, -12, 3.2), (0, 0, 0), 50, 1.6, 11.4)
    softbox(s, (-4, -5, 8), (0, 0, 0), 4, 1500)
    softbox(s, (7, 4, 3), (0, 0, 0), 5, 1300)
    softbox(s, (2, -9, -4), (0, 0, 0), 4, 250)
s.render.film_transparent = True
s.render.image_settings.color_mode = "RGBA"
out = Path(__file__).with_name(f"{which}.png")
s.render.filepath = str(out)
bpy.ops.render.render(write_still=True)
Image.open(out).save(out.with_suffix(".webp"), quality=86, alpha_quality=92, method=6)
out.unlink()
