"""Runs INSIDE Blender: turn an FBX into an OBJ for Grafit's 3D view.

blender --background --factory-startup --python-exit-code 1 --python blender_obj.py -- FBX OBJ
"""
import sys

import bpy

fbx, obj = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
try:
    bpy.ops.wm.obj_export(filepath=obj, export_materials=True, export_triangulated_mesh=True)
except AttributeError:                      # Blender older than 3.3
    bpy.ops.export_scene.obj(filepath=obj, use_materials=True, use_triangles=True)
print("GRAFIT_OK converted")
