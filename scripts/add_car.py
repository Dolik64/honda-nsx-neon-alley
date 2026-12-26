"""Puts the car into neon_alley_scene.blend and dresses it in the materials that ship with the scene.

1. Download "2020 Honda NSX (NA1) LB WORKS" by Ddiaz Design from Sketchfab (link in the README) and unpack it,
   including the inner FINAL_MODEL_LB.zip.
2. Run, with the folder that holds FINAL_MODEL_LB.fbx:

   blender neon_alley_scene.blend --python scripts/add_car.py -- /path/to/unpacked/model

   Add a third argument, OUT.blend, to save the result there. Your copy then contains the model,
   so the model's licence (CC BY-NC-SA 4.0) applies to it. Please don't upload it.
"""
import bpy, sys, os, math
from mathutils import Matrix, Vector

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
P = "Honda_NSXLBWorks_1992_"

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


# ---------------------------------------------------------------- materials that need the model's own textures
def image(name, data=False):
    path = FILES.get(name + ".png")
    if not path:
        print("texture not found:", name)
        return None
    i = D.images.load(path, check_existing=not data)
    if data:
        i.colorspace_settings.name = "Non-Color"
    return i


def textured(name, diff, matmap=None, normal=None, alpha=False, rough=(.12, .95), rdef=.5, metal=0., emis=None, coat=0.):
    """game texture maps: red = metal, green = smoothness"""
    m = D.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = next(q for q in n if q.type == "BSDF_PRINCIPLED")

    def tex(t, data=False):
        q = n.new("ShaderNodeTexImage")
        q.image = image(t, data)
        return q
    d = tex(diff)
    l.new(d.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rdef, metal
    b.inputs["Coat Weight"].default_value = coat
    if matmap:
        s = n.new("ShaderNodeSeparateColor")
        l.new(tex(matmap, True).outputs[0], s.inputs[0])
        r = n.new("ShaderNodeMapRange")
        l.new(s.outputs[1], r.inputs[0])
        r.inputs[3].default_value, r.inputs[4].default_value = rough[1], rough[0]
        l.new(r.outputs[0], b.inputs["Roughness"])
        k = n.new("ShaderNodeMapRange")
        k.interpolation_type = "SMOOTHSTEP"
        l.new(s.outputs[0], k.inputs[0])
        k.inputs[1].default_value, k.inputs[2].default_value = .4, .65
        l.new(k.outputs[0], b.inputs["Metallic"])
    if normal:
        q = n.new("ShaderNodeNormalMap")
        l.new(tex(normal, True).outputs[0], q.inputs[1])
        l.new(q.outputs[0], b.inputs["Normal"])
    if alpha:
        l.new(d.outputs[1], b.inputs["Alpha"])
    if emis:
        l.new(tex(emis).outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 1.2
    return m


own = D.materials
MAP = [  # part of the original material name -> material used here
    ("PaintA", own["Paint_PearlWhite"]), ("1992Base_", own["Underbody"]), ("WindowA", own["Window_Glass"]), ("b4a5d32", own["Calliper"]),
    ("Carbon2M", textured("Carbon", "common_carbon05_black_diff", normal="common_carbon05_norm", rdef=.35, coat=1.)),
    ("1992Coloured", textured("Trim_Coloured", "Global_Texture_Coloured_Diffuse_P", "Global_Texture_Coloured_Material", rough=(.2, .85))),
    ("EngineA", textured("Engine", "EngineA_DiffuseAOSO", P + "EngineA_MaterialOpacity", P + "EngineA_Normal", True)),
    ("BadgeA_", textured("Badges", "BadgeA_DiffuseAOSO", P + "BadgeA_MaterialOpacity", P + "BadgeA_Normal", True, rough=(.08, .6))),
    ("1992InteriorA", textured("Interior", "InteriorA_DiffuseAOSO", P + "InteriorA_MaterialOpacity", P + "InteriorA_Normal", True, rough=(.25, .95))),
    ("InteriorTilling", textured("Interior_Fabric", P + "InteriorTillingA_DiffuseAOSO", P + "InteriorTillingA_Material", P + "InteriorTillingA_Normal", rough=(.4, .95))),
    ("TexturedA", textured("Textured", P + "TexturedA_Diffuse", rdef=.6)),
    ("ManufacturerPlate", textured("Licence_Plate", P + "ManufacturerPlateA_Diffuse", rdef=.35)),
    ("SpecularTint", textured("Exhaust_Titanium", P + "SpecularTintA_SpecularTint", rdef=.16, metal=1.)),
    ("LightA", textured("Lamp_Inner", P + "LightA_Diffuse", P + "LightA_Material", rough=(.08, .5), emis=P + "LightA_Emissive", coat=.5)),
    ("8781de3", textured("Calliper_Badge", "CalliperBadgeA_Diffuse", rdef=.3)),
    ("a9741ee", textured("Wheel_Hardware", P + "Wheel1B_DiffuseAOSO", P + "Wheel1B_Material", P + "Wheel1A_Normal", rough=(.12, .9))),
]
# dark chrome badge instead of the red one
nt = D.materials["Badges"].node_tree
b = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED")
h = nt.nodes.new("ShaderNodeHueSaturation")
h.inputs["Saturation"].default_value, h.inputs["Value"].default_value = 0., .6
nt.links.new(b.inputs["Base Color"].links[0].from_socket, h.inputs["Color"])
nt.links.new(h.outputs[0], b.inputs["Base Color"])
for i in range(1, 8):
    MAP.append((f"Grille{i}A", textured(f"Grille{i}", "Grille4A_DiffuseAOSO" if i == 4 else P + f"Grille{i}A_DiffuseAOSO",
                                        P + (f"Grille{i}A_MaterialOpacity" if i in (4, 5) else f"Grille{i}A_Material"), P + f"Grille{i}A_Normal", True, rough=(.2, .9))))
for o in meshes:
    for slot in o.material_slots:
        old = slot.material
        if not old:
            continue
        if "WindowInside" in o.name:
            slot.material = own["Window_Inner"]
            continue
        base = old.name.split(".")[0]
        if base in ("red_glass", "red_glass_2", "red_glass_3", "light_glass"):
            slot.material = own[base]
            continue
        for key, m in MAP:
            if key in old.name:
                slot.material = m
                break
        else:
            print("no material for", old.name)

# ---------------------------------------------------------------- wheels: one mesh, split into tyre, disc, spokes and lip
for name in ("polySurface1", "polySurface188", "polySurface375", "polySurface563"):
    o = next(q for q in meshes if q.name.split(".")[0] == name)
    me = o.data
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
for m in list(D.materials):
    if m.users == 0:
        D.materials.remove(m)
bpy.context.view_layer.update()
print("CAR ADDED:", len(meshes), "parts")
if len(args) > 1:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args[1]))
