"""Compare the saved scene camera to the csv poses at the check frames.

Opens test_footage_scene.blend headless, evaluates the camera at frames
1, 45 and 75, and prints the position and forward vector against the
csv rows (scene frame N+1 uses csv row N).
"""

import csv
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

DATA = paths.run_dir("test_footage")
SCENE = os.path.join(DATA, "test_footage_scene.blend")
CSV = os.path.join(DATA, "test_camera.csv")


def rodrigues(rvec):
    r = float(np.linalg.norm(rvec))
    if r < 1e-12:
        return np.eye(3)
    k = np.array(rvec) / r
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(r) * K + (1 - np.cos(r)) * (K @ K)


def blender_matrix(rvec, centre_m):
    R = rodrigues(rvec)
    right = R.T[:, 0]
    down = R.T[:, 1]
    forward = R.T[:, 2]
    return Matrix((
        (right[0], -down[0], -forward[0], centre_m[0]),
        (right[1], -down[1], -forward[1], centre_m[1]),
        (right[2], -down[2], -forward[2], centre_m[2]),
        (0.0, 0.0, 0.0, 1.0),
    ))


poses = {}
with open(CSV, newline="") as fh:
    for row in csv.DictReader(fh):
        if row["ok"] != "True":
            continue
        rvec = np.array([float(row["rvec_x"]), float(row["rvec_y"]),
                         float(row["rvec_z"])])
        centre = np.array([float(row["cx_mm"]), float(row["cy_mm"]),
                           float(row["cz_mm"])]) / 1000.0
        poses[int(row["frame"]) + 1] = (rvec, centre)

bpy.ops.wm.open_mainfile(filepath=SCENE)
scene = bpy.context.scene
cam = scene.camera
print("scene camera:", cam.name if cam else None)
print("cameras in file:", [o.name for o in bpy.data.objects
                           if o.type == "CAMERA"])

for frame in (1, 45, 75):
    scene.frame_set(frame)
    mw = cam.matrix_world
    loc = mw.translation
    fwd = -(mw.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
    rvec, centre = poses[frame]
    want = blender_matrix(rvec, centre)
    wl = want.translation
    wfwd = -(want.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
    pos_err = (loc - wl).length
    ang = np.degrees(np.arccos(np.clip(fwd.dot(wfwd), -1.0, 1.0)))
    print(f"frame {frame}: csv row {frame - 1} "
          f"pos err {pos_err * 1000.0:.1f} mm, "
          f"forward err {ang:.3f} deg, "
          f"scene fwd ({fwd.x:.3f} {fwd.y:.3f} {fwd.z:.3f}) "
          f"want fwd ({wfwd.x:.3f} {wfwd.y:.3f} {wfwd.z:.3f})")

print("done")