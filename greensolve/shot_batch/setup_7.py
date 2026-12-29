# frames 281-381: he bends down and the path covered his legs. His picture comes closer to the camera; it looks the same size
from mathutils import Vector
card = bpy.data.objects["FK_Actor"]
for frame, size in ((255, 1), (290, .7), (372, .7), (400, 1)):
    card.delta_scale = Vector((size,) * 3)
    card.keyframe_insert("delta_scale", frame=frame)
