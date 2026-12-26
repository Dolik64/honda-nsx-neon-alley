"""Renders the scene from the command line.

blender -b SCENE.blend --python scripts/render.py -- OUT.png [PERCENT] [SAMPLES]

PERCENT is the size, 100 = 4359 x 5512 px. 25 percent and 128 samples make a quick preview.
"""
import bpy, os, sys

a = sys.argv[sys.argv.index("--") + 1:]
s = bpy.data.scenes["Night_Street"]
bpy.context.window.scene = s
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
    try:
        prefs.compute_device_type = kind
    except TypeError:
        continue
    prefs.get_devices()
    if any(d.type == kind for d in prefs.devices):
        for d in prefs.devices:
            d.use = d.type == kind
        s.cycles.device = "GPU"
        break
else:
    s.cycles.device = "CPU"
s.render.resolution_percentage = int(a[1]) if len(a) > 1 else 25
s.cycles.samples = int(a[2]) if len(a) > 2 else 128
s.cycles.adaptive_threshold = .015 if s.cycles.samples > 200 else .06
s.render.image_settings.file_format = "PNG"
s.render.filepath = os.path.abspath(a[0])
bpy.ops.render.render(write_still=True)
