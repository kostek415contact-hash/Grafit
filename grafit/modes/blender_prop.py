"""Runs INSIDE Blender: execute a prop script, export FBX and render a preview.

blender --background --factory-startup --python-exit-code 1 --python blender_prop.py -- SCRIPT FBX PNG
"""
import math
import sys

import bpy
from mathutils import Vector

script, fbx, png = sys.argv[sys.argv.index("--") + 1:][:3]

bpy.ops.wm.read_factory_settings(use_empty=True)
with open(script, encoding="utf-8") as handle:
    code = compile(handle.read(), script, "exec")
exec(code, {"__name__": "__main__", "__file__": script})

bpy.context.view_layer.update()
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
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

print("GRAFIT_OK objects=%d triangles=%d size=%.2fx%.2fx%.2f m bottom=%.2f"
      % (len(meshes), tris, size.x, size.y, size.z, low.z))
