"""Runs INSIDE Blender: execute a prop script, export FBX and render a preview.

blender --background --factory-startup --python-exit-code 1 --python blender_prop.py -- SCRIPT FBX PNG
"""
import math
import sys

import bpy
from mathutils import Vector

script, fbx, png = sys.argv[sys.argv.index("--") + 1:][:3]



def overlapping(objects, depsgraph, gap=0.0005, depth=0.001) -> dict:
    """Pairs of parts with faces that look the same way, lie in one plane and cover each other: they
    flicker in a game engine. Faces that only touch back to back are not counted."""
    groups = {}
    for o in objects:
        mesh = o.evaluated_get(depsgraph).to_mesh()
        mesh.calc_loop_triangles()
        for t in mesh.loop_triangles:
            a, b, c = (o.matrix_world @ mesh.vertices[i].co for i in t.vertices)
            n = (b - a).cross(c - a)
            if n.length < 1e-10:
                continue
            n.normalize()
            drop = max(range(3), key=lambda i: abs(n[i]))
            flat = [tuple(p[i] for i in range(3) if i != drop) for p in (a, b, c)]
            groups.setdefault(tuple(round(v, 3) for v in n), []).append((n.dot(a), flat, o.name))

    def covers(first, second) -> bool:
        for triangle in (first, second):
            for i in range(3):
                (x0, y0), (x1, y1) = triangle[i], triangle[(i + 1) % 3]
                length = math.hypot(x1 - x0, y1 - y0) or 1.0
                ax, ay = (y0 - y1) / length, (x1 - x0) / length
                one, two = [ax * x + ay * y for x, y in first], [ax * x + ay * y for x, y in second]
                if min(max(one), max(two)) - max(min(one), min(two)) <= depth:
                    return False                # an axis keeps them apart
        return True

    found, budget = {}, 300_000
    for faces in groups.values():
        faces.sort(key=lambda f: f[0])
        for i, (d, flat, name) in enumerate(faces):
            for d2, flat2, name2 in faces[i + 1:]:
                if d2 - d > gap or budget <= 0:
                    break
                budget -= 1
                if covers(flat, flat2):
                    pair = tuple(sorted((name, name2)))
                    found[pair] = found.get(pair, 0) + 1
    return found


bpy.ops.wm.read_factory_settings(use_empty=True)
with open(script, encoding="utf-8") as handle:
    code = compile(handle.read(), script, "exec")
exec(code, {"__name__": "__main__", "__file__": script})

bpy.context.view_layer.update()
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and "collider" not in o.name.lower()]
if not meshes:
    print("ERROR: the script created no mesh objects")
    sys.exit(1)

corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
low = Vector([min(c[i] for c in corners) for i in range(3)])
high = Vector([max(c[i] for c in corners) for i in range(3)])
size, centre = high - low, (high + low) / 2
tris = 0
graph = bpy.context.evaluated_depsgraph_get()
for o in meshes:
    mesh = o.evaluated_get(graph).to_mesh()
    mesh.calc_loop_triangles()
    tris += len(mesh.loop_triangles)

bpy.ops.export_scene.fbx(filepath=fbx, use_selection=False, object_types={"MESH", "EMPTY"},
                         apply_unit_scale=True, bake_space_transform=True, axis_forward="-Z", axis_up="Y",
                         use_mesh_modifiers=True, path_mode="COPY", embed_textures=True)

# collision shapes are in the FBX; in the picture and the 3D view they would hide the whole model
for o in [o for o in bpy.context.scene.objects if o.type == "MESH" and "collider" in o.name.lower()]:
    bpy.data.objects.remove(o)
bpy.context.view_layer.update()
graph = bpy.context.evaluated_depsgraph_get()

# a plain copy of the geometry next to the preview picture, for the 3D view in Grafit
obj = png.rsplit(".", 1)[0] + ".obj"
try:
    bpy.ops.wm.obj_export(filepath=obj, export_materials=True, export_triangulated_mesh=True)
except AttributeError:                      # Blender older than 3.3
    bpy.ops.export_scene.obj(filepath=obj, use_materials=True, use_triangles=True)

# preview: camera and light are added after the export so they never end up in the FBX
scene = bpy.context.scene
radius = max(size.length / 2, 0.05)
cam_data = bpy.data.cameras.new("GrafitCam")
cam_data.lens = 60
cam_data.clip_start = radius / 100
cam = bpy.data.objects.new("GrafitCam", cam_data)
scene.collection.objects.link(cam)
direction = Vector((1.0, -1.3, 0.8)).normalized()
cam.location = centre + direction * (radius / math.tan(cam_data.angle / 2) * 1.25)
cam.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
scene.camera = cam
sun_data = bpy.data.lights.new("GrafitSun", "SUN")
sun_data.energy = 3.0
sun = bpy.data.objects.new("GrafitSun", sun_data)
sun.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
scene.collection.objects.link(sun)
world = bpy.data.worlds.new("GrafitWorld")
world.use_nodes = True
background = world.node_tree.nodes["Background"]
background.inputs[0].default_value = (0.05, 0.05, 0.06, 1)
background.inputs[1].default_value = 4.0
scene.world = world
scene.render.engine = "CYCLES"        # CPU: works headless and does not take VRAM from the model
scene.cycles.device = "CPU"
scene.cycles.samples = 16
scene.cycles.use_denoising = False
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.filepath = png
scene.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True)

for (first, second), count in sorted(overlapping(meshes, graph).items(), key=lambda t: -t[1])[:6]:
    print("GRAFIT_FIX: faces of '%s' and '%s' lie in the same plane and cover each other (%d places). Make one "
          "stick out by at least 2 mm, or remove the hidden part." % (first, second, count))
print("GRAFIT_OK objects=%d triangles=%d size=%.2fx%.2fx%.2f m bottom=%.2f"
      % (len(meshes), tris, size.x, size.y, size.z, low.z))
