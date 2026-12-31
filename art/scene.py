"""Models the countryside behind the home page and renders it with Blender.

blender -b --python-exit-code 1 -P art/scene.py -- <day|evening> <landscape|portrait>[-close] <out.png> [scale %] [samples]
"""

import math
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector, noise

args = sys.argv[sys.argv.index("--") + 1 :]
TIME, SHAPE, OUT = args[:3]
SCALE = int(args[3]) if len(args) > 3 else 100
SAMPLES = int(args[4]) if len(args) > 4 else 256
DAY = TIME == "day"
WIDE = SHAPE.startswith("landscape")
CLOSE = SHAPE.endswith("-close")
rng = np.random.default_rng(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Everything is in metres. The camera stands at the origin and looks along +y.
HOUSE = np.array([7.0, 66.0])
HOUSE_TURN = math.radians(-16)

HAZE = (0.55, 0.74, 0.86) if DAY else (0.10, 0.105, 0.23)
HAZE_DISTANCE = 2300 if DAY else 1000


# --- Land -------------------------------------------------------------------------------------


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def height(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    h = 0.9 * np.sin(x / 19 + 1) * np.cos(y / 27) + 0.35 * np.sin(x / 7.3 + y / 11)
    h = h * smooth(8, 30, y)
    h = h + 3.4 * np.exp(-(((x - 9) / 30) ** 2) - ((y - 72) / 22) ** 2)
    ridges = [
        (230, 15, 60, 70, 0.4),
        (430, 52, 105, 130, 2.2),
        (820, 118, 200, 230, 4.4),
        (1550, 235, 330, 430, 0.9),
        (2700, 430, 500, 800, 3.6),
    ]
    for at, tall, deep, long, phase in ridges:
        crest = at + 0.35 * deep * np.sin(x / (long * 1.3) + phase * 2)
        shape = 0.68 + 0.32 * np.sin(x / long + phase) + 0.1 * np.sin(x / (long * 0.37) + phase * 3)
        h = h + tall * shape * np.exp(-(((y - crest) / deep) ** 2))
    # A level terrace for the house.
    d = np.hypot(x - HOUSE[0], y - HOUSE[1])
    flat = 1 - smooth(6.5, 13, d)
    return h * (1 - flat) + 3.1 * flat


def turn(p, angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.stack([p[..., 0] * c - p[..., 1] * s, p[..., 0] * s + p[..., 1] * c], -1)


DOOR = HOUSE + turn(np.array([0.0, -3.4]), HOUSE_TURN)
ROAD_POINTS = np.array(
    [[-3, 8], [-1, 19], [2, 26], [8, 30], [11.5, 35], [10.5, 41], [5, 45], [2, 50], [3.8, 56], DOOR]
)


def spline(points, n=900):
    p = np.vstack([2 * points[0] - points[1], points, 2 * points[-1] - points[-2]])
    out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, n // (len(p) - 3), endpoint=False)[:, None]
        a, b, c, d = p[i - 1 : i + 3]
        out.append(
            0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
        )
    return np.vstack(out + [points[-1:]])


ROAD = spline(ROAD_POINTS)


def road_distance(x, y):
    """How far each point is from the middle of the road, and how wide the road is there."""
    p = np.stack([np.ravel(x), np.ravel(y)], -1)
    best = np.full(len(p), 1e9)
    near = np.where((p[:, 1] < 75) & (np.abs(p[:, 0]) < 45))[0]
    for part in np.array_split(near, max(1, len(near) // 20000)):
        if len(part):
            d = np.linalg.norm(p[part, None] - ROAD[None, ::3], axis=-1)
            best[part] = d.min(1)
    half = 1.45 - 0.75 * smooth(48, 62, p[:, 1])
    return best.reshape(np.shape(x)), half.reshape(np.shape(x))


def fields(x, y):
    """A patchwork: each point's field, and how far it is from the hedge around it."""
    u = x + 22 * np.sin(y / 83) + 9 * np.sin(x / 41 + y / 57)
    v = y + 26 * np.sin(x / 97 + 1)
    big = 1 + np.floor(np.clip(y, 0, 1e9) / 420) * 0.5
    a, b = 74 * big, 62 * big
    row = np.floor(v / b)
    u = u + 31 * np.mod(row * 1.7, 2)
    col = np.floor(u / a)
    du = np.minimum(np.mod(u, a), a - np.mod(u, a))
    dv = np.minimum(np.mod(v, b), b - np.mod(v, b))
    hashed = np.mod(np.sin(row * 127.1 + col * 311.7) * 43758.5453, 1)
    return hashed, np.minimum(du, dv)


# --- Materials --------------------------------------------------------------------------------


def material(name, build, translucent=0.0):
    """Makes a material, and fades it into the haze as it gets further away."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    n = lambda kind, **kw: node(t, kind, **kw)
    shader = build(t, n)
    out = n("ShaderNodeOutputMaterial")
    camera = n("ShaderNodeCameraData")
    fade = n("ShaderNodeMath", operation="DIVIDE")
    fade.inputs[1].default_value = -HAZE_DISTANCE
    t.links.new(camera.outputs["View Distance"], fade.inputs[0])
    e = n("ShaderNodeMath", operation="EXPONENT")
    t.links.new(fade.outputs[0], e.inputs[0])
    glow = n("ShaderNodeEmission")
    glow.inputs["Color"].default_value = (*HAZE, 1)
    mix = n("ShaderNodeMixShader")
    t.links.new(e.outputs[0], mix.inputs[0])
    t.links.new(glow.outputs[0], mix.inputs[1])
    t.links.new(shader, mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def node(tree, kind, **props):
    made = tree.nodes.new(kind)
    for key, value in props.items():
        setattr(made, key, value)
    return made


def ramp(t, n, source, *stops):
    r = n("ShaderNodeValToRGB")
    while len(r.color_ramp.elements) < len(stops):
        r.color_ramp.elements.new(0.5)
    for element, (at, colour) in zip(r.color_ramp.elements, stops):
        element.position = at
        element.color = (*colour, 1)
    t.links.new(source, r.inputs[0])
    return r.outputs[0]


def textured(name, dark, light, scale, rough=0.9, bump=0.3, stretch=(1, 1, 1), vary=0.0):
    def build(t, n):
        at = n("ShaderNodeTexCoord")
        place = n("ShaderNodeMapping")
        place.inputs["Scale"].default_value = stretch
        t.links.new(at.outputs["Object"], place.inputs[0])
        grain = n("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value = scale
        grain.inputs["Detail"].default_value = 8
        t.links.new(place.outputs[0], grain.inputs["Vector"])
        colour = ramp(t, n, grain.outputs[0], (0.3, dark), (0.7, light))
        if vary:
            info = n("ShaderNodeObjectInfo")
            hue = n("ShaderNodeHueSaturation")
            size = n("ShaderNodeMapRange")
            size.inputs["To Min"].default_value = 1 - vary
            size.inputs["To Max"].default_value = 1 + vary
            t.links.new(info.outputs["Random"], size.inputs[0])
            t.links.new(size.outputs[0], hue.inputs["Value"])
            t.links.new(colour, hue.inputs["Color"])
            colour = hue.outputs[0]
        b = n("ShaderNodeBsdfPrincipled")
        b.inputs["Roughness"].default_value = rough
        t.links.new(colour, b.inputs["Base Color"])
        if bump:
            raised = n("ShaderNodeBump")
            raised.inputs["Strength"].default_value = bump
            raised.inputs["Distance"].default_value = 0.05
            t.links.new(grain.outputs[0], raised.inputs["Height"])
            t.links.new(raised.outputs[0], b.inputs["Normal"])
        return b.outputs[0]

    return material(name, build)


def leafy(name, dark, light, glow=0.35):
    def build(t, n):
        info = n("ShaderNodeObjectInfo")
        attribute = n("ShaderNodeAttribute", attribute_name="shade")
        colour = ramp(t, n, attribute.outputs["Fac"], (0, dark), (1, light))
        hue = n("ShaderNodeHueSaturation")
        for socket, low, high in (("Hue", 0.475, 0.515), ("Value", 0.72, 1.25)):
            size = n("ShaderNodeMapRange")
            size.inputs["To Min"].default_value = low
            size.inputs["To Max"].default_value = high
            t.links.new(info.outputs["Random"], size.inputs[0])
            t.links.new(size.outputs[0], hue.inputs[socket])
        t.links.new(colour, hue.inputs["Color"])
        face = n("ShaderNodeBsdfPrincipled")
        face.inputs["Roughness"].default_value = 0.6
        face.inputs["Specular IOR Level"].default_value = 0.25
        through = n("ShaderNodeBsdfTranslucent")
        t.links.new(hue.outputs[0], face.inputs["Base Color"])
        t.links.new(hue.outputs[0], through.inputs["Color"])
        mix = n("ShaderNodeMixShader")
        mix.inputs[0].default_value = glow
        t.links.new(face.outputs[0], mix.inputs[1])
        t.links.new(through.outputs[0], mix.inputs[2])
        return mix.outputs[0]

    return material(name, build)


def land_material():
    def build(t, n):
        colour = n("ShaderNodeAttribute", attribute_name="tint")
        place = n("ShaderNodeTexCoord")
        fine = n("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = 2.2
        fine.inputs["Detail"].default_value = 12
        fine.inputs["Roughness"].default_value = 0.72
        t.links.new(place.outputs["Object"], fine.inputs["Vector"])
        size = n("ShaderNodeMapRange")
        size.inputs["From Min"].default_value = 0.3
        size.inputs["From Max"].default_value = 0.7
        size.inputs["To Min"].default_value = 0.68
        size.inputs["To Max"].default_value = 1.32
        t.links.new(fine.outputs[0], size.inputs[0])
        hue = n("ShaderNodeHueSaturation")
        t.links.new(colour.outputs["Color"], hue.inputs["Color"])
        t.links.new(size.outputs[0], hue.inputs["Value"])
        raised = n("ShaderNodeBump")
        raised.inputs["Strength"].default_value = 0.5
        raised.inputs["Distance"].default_value = 0.12
        t.links.new(fine.outputs[0], raised.inputs["Height"])
        b = n("ShaderNodeBsdfPrincipled")
        b.inputs["Roughness"].default_value = 0.95
        b.inputs["Specular IOR Level"].default_value = 0.1
        t.links.new(hue.outputs[0], b.inputs["Base Color"])
        t.links.new(raised.outputs[0], b.inputs["Normal"])
        return b.outputs[0]

    return material("land", build)


def glowing(name, colour, strength):
    def build(t, n):
        e = n("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*colour, 1)
        e.inputs["Strength"].default_value = strength
        return e.outputs[0]

    return material(name, build)


def glass():
    def build(t, n):
        b = n("ShaderNodeBsdfPrincipled")
        b.inputs["Base Color"].default_value = (0.02, 0.035, 0.05, 1)
        b.inputs["Roughness"].default_value = 0.06
        if not DAY:
            b.inputs["Emission Color"].default_value = (1, 0.43, 0.10, 1)
            b.inputs["Emission Strength"].default_value = 1.7
        return b.outputs[0]

    return material("glass", build)


M = {
    "land": land_material(),
    "wall": textured("wall", (0.66, 0.61, 0.52), (0.84, 0.80, 0.72), 3.5, bump=0.35),
    "stone": textured("stone", (0.17, 0.155, 0.13), (0.46, 0.42, 0.35), 5, bump=0.9, vary=0.3),
    "tile": textured("tile", (0.20, 0.065, 0.035), (0.44, 0.165, 0.085), 5, bump=0.4, vary=0.35),
    "brick": textured("brick", (0.22, 0.08, 0.05), (0.42, 0.18, 0.11), 7, bump=0.6),
    "paint": textured("paint", (0.78, 0.76, 0.70), (0.88, 0.86, 0.81), 4, rough=0.45, bump=0),
    "door": textured("door", (0.018, 0.06, 0.105), (0.03, 0.09, 0.15), 3, rough=0.35, bump=0.05),
    "wood": textured("wood", (0.10, 0.07, 0.045), (0.27, 0.20, 0.14), 6, stretch=(4, 4, 0.6)),
    "metal": textured("metal", (0.02, 0.02, 0.02), (0.04, 0.04, 0.04), 3, rough=0.4, bump=0),
    "bark": textured("bark", (0.055, 0.04, 0.028), (0.17, 0.125, 0.09), 6, stretch=(3, 3, 0.5), bump=1),
    "oak": leafy("oak", (0.022, 0.05, 0.010), (0.125, 0.205, 0.030)),
    "hedge": leafy("hedge", (0.020, 0.044, 0.012), (0.085, 0.145, 0.028)),
    "grass": leafy("grass", (0.045, 0.085, 0.014), (0.225, 0.295, 0.058), 0.4),
    "wool": textured("wool", (0.52, 0.48, 0.40), (0.76, 0.72, 0.62), 9, bump=1),
    "face": textured("face", (0.02, 0.018, 0.016), (0.045, 0.04, 0.035), 4),
    "white": leafy("white", (0.65, 0.65, 0.58), (0.85, 0.85, 0.80), 0.3),
    "yellow": leafy("yellow", (0.60, 0.40, 0.02), (0.85, 0.62, 0.04), 0.3),
    "pink": leafy("pink", (0.45, 0.07, 0.15), (0.75, 0.22, 0.32), 0.3),
    "glass": glass(),
    "lamp": glowing("lamp", (1, 0.55, 0.2), 0.4 if DAY else 9),
}


# --- Making things ----------------------------------------------------------------------------


def mesh(name, verts, faces, mats, face_mats=None, shade=None, smoothed=False, link=True):
    """Faces are one array of quads or triangles."""
    me = bpy.data.meshes.new(name)
    verts, faces = np.asarray(verts, np.float32), np.asarray(faces, np.int32)
    sides = faces.shape[1]
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, sides, dtype=np.int32))
    for m in mats:
        me.materials.append(M[m])
    if face_mats is not None:
        me.polygons.foreach_set("material_index", np.asarray(face_mats, np.int32))
    if shade is not None:
        a = me.attributes.new("shade", "FLOAT", "POINT")
        a.data.foreach_set("value", np.asarray(shade, np.float32))
    me.polygons.foreach_set("use_smooth", np.full(len(faces), smoothed))
    me.update(calc_edges=True)
    ob = bpy.data.objects.new(name, me)
    if link:
        scene.collection.objects.link(ob)
    return ob


def box(name, size, at, mat, parent=None, turn=(0, 0, 0), bevel=0.015):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", profile=0.6)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M[mat])
    ob = bpy.data.objects.new(name, me)
    ob.location, ob.rotation_euler, ob.parent = at, turn, parent
    scene.collection.objects.link(ob)
    return ob


def scatter(name, variants, at, turns, sizes, which=None):
    """Puts copies of the variants at each place. Each copy costs almost no memory."""
    store = bpy.data.collections.new(name + " kinds")
    for i, ob in enumerate(variants):
        ob.name = f"{name} {i:03}"
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        store.objects.link(ob)
    n = len(at)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(at, np.float32).ravel())
    if np.ndim(sizes) == 1:
        sizes = np.repeat(np.asarray(sizes)[:, None], 3, 1)
    for key, data in (("turn", turns), ("size", sizes)):
        a = me.attributes.new(key, "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", np.asarray(data, np.float32).ravel())
    a = me.attributes.new("kind", "INT", "POINT")
    a.data.foreach_set("value", np.asarray(which if which is not None else rng.integers(0, len(variants), n), np.int32))
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)

    t = bpy.data.node_groups.new(name, "GeometryNodeTree")
    t.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    t.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    start, end = t.nodes.new("NodeGroupInput"), t.nodes.new("NodeGroupOutput")
    points = t.nodes.new("GeometryNodeMeshToPoints")
    put = t.nodes.new("GeometryNodeInstanceOnPoints")
    kinds = t.nodes.new("GeometryNodeCollectionInfo")
    kinds.inputs["Collection"].default_value = store
    kinds.inputs["Separate Children"].default_value = True
    kinds.inputs["Reset Children"].default_value = True
    put.inputs["Pick Instance"].default_value = True
    t.links.new(start.outputs[0], points.inputs[0])
    t.links.new(points.outputs[0], put.inputs["Points"])
    t.links.new(kinds.outputs[0], put.inputs["Instance"])
    for key, kind, socket in (
        ("kind", "INT", "Instance Index"),
        ("turn", "FLOAT_VECTOR", "Rotation"),
        ("size", "FLOAT_VECTOR", "Scale"),
    ):
        read = t.nodes.new("GeometryNodeInputNamedAttribute")
        read.data_type = kind
        read.inputs["Name"].default_value = key
        out = next(o for o in read.outputs if o.enabled and o.name == "Attribute")
        if key == "turn":
            convert = t.nodes.new("FunctionNodeEulerToRotation")
            t.links.new(out, convert.inputs[0])
            out = convert.outputs[0]
        t.links.new(out, put.inputs[socket])
    t.links.new(put.outputs[0], end.inputs[0])
    ob.modifiers.new("scatter", "NODES").node_group = t
    return ob


def upright(n, tilt=0.0):
    return np.stack([rng.normal(0, tilt, n), rng.normal(0, tilt, n), rng.uniform(0, 2 * np.pi, n)], -1)


# --- Plants -----------------------------------------------------------------------------------


def leaves(centres, normals, size):
    """A slightly folded card for each leaf."""
    n = len(centres)
    normals = normals + rng.normal(0, 0.55, (n, 3))
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    side = np.cross(normals, rng.normal(0, 1, (n, 3)))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    along = np.cross(normals, side)
    s = (size * rng.uniform(0.65, 1.3, n))[:, None]
    v = np.stack(
        [
            centres - along * s,
            centres + side * s * 0.55 + normals * s * 0.15,
            centres + along * s,
            centres - side * s * 0.55 + normals * s * 0.15,
        ],
        1,
    ).reshape(-1, 3)
    return v, np.arange(4 * n).reshape(-1, 4)


def limb(path, radii, sides=9):
    path = np.asarray(path, float)
    v, f = [], []
    for i, (p, r) in enumerate(zip(path, radii)):
        d = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        a = np.cross(d, [0.3, 1, 0.1])
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        for k in range(sides):
            q = 2 * np.pi * k / sides
            v.append(p + r * (np.cos(q) * a + np.sin(q) * b))
            if i:
                j = (k + 1) % sides
                f.append([(i - 1) * sides + k, (i - 1) * sides + j, i * sides + j, i * sides + k])
    return np.array(v), np.array(f)


def tree(name, tall, wide, clumps, per_clump, leaf, mat="oak", trunk=0.3):
    """A trunk, limbs that reach into the crown, and a crown made of clumps of leaves."""
    verts, faces, mats, shades, base = [], [], [], [], 0

    def add(v, f, m, s):
        nonlocal base
        verts.append(v)
        faces.append(f + base)
        mats.append(np.full(len(f), m))
        shades.append(s)
        base += len(v)

    middle = np.array([0, 0, tall * (0.5 + trunk / 2)])
    half = np.array([wide / 2, wide / 2, tall * (1 - trunk) / 2])
    # Clump centres spread evenly over the crown, with some inside it.
    k = np.arange(clumps) + 0.5
    phi, theta = np.arccos(1 - 1.75 * k / clumps), np.pi * (1 + 5**0.5) * k
    ball = np.stack([np.sin(phi) * np.cos(theta), np.sin(phi) * np.sin(theta), np.cos(phi)], -1)
    centres = middle + ball * half * rng.uniform(0.5, 0.88, (clumps, 1)) + rng.normal(0, wide * 0.035, (clumps, 3))
    if trunk > 0.05:
        r = tall * 0.032
        lean = rng.normal(0, 0.03 * tall, 2)
        top = np.array([lean[0], lean[1], tall * 0.62])
        steps = np.linspace(0, 1, 9)[:, None]
        path = top * steps + rng.normal(0, 0.012 * tall, (9, 3)) * steps
        radii = r * (1.0 - 0.72 * steps[:, 0]) + r * 0.7 * np.exp(-steps[:, 0] * 14)
        v, f = limb(path, radii, 12)
        add(v, f, 1, np.zeros(len(v)))
        for c in centres[rng.permutation(clumps)[: min(16, clumps)]]:
            a = path[rng.integers(3, 8)]
            bend = (a + c) / 2 + [0, 0, -0.03 * tall]
            v, f = limb([a, bend, c], [r * 0.42, r * 0.26, r * 0.06], 6)
            add(v, f, 1, np.zeros(len(v)))
    for c in centres:
        radius = wide * rng.uniform(0.13, 0.215)
        d = rng.normal(0, 1, (per_clump, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        d[:, 2] = np.where(d[:, 2] < -0.35, -d[:, 2], d[:, 2])
        lumps = 1 + 0.22 * np.sin(d[:, 0] * 7 + c[0]) * np.sin(d[:, 1] * 6 + c[1])
        p = c + d * radius * [1, 1, 0.78] * (lumps * rng.uniform(0.55, 1.05, per_clump) ** 0.5)[:, None]
        out = (p - middle) / half
        out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-6
        v, f = leaves(p, d * 0.7 + out * 0.5 + [0, 0, 0.35], leaf)
        light = np.clip(0.42 + 0.3 * d[:, 2] + rng.normal(0, 0.2, per_clump), 0, 1)
        add(v, f, 0, np.repeat(light, 4))
    return mesh(
        name, np.vstack(verts), np.vstack(faces), [mat, "bark"], np.concatenate(mats), np.concatenate(shades)
    )


def tuft(blades, tall, spread):
    """A clump of curved, tapering blades of grass."""
    v, f, s = [], [], []
    for i in range(blades):
        a, h = rng.uniform(0, 2 * np.pi), tall * rng.uniform(0.45, 1.1)
        root = np.array([*rng.normal(0, spread, 2), -0.03])
        way, w = np.array([np.cos(a), np.sin(a), 0]), 0.0055 + 0.004 * rng.random()
        side = np.array([-way[1], way[0], 0]) * w
        bend = h * rng.uniform(0.15, 0.8)
        for k, q in enumerate((0, 0.4, 0.75, 1)):
            p = root + way * bend * q**2 + np.array([0, 0, h * (q - 0.22 * q**3)])
            thin = 1 - 0.92 * q**1.6
            v += [p - side * thin, p + side * thin]
            s += [0.1 + 0.8 * q + rng.normal(0, 0.05)] * 2
            if k:
                b = 8 * i + 2 * k
                f.append([b - 2, b - 1, b + 1, b])
    return mesh("tuft", v, f, ["grass"], shade=np.clip(s, 0, 1))


def flower(mat, petals, size, tall):
    v, f = limb([[0, 0, 0], [0.01, 0, tall / 2], [0.03, 0.01, tall]], [0.004, 0.003, 0.003], 4)
    v, f, m, s = list(v), list(f), [0] * len(f), [0.3] * len(v)
    for i in range(petals):
        a = 2 * np.pi * i / petals
        d, e = np.array([np.cos(a), np.sin(a), 0.25]), np.array([-np.sin(a), np.cos(a), 0]) * size * 0.32
        c, b = np.array([0.03, 0.01, tall]), len(v)
        v += [c, c + d * size * 0.6 - e, c + d * size, c + d * size * 0.6 + e]
        f.append([b, b + 1, b + 2, b + 3])
        m.append(1)
        s += [0.2, 0.8, 1, 0.8]
    return mesh("flower", v, f, ["grass", mat], m, s)


# --- Land, again ------------------------------------------------------------------------------


def lay_land(name, xs, ys):
    x, y = np.meshgrid(xs, ys)
    z = height(x, y)
    d, half = road_distance(x, y)
    on = 1 - smooth(half - 0.25, half + 0.2, d + 0.12 * np.sin(x * 5.1 + y * 3.3) + 0.08 * np.sin(y * 9.7))
    ruts = np.exp(-(((np.abs(d) - 0.72) / 0.22) ** 2)) * smooth(0.9, 1.4, half)
    z = z - on * (0.07 + 0.06 * ruts)
    hashed, edge = fields(x, y)
    greens = np.array(
        [
            [0.125, 0.200, 0.040],
            [0.165, 0.235, 0.048],
            [0.095, 0.165, 0.040],
            [0.200, 0.245, 0.060],
            [0.330, 0.285, 0.095],
            [0.140, 0.215, 0.055],
            [0.240, 0.260, 0.070],
        ]
    )
    far = greens[np.minimum((hashed * len(greens)).astype(int), len(greens) - 1)]
    # Lines left by the tractor.
    lines = 0.93 + 0.07 * np.sign(np.sin((x * np.cos(hashed * 6) + y * np.sin(hashed * 6)) * 0.9))
    far = far * lines[..., None]
    near = np.array([0.105, 0.160, 0.032])
    mix = smooth(95, 135, y)[..., None]
    tint = near * (1 - mix) + far * mix
    # Moorland on the tops.
    moor = smooth(120, 260, z)[..., None]
    tint = tint * (1 - moor) + np.array([0.145, 0.150, 0.075]) * moor
    dirt = np.array([0.40, 0.325, 0.225]) * (1 - 0.22 * ruts[..., None])
    middle = np.exp(-((d / 0.28) ** 2)) * (1 - smooth(46, 56, y)) * 0.55
    dirt = dirt * (1 - middle[..., None]) + near * 1.2 * middle[..., None]
    tint = tint * (1 - on[..., None]) + dirt * on[..., None]
    w, h = len(xs), len(ys)
    i = np.arange(w * h).reshape(h, w)
    f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    ob = mesh(name, np.stack([x, y, z], -1).reshape(-1, 3), f, ["land"], smoothed=True)
    a = ob.data.attributes.new("tint", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([tint, np.ones((h, w, 1))], -1).astype(np.float32).ravel())


lay_land("near", np.arange(-77, 77.01, 0.11), np.arange(2, 113.01, 0.11))
lay_land("middle", np.arange(-420, 420.1, 1.2), np.arange(110, 620.1, 1.2))
lay_land("left", np.arange(-240, -74.9, 1.5), np.arange(2, 113.6, 1.5))
lay_land("right", np.arange(75, 240.1, 1.5), np.arange(2, 113.6, 1.5))
lay_land("far", np.arange(-2600, 2600.1, 8), np.arange(604, 4200, 8))
lay_land("far left", np.arange(-900, -419, 4), np.arange(110, 620.1, 4))
lay_land("far right", np.arange(420, 901, 4), np.arange(110, 620.1, 4))


# --- House ------------------------------------------------------------------------------------

house = bpy.data.objects.new("house", None)
house.location = (*HOUSE, 3.05)
house.rotation_euler = (0, 0, HOUSE_TURN)
scene.collection.objects.link(house)

W, D, EAVES, RIDGE = 10.4, 6.2, 4.7, 7.7
bm = bmesh.new()
ring = [(-D / 2, 0), (D / 2, 0), (D / 2, EAVES), (0, RIDGE - 0.12), (-D / 2, EAVES)]
ends = [[bm.verts.new((x, y, z)) for y, z in ring] for x in (-W / 2, W / 2)]
bm.faces.new(ends[0][::-1])
bm.faces.new(ends[1])
for i in range(5):
    j = (i + 1) % 5
    bm.faces.new((ends[0][i], ends[0][j], ends[1][j], ends[1][i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("walls")
bm.to_mesh(me)
bm.free()
me.materials.append(M["wall"])
walls = bpy.data.objects.new("walls", me)
walls.parent = house
scene.collection.objects.link(walls)

holes = []


def window(x, z, w, h, side=False):
    """A sash window, set back into the wall. `side` puts it in the gable instead of the front."""
    root = bpy.data.objects.new("window", None)
    root.parent = house
    root.location = (-W / 2, x, z) if side else (x, -D / 2, z)
    root.rotation_euler = (0, 0, -math.pi / 2 if side else 0)
    scene.collection.objects.link(root)
    hole = box("hole", (w, 0.6, h), (0, 0, 0), "wall", root, bevel=0)
    hole.hide_render = True
    holes.append(hole)
    box("pane", (w, 0.02, h), (0, 0.17, 0), "glass", root, bevel=0)
    f = 0.075
    for s in (-1, 1):
        box("frame", (f, 0.1, h), (s * (w - f) / 2, 0.12, 0), "paint", root)
        box("frame", (w, 0.1, f), (0, 0.12, s * (h - f) / 2), "paint", root)
        box("bar", (0.03, 0.05, h), (s * w / 6, 0.13, 0), "paint", root, bevel=0.005)
        box("bar", (w, 0.05, 0.03), (0, 0.13, s * h / 4), "paint", root, bevel=0.005)
    box("sash", (w, 0.08, 0.055), (0, 0.11, 0), "paint", root)
    box("sill", (w + 0.24, 0.26, 0.09), (0, -0.04, -h / 2 - 0.045), "stone", root)
    box("lintel", (w + 0.36, 0.1, 0.2), (0, -0.015, h / 2 + 0.1), "stone", root)


for x in (-3.35, 3.35):
    window(x, 1.45, 1.35, 1.45)
for x in (-3.35, 0, 3.35):
    window(x, 3.72, 1.1, 1.15)
window(0.0, 1.5, 1.1, 1.3, side=True)
window(0.0, 3.9, 0.95, 1.1, side=True)

hole = box("hole", (1.1, 0.6, 2.15), (0, -D / 2, 1.07), "wall", house, bevel=0)
hole.hide_render = True
holes.append(hole)
box("door", (1.0, 0.07, 2.1), (0, -D / 2 + 0.14, 1.05), "door", house)
for x in (-0.23, 0.23):
    for z, h in ((0.5, 0.65), (1.15, 0.45)):
        box("panel", (0.33, 0.03, h), (x, -D / 2 + 0.095, z), "door", house)
    box("light", (0.33, 0.03, 0.36), (x, -D / 2 + 0.095, 1.72), "glass", house, bevel=0)
box("knob", (0.06, 0.07, 0.06), (0.38, -D / 2 + 0.07, 1.02), "metal", house, bevel=0.02)
for s in (-1, 1):
    box("jamb", (0.08, 0.16, 2.2), (s * 0.54, -D / 2 + 0.08, 1.1), "paint", house)
    box("post", (0.13, 0.13, 2.35), (s * 0.95, -D / 2 - 1.05, 1.17), "wood", house)
    box("brace", (0.1, 1.2, 0.1), (s * 0.95, -D / 2 - 0.55, 2.32), "wood", house)
box("step", (1.9, 1.1, 0.16), (0, -D / 2 - 0.55, 0.06), "stone", house, bevel=0.04)
box("beam", (2.1, 0.13, 0.14), (0, -D / 2 - 1.05, 2.38), "wood", house)
box("lamp", (0.12, 0.12, 0.2), (0.72, -D / 2 - 0.1, 1.95), "lamp", house, bevel=0.02)

for hole in holes:
    cut = walls.modifiers.new("cut", "BOOLEAN")
    cut.object, cut.operation, cut.solver = hole, "DIFFERENCE", "EXACT"


def slates(width, length, slope, origin, facing, name):
    """One side of a roof, laid tile by tile. `origin` is the middle of its lower edge."""
    across, down = 0.27, 0.24
    rows, cols = int(length / down) + 1, int(width / across) + 1
    r, c = [a.ravel() for a in np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")]
    x = (c + 0.5 * (r % 2)) * across - width / 2 + rng.normal(0, 0.006, len(r))
    along = np.minimum(r * down, length - 0.05)
    x = np.clip(x, -width / 2, width / 2)
    sag = -0.05 * np.cos(x / width * np.pi) * np.sin(along / length * np.pi)
    y = along * math.cos(slope)
    z = along * math.sin(slope) + sag + 0.02
    at = np.stack([x, y, z], -1)
    tilt = np.stack(
        [slope - 0.075 + rng.normal(0, 0.02, len(r)), rng.normal(0, 0.016, len(r)), rng.normal(0, 0.02, len(r))], -1
    )
    kinds = [box("slate", (across * 0.97, 0.34, 0.022), (0, 0, 0), "tile", bevel=0.005) for _ in range(2)]
    ob = scatter(name, kinds, at, tilt, rng.uniform(0.97, 1.02, len(r)))
    ob.parent, ob.location, ob.rotation_euler = house, origin, (0, 0, facing)


slope = math.atan2(RIDGE - EAVES, D / 2)
over = 0.38
run = (D / 2 + over) / math.cos(slope)
low = EAVES - over * math.tan(slope)
slates(W + 0.6, run, slope, (0, -D / 2 - over, low + 0.06), 0, "front roof")
slates(W + 0.6, run, slope, (0, D / 2 + over, low + 0.06), math.pi, "back roof")
for s in (-1, 1):
    middle = (0, s * (D / 2 + over) / 2, (RIDGE + low) / 2 - 0.02)
    box("under", (W + 0.55, run, 0.07), middle, "wood", house, (-s * slope, 0, 0))
    for e in (-1, 1):
        box("verge", (0.05, run, 0.2), (e * (W / 2 + 0.3), *middle[1:]), "paint", house, (-s * slope, 0, 0))
    box("gutter", (W + 0.6, 0.11, 0.1), (0, s * (D / 2 + over + 0.05), low + 0.0), "metal", house, bevel=0.04)
box("pipe", (0.08, 0.08, EAVES), (W / 2 - 0.2, -D / 2 - 0.07, EAVES / 2), "metal", house, bevel=0.03)
n = int((W + 0.6) / 0.42)
for i in range(n):
    x = (i + 0.5) * (W + 0.6) / n - (W + 0.6) / 2
    box("ridge", (0.44, 0.26, 0.13), (x, 0, RIDGE + 0.09), "tile", house, (0, rng.normal(0, 0.012), 0), 0.05)
porch = math.radians(33)
slates(2.5, 1.7, porch, (0, -D / 2 - 1.4, 2.42), 0, "porch roof")
box("porch", (2.4, 1.65, 0.06), (0, -D / 2 - 0.7, 2.80), "wood", house, (porch, 0, 0))
for x in (-W / 2 + 0.55, W / 2 - 0.55):
    box("chimney", (0.95, 0.75, 2.2), (x, 0, RIDGE + 0.35), "brick", house, bevel=0.02)
    box("cap", (1.12, 0.92, 0.12), (x, 0, RIDGE + 1.35), "brick", house, bevel=0.02)
    box("cap", (1.04, 0.84, 0.1), (x, 0, RIDGE + 1.5), "stone", house, bevel=0.02)
    for s in (-0.22, 0.22):
        bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=0.14, radius2=0.105, depth=0.5)
        pot = bpy.context.object
        pot.parent, pot.location = house, (x + s, 0, RIDGE + 1.78)
        pot.data.materials.append(M["tile"])
box("plinth", (W + 0.1, D + 0.1, 0.5), (0, 0, 0.0), "stone", house, bevel=0.03)


def at_house(x, y):
    return HOUSE + turn(np.array([x, y], float), HOUSE_TURN)


# --- Planting ----------------------------------------------------------------------------------


def on_land(xy):
    xy = np.asarray(xy, float)
    return np.column_stack([xy, height(xy[:, 0], xy[:, 1])])


near_trees = [tree(f"oak {i}", 9.5, w, 58, 1300, 0.105) for i, w in enumerate((8.4, 9.2))]
spots = np.array([at_house(9.6, 3.5), at_house(-9.4, 7.5), at_house(14.5, 9.5), [-24, 84], [-31, 78], [33, 80], [40, 74], [-47, 88]])
if not WIDE:
    spots = spots[1:]
    spots = np.vstack([at_house(9.9, 6.5), spots])
scatter(
    "trees", near_trees, on_land(spots) - [0, 0, 0.1], upright(len(spots)), np.array([1.0, 0.92, 1.2, 0.95, 1.1, 1.0, 1.15, 1.0])
)

# Hedges between the fields, woods, and trees that stand alone.
bushes = [tree(f"bush {i}", 2.5, 3.0, 16, 420, 0.10, "hedge", 0.0) for i in range(3)]
light_trees = [tree(f"far oak {i}", 10, w, 34, 260, 0.26) for i, w in enumerate((8, 9.5, 7))]
n = 900_000
y = 135 + 1300 * rng.random(n) ** 1.6
x = rng.uniform(-0.75, 0.75, n) * (y + 60)
hashed, edge = fields(x, y)
high = height(x, y)
hedge = np.where((edge < 0.9 + y / 700) & (high < 170))[0]
keep = hedge[rng.random(len(hedge)) < 0.9]
xy = np.column_stack([x[keep], y[keep]])
size = rng.uniform(0.7, 1.15, len(xy)) * (1 + xy[:, 1] / 1400)
scatter("hedges", bushes, on_land(xy) - [0, 0, 0.25], upright(len(xy)), np.column_stack([size * 1.2, size * 1.2, size]))
wood = np.sin(x / 47 + 2) * np.sin(y / 61) + 0.5 * np.sin(x / 19 + y / 23)
woods = np.where((wood > 1.2) & (y > 210) & (rng.random(n) < 0.12))[0]
lone = np.where((edge < 2.2) & (rng.random(n) < 0.0045))[0]
pick = np.concatenate([woods, lone])
xy = np.column_stack([x[pick], y[pick]])
scatter("woods", light_trees, on_land(xy) - [0, 0, 0.3], upright(len(xy)), rng.uniform(0.65, 1.2, len(xy)))
print("hedges", len(keep), "trees", len(pick))

# The garden, and roses around the door.
beds = np.vstack(
    [[at_house(x, -D / 2 - 0.55 + rng.normal(0, 0.12)) for x in np.concatenate([np.arange(-4.9, -1.5, 0.5), np.arange(1.7, 5.0, 0.5)])]]
)
shrubs = [tree(f"shrub {i}", 1.0, 1.15, 9, 420, 0.045, "hedge", 0.0) for i in range(3)]
scatter("beds", shrubs, on_land(beds) + [0, 0, -0.08], upright(len(beds)), rng.uniform(0.55, 1.0, len(beds)))


def climber(x0, x1, z0, z1, n, blooms, y=-D / 2 - 0.09):
    x, z = rng.uniform(x0, x1, n), rng.uniform(z0, z1, n)
    keep = np.sin(x * 4 + z * 3) + np.sin(z * 5 - x * 2) + rng.normal(0, 0.5, n) > -0.55
    p = np.column_stack([x, y + rng.normal(0, 0.07, n), z])[keep]
    v, f = leaves(p, np.tile([0, -1, 0.4], (len(p), 1)), 0.055)
    ob = mesh("climber", v, f, ["hedge"], shade=np.repeat(rng.random(len(p)), 4))
    ob.parent = house
    q = p[rng.permutation(len(p))[:blooms]] + [0, -0.09, 0]
    v, f = leaves(np.repeat(q, 5, 0) + rng.normal(0, 0.025, (5 * len(q), 3)), np.tile([0, -1, 0.3], (5 * len(q), 1)), 0.045)
    ob = mesh("roses", v, f, ["pink"], shade=rng.random(len(v)))
    ob.parent = house


climber(-1.35, -0.72, 0.1, 2.9, 2600, 60)
climber(0.72, 1.35, 0.1, 2.9, 2600, 60)
climber(-2.2, 2.2, 2.7, 3.05, 1800, 60)
climber(4.35, 5.15, 0.1, 4.3, 4200, 90)

# Dry stone walls, built course by course.
rocks = []
for i in range(6):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.17, segments=2, affect="EDGES")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    for v in bm.verts:
        v.co += 0.12 * noise.noise_vector(v.co * 1.7 + Vector((i * 9, 0, 0)))
    me = bpy.data.meshes.new("rock")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["stone"])
    ob = bpy.data.objects.new("rock", me)
    scene.collection.objects.link(ob)
    rocks.append(ob)


def stone_wall(points, tall=1.05):
    line = spline(np.asarray(points, float), 1200)
    steps = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    at, turns, sizes = [], [], []
    courses = 7
    for course in range(courses + 1):
        cap = course == courses
        s = rng.uniform(0, 0.3)
        while s < steps[-1]:
            long = rng.uniform(0.10, 0.17) if cap else rng.uniform(0.22, 0.5)
            m = s + long / 2
            x, y = np.interp(m, steps, line[:, 0]), np.interp(m, steps, line[:, 1])
            x2, y2 = np.interp(m + 0.2, steps, line[:, 0]), np.interp(m + 0.2, steps, line[:, 1])
            a = math.atan2(y2 - y, x2 - x)
            h = tall / courses
            z = height(x, y) + h * (course + 0.45) + (0.06 if cap else 0)
            thick = 0.52 - 0.02 * course
            at.append([x + rng.normal(0, 0.015), y + rng.normal(0, 0.015), z])
            turns.append([rng.normal(0, 0.05), rng.normal(0, 0.12 if cap else 0.04), a + rng.normal(0, 0.05)])
            sizes.append([long * 1.05, thick, 0.3 if cap else h * rng.uniform(1.0, 1.2)])
            s += long
    return at, turns, sizes


gate = [at_house(-1.6, -D / 2 - 5.2), at_house(1.6, -D / 2 - 5.2)]
runs = [
    stone_wall([gate[0], at_house(-7.5, -D / 2 - 4.8), at_house(-10.5, -D / 2 - 1.5), at_house(-12, 6)]),
    stone_wall([gate[1], at_house(7.5, -D / 2 - 4.6), at_house(12.5, -D / 2 - 1.5), at_house(17, 5)]),
    stone_wall([[-135, 92], [-60, 74], [-38, 66], [-20, 62], at_house(-10.5, -D / 2 - 1.5)]),
    stone_wall([at_house(12.5, -D / 2 - 1.5), [30, 58], [46, 62], [66, 70], [135, 86]]),
]
scatter("stone walls", rocks, *[np.array(sum((list(r[k]) for r in runs), [])) for k in range(3)])
for g in gate:
    box("gatepost", (0.34, 0.34, 1.5), (*g, float(height(*g)) + 0.7), "stone", bevel=0.04)

# Sheep.
def sheep(name, grazing):
    parts = []
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1)
    body = bpy.context.object
    for v in body.data.vertices:
        v.co *= 1 + 0.10 * noise.noise(v.co * 5) + 0.05 * noise.noise(v.co * 13)
        v.co = Vector((v.co.x * 0.62, v.co.y * 0.36, v.co.z * 0.38 + 0.75))
    body.data.materials.append(M["wool"])
    parts.append(body)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(0.76, 0, 0.42 if grazing else 1.0))
    head = bpy.context.object
    head.scale, head.rotation_euler = (0.22, 0.12, 0.13), (0, 1.0 if grazing else 0.45, 0)
    head.data.materials.append(M["face"])
    parts.append(head)
    for x in (-0.36, 0.36):
        for y in (-0.16, 0.16):
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.05, depth=0.5, location=(x, y, 0.24))
            bpy.context.object.data.materials.append(M["face"])
            parts.append(bpy.context.object)
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = name
    for p in body.data.polygons:
        p.use_smooth = True
    return body


flock = np.array(
    [
        # Inside the bends of the lane, and beside it.
        [4.2, 37], [6.8, 39.5], [1.6, 40.5], [9.5, 48], [13, 51.5], [8.5, 26.5],
        # To its right.
        [16.5, 44], [19.5, 47.5], [18, 38], [23, 42], [25.5, 48], [15.5, 31], [22.5, 35],
        # To its left.
        [-3.5, 45], [-6, 50], [-9.5, 47], [-12.5, 53], [-17, 49],
    ],
    float,
)
scatter("flock", [sheep("ewe", True), sheep("ram", False)], on_land(flock), upright(len(flock)), rng.uniform(0.85, 1.1, len(flock)))

# Grass, thicker near the camera, and kept off the road and out of the house.
def meadow(n, y0, y1, power=1.0):
    y = y0 + (y1 - y0) * rng.random(n) ** power
    x = rng.uniform(-1.35, 1.35, n) * (y + 4)
    d, half = road_distance(x, y)
    local = turn(np.column_stack([x, y]) - HOUSE, -HOUSE_TURN)
    inside = (np.abs(local[:, 0]) < W / 2 + 0.1) & (np.abs(local[:, 1]) < D / 2 + 0.1)
    centre = (d < 0.22) & (y < 52) & (rng.random(n) < 0.5)
    ok = ((d > half - 0.05 + rng.random(n) * 0.25) | centre) & ~inside
    return np.column_stack([x, y])[ok], d[ok], half[ok]


xy, d, half = meadow(860_000, 9, 105, 1.35)
patch = 0.5 + 0.5 * np.sin(xy[:, 0] / 3.1 + 2 * np.sin(xy[:, 1] / 4.7)) * np.sin(xy[:, 1] / 2.9)
size = rng.uniform(0.6, 1.1, len(xy)) * (0.65 + 0.6 * patch)
size *= np.where(d < half + 0.1, 0.45, 1) * (1 + 0.35 * np.exp(-(((d - half - 0.7) / 0.6) ** 2)))
size *= 1 - 0.35 * smooth(50, 62, xy[:, 1])
tufts = [tuft(26, 0.34, 0.085) for _ in range(6)]
wide = size * (1 + xy[:, 1] / 70)
scatter("grass", tufts, on_land(xy), upright(len(xy), 0.1), np.column_stack([wide, wide, size]))

xy, d, half = meadow(52_000, 10, 62, 1.3)
drift = np.sin(xy[:, 0] / 2.3 + 1) * np.sin(xy[:, 1] / 3.1) + rng.normal(0, 0.35, len(xy))
xy = xy[(drift > 0.35) & (d > half + 0.2)]
blooms = [flower("white", 9, 0.045, 0.34), flower("yellow", 6, 0.036, 0.30), flower("white", 8, 0.04, 0.40), flower("pink", 5, 0.036, 0.36)]
scatter(
    "flowers", blooms, on_land(xy), upright(len(xy), 0.12), rng.uniform(0.8, 1.25, len(xy)), rng.choice(4, len(xy), p=[0.42, 0.3, 0.2, 0.08])
)


# --- Light ------------------------------------------------------------------------------------

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
scene.collection.objects.link(sun)
if DAY:
    sun.data.energy, sun.data.color, sun.data.angle = 9.0, (1, 0.83, 0.60), math.radians(0.9)
    sun.rotation_euler = Vector((0.82, 0.36, -0.40)).to_track_quat("-Z", "Y").to_euler()
else:
    # The last of the light, from behind the hills on the right.
    sun.data.energy, sun.data.color, sun.data.angle = 0.8, (0.50, 0.62, 1), math.radians(8)
    sun.rotation_euler = Vector((0.6, 0.55, -0.6)).to_track_quat("-Z", "Y").to_euler()
    for x, y, z, power, size in (
        (-3.35, -D / 2 - 1.3, 1.9, 26, 1.4),
        (3.35, -D / 2 - 1.3, 1.9, 26, 1.4),
        (0.3, -D / 2 - 1.5, 2.1, 34, 0.4),
    ):
        lamp = bpy.data.objects.new("glow", bpy.data.lights.new("glow", "AREA"))
        lamp.data.energy, lamp.data.color, lamp.data.size = power, (1, 0.55, 0.22), size
        lamp.parent, lamp.location, lamp.rotation_euler = house, (x, y, z), (math.radians(35), 0, 0)
        lamp.visible_camera = False
        scene.collection.objects.link(lamp)

world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
t = world.node_tree
t.nodes.clear()
n = lambda kind, **kw: node(t, kind, **kw)
place = n("ShaderNodeTexCoord")
split = n("ShaderNodeSeparateXYZ")
t.links.new(place.outputs["Generated"], split.inputs[0])
if DAY:
    stops = [(0.0, (0.90, 0.93, 0.90)), (0.10, (0.66, 0.86, 0.97)), (0.28, (0.36, 0.69, 0.98)), (0.7, (0.20, 0.50, 0.90))]
else:
    stops = [(0.0, (0.95, 0.36, 0.13)), (0.055, (0.55, 0.19, 0.19)), (0.13, (0.14, 0.075, 0.18)), (0.24, (0.032, 0.042, 0.13)), (0.7, (0.010, 0.017, 0.06))]
sky = ramp(t, n, split.outputs["Z"], *stops)
# Thin cloud, drawn out along the horizon.
stretch = n("ShaderNodeMapping")
stretch.inputs["Scale"].default_value = (1.5, 1.5, 8.5)
stretch.inputs["Location"].default_value = (0.35, 0.2, 0.15)
t.links.new(place.outputs["Generated"], stretch.inputs[0])
cloud = n("ShaderNodeTexNoise")
cloud.inputs["Scale"].default_value = 1.9
cloud.inputs["Detail"].default_value = 11
cloud.inputs["Roughness"].default_value = 0.56
cloud.inputs["Distortion"].default_value = 0.35
t.links.new(stretch.outputs[0], cloud.inputs["Vector"])
cover = ramp(t, n, cloud.outputs[0], (0.50, (0, 0, 0)), (0.74, (0.85, 0.85, 0.85)))
mix = n("ShaderNodeMixRGB")
t.links.new(cover, mix.inputs[0])
t.links.new(sky, mix.inputs[1])
if DAY:
    mix.inputs[2].default_value = (0.98, 0.95, 0.90, 1)
else:
    lit = ramp(t, n, split.outputs["Z"], (0.0, (1.0, 0.36, 0.16)), (0.11, (0.30, 0.10, 0.16)), (0.24, (0.055, 0.055, 0.14)))
    t.links.new(lit, mix.inputs[2])
seen = n("ShaderNodeBackground")
t.links.new(mix.outputs[0], seen.inputs[0])
# What lights the land is a little stronger than what the camera sees.
light = n("ShaderNodeBackground")
t.links.new(mix.outputs[0], light.inputs[0])
light.inputs[1].default_value = 0.95 if DAY else 4.2
path = n("ShaderNodeLightPath")
both = n("ShaderNodeMixShader")
t.links.new(path.outputs["Is Camera Ray"], both.inputs[0])
t.links.new(light.outputs[0], both.inputs[1])
t.links.new(seen.outputs[0], both.inputs[2])
t.links.new(both.outputs[0], n("ShaderNodeOutputWorld").inputs[0])

# --- Camera -----------------------------------------------------------------------------------

camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(camera)
scene.camera = camera
width, tall = (6000, 2730) if WIDE else (1800, 3600)
horizon = 0.31 if WIDE else 0.404  # From the bottom of the picture.
camera.data.sensor_fit = "HORIZONTAL"
camera.data.lens = 14.07 if WIDE else 48.9  # Wide, as the page starts here and moves in.
camera.data.shift_y = (0.5 - horizon) * tall / width
camera.data.clip_end = 9000
camera.location = (0, 0, 7.2)
camera.rotation_euler = (math.pi / 2, 0, 0 if WIDE else math.radians(-3.5))

r = scene.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y, r.resolution_percentage = width, tall, SCALE
if CLOSE:
    # The part of the picture that the page ends on, much sharper. src/style.css lays it over the
    # whole picture, so it has these numbers too.
    left, top, right, bottom, sharper = (2380, 1390, 3700, 2190, 3.6) if WIDE else (530, 1520, 1480, 2720, 2.2)
    r.resolution_percentage = round(SCALE * sharper)
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = left / width, right / width
    r.border_min_y, r.border_max_y = 1 - bottom / tall, 1 - top / tall
r.filepath = OUT
r.image_settings.file_format = "PNG"
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("METAL", "OPTIX", "CUDA", "HIP"):
    try:
        prefs.compute_device_type = kind
        break
    except TypeError:
        continue
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type != "CPU"
scene.cycles.device = "GPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.adaptive_threshold = 0.012
scene.cycles.max_bounces = 6
scene.cycles.sample_clamp_indirect = 6
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Punchy"
scene.view_settings.exposure = 0.8 if DAY else 1.15
bpy.ops.render.render(write_still=True)
print("done", OUT)
