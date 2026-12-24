"""Render close-up views of every building for inspection.

Writes PNGs to world/village/renders/views/.

Run headless:
  blender.exe --background --python render_views.py
"""

import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "village", "renders", "views")


def aim(cam, target):
    from mathutils import Vector
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "village", "village.blend"))
    scene = bpy.context.scene
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 700
    scene.render.image_settings.file_format = "PNG"
    os.makedirs(OUT, exist_ok=True)

    # (name, location, target, lens)
    views = [
        # Tavern, four sides from outside, eye level and raised.
        ("tavern_s", (0, -10, 3.0), (0, -3, 2.5), 35),
        ("tavern_e", (10, 0, 3.0), (4, 0, 2.5), 35),
        ("tavern_w", (-10, 0, 3.0), (-4, 0, 2.5), 35),
        ("tavern_n", (0, 10, 3.0), (0, 3, 2.5), 35),
        ("tavern_top", (6, -8, 12), (0, 0, 3), 35),
        # Cottages, raised so the roof does not block the walls.
        ("cottage_a_se", (14, -1, 6), (9, 5.5, 1.5), 35),
        ("cottage_a_nw", (4, 11, 6), (9, 5.5, 1.5), 35),
        ("cottage_b_sw", (-14, -1, 6), (-9, 6.25, 1.5), 35),
        ("cottage_b_ne", (-4, 12, 6), (-9, 6.25, 1.5), 35),
        # Smithy.
        ("smithy_s", (-1, -8, 3.5), (-6.5, -4.5, 1.5), 35),
        ("smithy_e", (2, -4.5, 3.5), (-6.5, -4.5, 1.5), 35),
        # Yard and props, ground level.
        ("yard_stall", (-3, -7, 1.6), (-6.5, -4.5, 1.0), 35),
        ("yard_east", (4, -6, 1.6), (5.5, -1.0, 0.8), 35),
        ("yard_carts", (3, -5, 1.4), (1.2, -4.2, 0.4), 35),
        # High overview.
        ("overview", (0, -14, 14), (0, 2, 0), 40),
    ]

    for name, loc, target, lens in views:
        cam_data = bpy.data.cameras.new(name)
        cam_data.lens = lens
        cam = bpy.data.objects.new(name, cam_data)
        cam.location = loc
        scene.collection.objects.link(cam)
        aim(cam, target)
        scene.camera = cam
        scene.render.filepath = os.path.join(OUT, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered {name}")


if __name__ == "__main__":
    main()