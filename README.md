# Neon alley: Honda NSX night scene in Blender

![White NSX in a wet neon street at night](images/neon_alley.png)

A night street built and lit in Blender: wet asphalt, neon signs, a teal showroom and a camera set for one shot.
The download has the whole street, the lights, the camera and the car materials (pearl paint, glass, tyres, rims).

**The car itself is not included.** It is somebody else's model, so you download it from its author and one script puts it in place.

## Open it

You need [Blender](https://www.blender.org/download/) 5.3 or newer.

1. On GitHub choose **Code > Download ZIP** and unpack it.
2. Open `neon_alley_scene.blend`. Keep the `textures` folder next to it.
3. Press F12 (Numpad 0 shows the camera view).

## Add the car

1. Download [2020 Honda NSX (NA1) LB★WORKS](https://sketchfab.com/3d-models/2020-honda-nsx-na1-lbworks-49a04d3d1a8b4f419e3f305ac694c345) by **Ddiaz Design** from Sketchfab in the original FBX format (a free account is needed).
2. Unpack it, and also unpack `source/FINAL_MODEL_LB.zip` inside.
3. Run this in the folder of this project:

```bash
blender neon_alley_scene.blend --python scripts/add_car.py -- /path/to/folder-with-the-fbx
```

The script takes a few seconds and turns the downloaded car into the one in the picture:

- a smoother surface on the body, windows, lights, grilles and the two wheels in view
- new materials: pearl paint, glass, tyres, bronze rims with polished lips, black roof and trim, dark badge
- ribbed vents cut into both headlight lids, a side marker, bolts along the splitter, spare rims in the shop window
- the lamps that shine only on the car

The shape matches our car to about a tenth of a millimetre on nearly the whole surface and to a few millimetres at worst.

Save the result with **File > Save As**, or add a file name at the end of the command (for example `with_car.blend`) and it saves it for you.

To use a different car, put it where the empty `CAR_GOES_HERE` stands (it marks the size; the front faces -Y) and link its objects to the
collections `CAR` and `CAR_NO_GLASS`, otherwise the car lights will not reach it.

## Render from the command line

```bash
blender -b neon_alley_scene.blend --python scripts/render.py -- preview.png 25 128
```

The numbers are the size in percent (100 = 4359 x 5512 px) and the samples.

## Credits and licences

There is no single licence for everything here:

| What | Licence |
|---|---|
| Street, lights and materials in `neon_alley_scene.blend` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `scripts/` | MIT, see `scripts/LICENSE` |
| `textures/`, bins and utility box in the scene | [CC0](https://polyhaven.com/license), from [Poly Haven](https://polyhaven.com), list in `textures/SOURCES.md` |
| `images/neon_alley.png` and any render that shows the car | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) |

The car in the picture: "2020 Honda NSX (NA1) LB★WORKS" by Ddiaz Design, CC BY-NC-SA 4.0. Changes: new materials, smoother mesh, added details.

This is unofficial fan work. It is not connected to, sponsored or approved by Honda or Liberty Walk. Their names and logos belong to them.
The signs in the street (HELIX, NEXUS) are made up.
