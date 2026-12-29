# he sank into the bed: actor, fingers and cube come closer to the camera together, so the picture stays the same
from mathutils import Matrix, Vector
SIZE = .82
for ob in scene.objects:
    if ob.library is None and ob.name.startswith("FK_Actor"):
        ob.delta_scale = Vector((SIZE,) * 3)
    elif ob.library is None and ob.name.startswith("FK_Cube") and ob.parent == scene.camera:
        ob.matrix_parent_inverse = Matrix.Scale(SIZE, 4) @ ob.matrix_parent_inverse
        print("CUBE", ob.name)
