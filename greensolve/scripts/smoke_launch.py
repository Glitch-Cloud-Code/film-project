import bpy

props = bpy.context.scene.filmkit
props.footage = r"X:\film-project\greensolve\data\demo\footage.mp4"
bpy.ops.filmkit.launch_corridorkey()
print("STATUS:", props.status)
print("KEYED:", props.keyed)