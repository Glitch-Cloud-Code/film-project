import addon_utils
import bpy

addon_utils.enable("filmkit", default_set=True)
bpy.ops.wm.save_userpref()
print("PANEL", hasattr(bpy.types, "VIEW3D_PT_filmkit"))