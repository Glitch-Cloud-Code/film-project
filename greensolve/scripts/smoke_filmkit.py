import bpy

props = bpy.context.scene.filmkit
props.footage = r"X:\film-project\greensolve\data\demo\footage.mp4"
bpy.ops.filmkit.import_footage()
print("OBJ", sorted(o.name for o in bpy.data.objects))
props.keyed = r"X:\film-project\greensolve\data\demo\final_015.png"
bpy.ops.filmkit.add_keyed()
print("OBJ2", sorted(o.name for o in bpy.data.objects))
bpy.ops.filmkit.launch_corridorkey()
print("STATUS", props.status)