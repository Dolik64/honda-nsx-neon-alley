"""Puts the car into neon_alley_scene.blend and rebuilds the changes we made to it: smoother body, new materials,
recessed vents in the headlight lids, side markers, splitter bolts and the spare rims in the shop window.

1. Download "2020 Honda NSX (NA1) LB WORKS" by Ddiaz Design from Sketchfab (link in the README) and unpack it,
   including the inner FINAL_MODEL_LB.zip.
2. Run, with the folder that holds FINAL_MODEL_LB.fbx:

   blender neon_alley_scene.blend --python scripts/add_car.py -- /path/to/unpacked/model

   Add a third argument, OUT.blend, to save the result there. Your copy then contains the model,
   so the model's licence (CC BY-NC-SA 4.0) applies to it. Please don't upload it.
"""
import bpy, bmesh, sys, os, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not args:
    raise SystemExit("Usage: blender neon_alley_scene.blend --python scripts/add_car.py -- MODEL_FOLDER [OUT.blend]")
SRC = os.path.abspath(args[0])
D = bpy.data
FILES = {}
for folder, _, names in os.walk(SRC):
    for n in names:
        FILES.setdefault(n, os.path.join(folder, n))
if "FINAL_MODEL_LB.fbx" not in FILES:
    raise SystemExit("FINAL_MODEL_LB.fbx was not found in " + SRC + " (unpack the inner zip too)")

# ---------------------------------------------------------------- import
import addon_utils
addon_utils.enable("io_scene_fbx")
before = set(D.objects)
bpy.ops.import_scene.fbx(filepath=FILES["FINAL_MODEL_LB.fbx"])
bpy.context.view_layer.update()
new = [o for o in D.objects if o not in before]
root = D.objects["CAR_GOES_HERE"]
root.location, root.scale = (0, 0, 0), (1, 1, 1)
root.hide_viewport = root.hide_render = True
meshes = [o for o in new if o.type == "MESH" and len(o.data.polygons)]
world = {o: o.matrix_world.copy() for o in meshes}
for o in meshes:                                   # the file is in 1:100, facing the right way already
    o.parent = None
    o.data.transform(Matrix.Scale(100, 4) @ world[o])
    o.matrix_world = Matrix()
    for c in list(o.users_collection):
        c.objects.unlink(o)
    D.collections["CAR"].objects.link(o)
    o.parent = root
for o in new:
    if o not in meshes:
        D.objects.remove(o)

# ---------------------------------------------------------------- light linking: some lamps light only the car
for o in meshes:
    if "Window" not in o.name:
        D.collections["CAR_NO_GLASS"].objects.link(o)
    if "Kit0_Window_Geo" in o.name:
        for n in ("CAR_WINDOWS_A", "CAR_WINDOWS_B", "EXCEPT_CAR_WINDOWS"):
            D.collections[n].objects.link(o)
        for i, q in enumerate(D.collections["EXCEPT_CAR_WINDOWS"].objects):
            D.collections["EXCEPT_CAR_WINDOWS"].collection_objects[i].light_linking.link_state = "EXCLUDE"
    if "Paint_Geo" in o.name:
        D.collections["CAR_PAINT"].objects.link(o)


# ---------------------------------------------------------------- materials: the node trees ship with the scene, the pictures come from the model
own = D.materials
MAP = {"PaintA": "Paint_PearlWhite", "1992Base_": "Underbody", "WindowA": "Window_Glass", "b4a5d32": "Calliper", "Carbon2M": "Carbon",
       "1992Coloured": "Trim_Coloured", "EngineA": "Engine", "BadgeA_": "Badges", "1992InteriorA": "Interior", "InteriorTilling": "Interior_Fabric",
       "TexturedA": "Textured", "ManufacturerPlate": "Licence_Plate", "SpecularTint": "Exhaust_Titanium", "LightA": "Lamp_Inner",
       "8781de3": "Calliper_Badge", "a9741ee": "Wheel_Hardware", **{f"Grille{i}A": f"Grille{i}" for i in range(1, 8)}}
GLASS = ("red_glass", "red_glass_2", "red_glass_3", "light_glass")
for o in meshes:
    for slot in o.material_slots:
        old = slot.material
        if not old:
            continue
        base = old.name.split(".")[0]
        if "WindowInside" in o.name:
            slot.material = own["Window_Inner"]
        elif base in GLASS:
            slot.material = own[base]
        else:
            key = next((k for k in MAP if k in old.name), None)
            if key:
                slot.material = own[MAP[key]]
            else:
                print("no material for", old.name)
for m in D.materials:
    for n in m.node_tree.nodes if m.node_tree else ():
        if n.type == "TEX_IMAGE" and not n.image and n.label:
            name, _, space = n.label.partition("|")
            if name not in FILES:
                print("texture not found:", name)
                continue
            i = D.images.load(FILES[name], check_existing=False)
            if space:
                i.colorspace_settings.name = space
            n.image = i

# ---------------------------------------------------------------- wheels: one mesh, split into tyre, disc, spokes and lip
for name in ("polySurface1", "polySurface188", "polySurface375", "polySurface563"):
    me = next(q for q in meshes if q.name.split(".")[0] == name).data
    for m in ("Tyre", "Brake_Disc", "Rim_Face_Bronze", "Rim_Lip_Polished"):
        me.materials.append(own[m])
    ys, zs = [v.co.y for v in me.vertices], [v.co.z for v in me.vertices]
    cy, cz, rad = (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2, (max(zs) - min(zs)) / 2
    uv = me.uv_layers[0].data
    for q in me.polygons:
        u = sum((uv[l].uv for l in q.loop_indices), Vector((0, 0))) / q.loop_total
        r = (u - Vector((.5, .5))).length
        g = math.hypot(q.center.y - cy, q.center.z - cz) / rad
        if g > .8 or .262 < r < .385 or (u.x > .61 and u.y > .665):
            q.material_index = 1
        elif r < .222:
            q.material_index = 2 if r > .05 else 0
        else:
            q.material_index = 4 if g > .665 else 3


# ---------------------------------------------------------------- smoother surface
def smooth(o, n):
    """Curved point-normal triangles: every triangle becomes n*n small ones that follow the vertex normals.
    Sharp edges stay closed, control points that would bulge too much stay straight."""
    me = o.data
    t = len(me.polygons)
    co = np.empty(len(me.vertices) * 3, "f")
    me.vertices.foreach_get("co", co)
    vi = np.empty(t * 3, "i")
    me.polygons.foreach_get("vertices", vi)
    p = co.reshape(-1, 3)[vi].reshape(t, 3, 3).astype("d")
    nr = np.empty(t * 9, "f")
    me.corner_normals.foreach_get("vector", nr)
    nr = nr.reshape(t, 3, 3).astype("d")
    nr /= np.maximum(np.linalg.norm(nr, axis=2, keepdims=True), 1e-12)
    mi = np.empty(t, "i")
    me.polygons.foreach_get("material_index", mi)
    uvs = []
    for l in me.uv_layers:
        a = np.empty(t * 6, "f")
        l.uv.foreach_get("vector", a)
        uvs.append((l.name, a.reshape(t, 3, 2)))
    ks = [(0, 1), (1, 0), (1, 2), (2, 1), (2, 0), (0, 2)]
    pi, pj, ni = (np.concatenate(x) for x in zip(*[(p[:, i], p[:, j], nr[:, i]) for i, j in ks]))
    e = pj - pi
    straight = pi + e / 3
    b = straight - (e * ni).sum(1, keepdims=True) * ni / 3
    # the same edge in the neighbouring triangle
    _, w = np.unique(np.round(p.reshape(-1, 3), 5), axis=0, return_inverse=True)
    w = w.reshape(-1, 3)
    key = np.concatenate([w[:, i].astype("i8") * 10 ** 7 + w[:, j] for i, j in ks])
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    inv = inv.reshape(-1)
    order = np.argsort(key, kind="stable")
    first = np.r_[0, np.cumsum(cnt)[:-1]][cnt == 2]
    n2 = ni.copy()
    x, y = order[first], order[first + 1]
    n2[x], n2[y] = ni[y], ni[x]
    mean = np.zeros((len(cnt), 3))
    np.add.at(mean, inv, b)
    mean = (mean / cnt[:, None])[inv]
    c = np.cross(ni, n2)
    c /= np.maximum(np.linalg.norm(c, axis=1, keepdims=True), 1e-12)
    crease = pi + c * (e * c).sum(1, keepdims=True) / 3
    b = np.where(((ni * n2).sum(1) < .999)[:, None], crease, mean)
    b = np.where((np.linalg.norm(b - straight, axis=1) > .15 * np.linalg.norm(e, axis=1))[:, None], straight, b)
    b = {k: b[q * t:(q + 1) * t] for q, k in enumerate(ks)}
    mid = sum(b.values()) / 6
    mid = mid + (mid - p.mean(1)) / 2
    bc = np.array([(n - i - j, i, j) for i in range(n + 1) for j in range(n + 1 - i)]) / n
    u = [bc[:, k][None, :, None] for k in range(3)]
    v = sum(u[k] ** 3 * p[:, k][:, None] for k in range(3)) + 6 * u[0] * u[1] * u[2] * mid[:, None]
    v = v + sum(3 * u[i] ** 2 * u[j] * b[i, j][:, None] for i, j in b)
    at = {tuple(q): k for k, q in enumerate(np.round(bc[:, 1:] * n).astype(int).tolist())}
    f = []
    for i in range(n):
        for j in range(n - i):
            f.append((at[i, j], at[i + 1, j], at[i, j + 1]))
            if i + j < n - 1:
                f.append((at[i + 1, j], at[i + 1, j + 1], at[i, j + 1]))
    f = np.array(f)
    k = len(bc)
    faces = (np.arange(t)[:, None, None] * k + f[None]).reshape(-1)
    new = D.meshes.new(me.name + "_smooth")
    new.vertices.add(t * k)
    new.vertices.foreach_set("co", v.astype("f").ravel())
    new.loops.add(len(faces))
    new.loops.foreach_set("vertex_index", faces.astype("i"))
    new.polygons.add(len(faces) // 3)
    new.polygons.foreach_set("loop_start", np.arange(0, len(faces), 3, dtype="i"))
    for m in me.materials:
        new.materials.append(m)
    new.polygons.foreach_set("material_index", np.repeat(mi, len(f)).astype("i"))
    for name, a in uvs:
        l = new.uv_layers.new(name=name)
        l.uv.foreach_set("vector", np.einsum("kc,tcx->tkx", bc, a).reshape(-1, 2)[faces].astype("f").ravel())
    new.update(calc_edges=True)
    new.polygons.foreach_set("use_smooth", np.ones(len(new.polygons), "?"))
    q = np.einsum("kc,tcx->tkx", bc, nr).reshape(-1, 3)
    q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12)
    new.normals_split_custom_set_from_vertices(q.astype("f"))
    o.data = new


PIECES = {"Paint_Geo": 4, "Coloured_Geo": 3, "Badge_Geo": 4, "Carbon2M_Geo": 4, "Kit0_Window_Geo": 4, "NSXLB:Light_Geo": 4, "SpecularTint_Geo": 4,
          **{f"Grille{i}_Geo": 2 for i in range(1, 8)}}
WHEELS = {"polySurface1": 6, "polySurface375": 6, "polySurface568": 3, "polySurface618": 3}      # the two wheels the camera sees
for o in meshes:
    n = WHEELS.get(o.name.split(".")[0]) or next((v for k, v in PIECES.items() if k in o.name), 0)
    if n:
        smooth(o, n)

# ---------------------------------------------------------------- small parts, placed by looking at the car through the scene camera
details = D.collections.new("CAR_DETAILS")
bpy.context.scene.collection.children.link(details)
trees = []
for o in meshes:
    c = np.empty(len(o.data.vertices) * 3, "f")
    o.data.vertices.foreach_get("co", c)
    trees.append((o, BVHTree.FromPolygons(c.reshape(-1, 3).tolist(), [q.vertices[:] for q in o.data.polygons])))


def hit(origin, direction):
    best = None
    for o, t in trees:
        h = t.ray_cast(origin, direction.normalized())
        if h[0] is not None and (best is None or h[3] < best[2]):
            best = (h[0], h[1], h[3], o)
    return best


cam = bpy.context.scene.camera.matrix_world.copy()
eye = cam.translation.copy()


def ray(x, y):
    """direction through a point of the 1182 x 1476 layout picture"""
    return (cam.to_3x3() @ Vector(((x - 591) / 2091, (738 - y) / 2091, -1))).normalized()


def add(name, verts, faces, mat, flat=False):
    me = D.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(own[mat])
    if not flat:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = D.objects.new(name, me)
    details.objects.link(o)
    return o


# bolts along the splitter
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=.0085, radius2=.0085, depth=.002)
top = bmesh.new()
bmesh.ops.create_uvsphere(top, u_segments=20, v_segments=8, radius=.006)
for v in top.verts:
    v.co.z = max(0, v.co.z * .7) + .001
bolt, tmp = D.meshes.new("Bolt"), D.meshes.new("tmp")
top.to_mesh(tmp)
bm.from_mesh(tmp)
bm.to_mesh(bolt)
D.meshes.remove(tmp)
bolt.polygons.foreach_set("use_smooth", [True] * len(bolt.polygons))
bolt.materials.append(own["Bolt_Steel"])
for i in range(17):
    h = hit(Vector((-.76 + i * .095, -3.2, .098)), Vector((0, 1, 0)))
    if h and h[0].y < -1.5:
        o = D.objects.new("Splitter_Bolt", bolt)
        o.location = h[0] + h[1] * .0008
        o.rotation_euler = h[1].to_track_quat("Z", "Y").to_euler()
        details.objects.link(o)


# side marker, laid onto the fender
def patch(name, quad, n, height, mat):
    q = [Vector(p) for p in quad]
    pts, nn = [], Vector()
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / n, j / n
            p = (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v
            h = hit(eye, ray(p.x, p.y))
            pts.append(h[0] if h else (pts[-1] if pts else eye))
            nn += h[1] if h else Vector((0, -1, 0))
    nn.normalize()
    m = n + 1
    add(name, [pts[j * m + i] + nn * height(i / n, j / n) for j in range(m) for i in range(m)],
        [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(n) for i in range(n)], mat)


def bezel(u, v):
    e = min(u, 1 - u, v, 1 - v)
    return .007 * min(1, e / .10 * 2) if e < .10 else .0025


patch("Side_Marker_Bezel", ((699, 970), (729, 965), (724, 1002), (705, 1003)), 40, bezel, "Trim_Black_Satin")
q = D.objects["Side_Marker_Bezel"]           # the lens sits on the bezel, so the next rays have to see it
trees.append((q, BVHTree.FromPolygons([v.co[:] for v in q.data.vertices], [f.vertices[:] for f in q.data.polygons])))
patch("Side_Marker_Lens", ((702.5, 974), (725, 970), (721, 998), (707.5, 999)), 24,
      lambda u, v: .0035 + .004 * math.sin(math.pi * u) * math.sin(math.pi * v), "Marker_Lens")

# recessed, ribbed vents in the front edge of both headlight lids: cut the opening, then build the box and the ribs
QUAD = [(511.5, 942.1), (605, 943.2), (598.5, 948.8), (511.5, 948.8)]
N = 48


def mirror(v, g):
    return Vector((v.x * g, v.y, v.z))


trees.pop()
sides = []
for g in (1, -1):
    pts, nn = [], Vector()
    for k in range(4):
        a, b = QUAD[k], QUAD[(k + 1) % 4]
        for i in range(N):
            h = hit(mirror(eye, g), mirror(ray(a[0] + (b[0] - a[0]) * i / N, a[1] + (b[1] - a[1]) * i / N), g))
            pts.append(h[0])
            nn += h[1]
    sides.append((g, pts, nn.normalized()))
paint = next(o for o in meshes if "Paint_Geo" in o.name).data
bm = bmesh.new()
bm.from_mesh(paint)
for g, pts, n in sides:
    c = sum(pts, Vector()) / len(pts)
    e = mirror(eye, g)
    r = max((p - c).length for p in pts) + .012
    faces = [f for f in bm.faces if (f.calc_center_median() - c).length < r and abs((f.calc_center_median() - c).dot(n)) < .02]
    planes = []
    for k in range(4):
        a, b = pts[k * N], pts[(k + 1) % 4 * N]
        pn = (a - e).cross(b - e).normalized()
        if pn.dot(c - e) < 0:
            pn = -pn
        planes.append(pn)
        geom = list({v for f in faces for v in f.verts} | {q for f in faces for q in f.edges}) + faces
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-7, plane_co=a, plane_no=pn)
        faces = [q for q in res["geom"] if isinstance(q, bmesh.types.BMFace) and q.is_valid]
    kill = [f for f in faces if all((f.calc_center_median() - e).dot(pn) > 0 for pn in planes) and f.normal.dot(n) > .3]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
bm.to_mesh(paint)
bm.free()
for g, pts, n in sides:
    m = len(pts)
    side = "R" if g > 0 else "L"
    vents = [add("Vent_Recess_" + side, [p + n * .0002 for p in pts] + [p - n * .022 for p in pts],
                 [(i, (i + 1) % m, (i + 1) % m + m, i + m) for i in range(m)] + [tuple(range(m, 2 * m))], "Vent_Recess", True)]
    tl, tr, br, bl = [pts[k * N] for k in range(4)]
    vs, fs = [], []
    for i in range(1, 38):
        a, b = tl.lerp(tr, i / 38), bl.lerp(br, i / 38)
        x, e = (tr - tl).normalized() * .0011, (b - a).normalized() * .0015
        a, b, j = a - e, b + e, len(vs)
        for z in (.0015, .013):
            vs += [a - x - n * z, a + x - n * z, b + x - n * z, b - x - n * z]
        fs += [(j, j + 1, j + 2, j + 3)] + [(j + k, j + 4 + k, j + 4 + (k + 1) % 4, j + (k + 1) % 4) for k in range(4)]
    ribs = add("Vent_Ribs_" + side, vs, fs, "Vent_Rib", True)
    q = ribs.modifiers.new("b", "BEVEL")
    q.width, q.segments = .0004, 2
    for o in vents + [ribs]:
        for name in ("CAR", "CAR_NO_GLASS"):
            D.collections[name].objects.link(o)

# spare rims in the shop window
rim = next(q for q in meshes if q.name.split(".")[0] == "polySurface1").data
for e in [q for q in D.objects if q.name.startswith("DISPLAY_RIM_")]:
    o = D.objects.new("Display_Rim", rim)
    D.collections["NEON_ALLEY"].objects.link(o)
    o.matrix_world = e.matrix_world.copy()

D.orphans_purge()
bpy.context.view_layer.update()
print("CAR ADDED:", len(meshes), "parts,", len(details.objects), "details")
if len(args) > 1:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args[1]))
