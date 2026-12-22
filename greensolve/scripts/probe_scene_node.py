import bpy
scene = bpy.context.scene
scene.use_nodes = True
print("NODE ATTRS:", [a for a in dir(scene) if "node" in a.lower()])
print("HAS node_tree:", hasattr(scene, "node_tree"))
