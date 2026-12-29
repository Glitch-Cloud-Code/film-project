"""Runs in Blender for test_filmkit_cubes.py. Uses the operators behind the
buttons of the panel, in a new empty file."""

import copy
import glob
import json
import os
import shutil
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "blender_addon"))
import filmkit  # noqa: E402
from filmkit import cube_math as cm, cubes, shot  # noqa: E402

clip = sys.argv[-1]
with open(os.path.join(clip, "truth.json")) as fh:
    data = json.load(fh)
TRUE = {k: [(np.array(R), np.array(T)) for R, T in v]
        for k, v in data["true"].items()}
AWAY = data["away"]
N = len(TRUE["white"])
filmkit.register()
run = bpy.ops.filmkit
DONE = {"FINISHED"}


def scene():
    return bpy.context.scene


def track(name):
    saved = cubes.load(scene())
    return copy.deepcopy(next(c["track"] for c in saved["cubes"]
                              if c["name"] == name))


def errors(name, frames):
    t = track(name)
    return np.array([cm.distance(cm.pose_of(t[i]), TRUE[name][i])
                     for i in frames])


def near(name, frames, mm=4.0, deg=2.5):
    e = errors(name, frames)
    assert (e[:, 0] < mm).all() and (e[:, 1] < deg).all(), (name, e)


def say(text):
    print("CHECKED", text, flush=True)


def correct(frame, name, noise):
    """Drag the four corners as a person would, a little off."""
    scene().frame_set(frame + 1)
    assert run.cube_correct() == DONE
    d, view = cubes.draft, cubes.view_of(cubes.load(scene()))
    have = d["quad"]
    pose = TRUE[name][frame]
    # the side of the true cube that lies nearest to the held one
    side = min(cm.visible_sides(pose, 0.1), key=lambda s: np.linalg.norm(
        view.quad(pose, s).mean(0) - have.mean(0)))
    quad = view.quad(pose, side)
    quad = min((np.roll(quad, k, 0) for k in range(4)), key=lambda q:
               np.linalg.norm(q - q.mean(0) - have + have.mean(0)))
    quad = quad + np.random.default_rng(3).uniform(-noise, noise, (4, 2))
    for k, (x, y) in enumerate(quad):
        assert run.cube_drag(handle=k, x=(x + 0.5) / view.w,
                             y=(y + 0.5) / view.h) == DONE
    return side


for thing in list(bpy.data.objects):        # File > New, A, X
    bpy.data.objects.remove(thing)

# ---- set up like the user, but with the pictures as the result of step 1
props, panel = scene().filmkit_shot, scene().filmkit_cubes
props.footage = os.path.join(clip, "clip_0001.png")
props.lens = data["f"] / 1920 * 36
for k, path in enumerate(sorted(glob.glob(os.path.join(clip, "clip_*.png")))):
    shutil.copyfile(path, shot.frame_file(props, "plate", k + 1))
assert run.cube_step(step="follow") == {"CANCELLED"}
assert "add a cube" in props.status
run.cube_add(name="white", look="WHITE")
run.cube_add(name="green", look="COLOUR")

# ---- follow
assert run.cube_step(step="follow_all") == DONE, props.status
near("white", range(N))
near("green", [i for i in range(N) if i not in AWAY])
panel.active = 1
rows = [(r.first, r.last, r.why) for r in panel.doubts]
assert any(a <= AWAY[0] + 1 and b >= AWAY[-1] + 1 for a, b, _ in rows), rows
run.cube_jump(frame=1)
assert run.cube_jump(step=1) == DONE
assert AWAY[0] + 1 <= scene().frame_current <= AWAY[-1] + 1
say("follow two cubes, list of doubtful frames, jump")

# ---- a bad stretch, corrected in one frame and redone around it
panel.active = 0
saved = cubes.load(scene())
for i in range(5, 10):
    e = saved["cubes"][0]["track"][i]
    e["T"][0] += 45
    e["q"] = 0.4
cubes.save(scene(), saved)
before = track("white")
assert len(panel.doubts) and panel.doubts[0].first <= 7
correct(7, "white", 1.5)
if cubes.draft["other"] is not None:
    first = cubes.draft["pose"]
    run.cube_tilt()
    assert cm.distance(first, cubes.draft["pose"])[1] > 2
    run.cube_tilt()
    assert cm.distance(first, cubes.draft["pose"])[1] < 0.1
    cubes.draft["picked"] = False
assert run.cube_keep() == DONE
assert "onto the print" in props.status, props.status
hand = track("white")[7]
assert hand["kind"] == "hand"
assert run.cube_step(step="redo") == DONE, props.status
after = track("white")
near("white", range(N))
assert after[7] == hand
same = [i for i in range(N) if after[i] == before[i]]
assert set(range(0, 2)) | set(range(14, N)) <= set(same), same
say("correct a frame, both tilts, redo only around it")

# ---- fixed frames survive a new run over the whole clip
assert run.cube_step(step="follow") == DONE
assert track("white")[7] == hand
say("a corrected frame stays when the clip is followed again")

# ---- without the snap: exactly as drawn
panel.snap = False
side = correct(20, "white", 1.0)
view = cubes.view_of(cubes.load(scene()))
drawn = view.quad(cubes.draft["pose"], cubes.draft["side"])
assert run.cube_keep() == DONE
got = cm.pose_of(track("white")[20])
off = min(np.abs(view.project(got, cm.side_points(s))[
    [(j + k) % 4 for j in range(4)]] - drawn).max()
    for s in cm.SIDES for k in range(4))
assert off < 0.1, off
panel.snap = True
assert run.cube_undo() == DONE
assert track("white")[20]["kind"] == "auto"
say("keep without snap, undo")

# ---- bridge and hidden range
before = track("white")
panel.first, panel.last = 11, 14
assert run.cube_range(action="BRIDGE") == DONE
after = track("white")
assert [i for i in range(N) if after[i] != before[i]] == [10, 11, 12, 13]
assert all(after[i]["kind"] == "bridge" for i in range(10, 14))
near("white", range(10, 14), 6, 3)
panel.active = 1
panel.first, panel.last = AWAY[0] + 1, AWAY[-1] + 1
assert run.cube_range(action="HIDDEN") == DONE
assert all(track("green")[i] == dict(kind="hidden") for i in AWAY)
assert not any(r.why.startswith("no result") for r in panel.doubts)
assert run.cube_step(step="follow") == DONE
assert all(track("green")[i] == dict(kind="hidden") for i in AWAY)
near("green", [i for i in range(N) if i not in AWAY])
say("bridge, hidden range")

# ---- the empties lie on the cubes in the picture
assert run.cube_empties() == DONE, props.status
bpy.ops.mesh.primitive_cube_add(size=0.05, location=(3, 3, 3))
box = bpy.context.object
assert run.cube_attach() == DONE, props.status


def check_empties():
    from bpy_extras.object_utils import world_to_camera_view
    s = scene()
    for name in TRUE:
        empty = bpy.data.objects["FK_Cube_" + name]
        kinds = track(name)
        for i in (0, 9, AWAY[1], N - 1):
            s.frame_set(i + 1)
            seen = empty.matrix_world.to_scale().x
            if kinds[i]["kind"] == "hidden":
                assert seen < 1e-6
                continue
            assert abs(seen - 1) < 1e-4
            u, v, depth = world_to_camera_view(
                s, s.camera, empty.matrix_world.translation)
            pose = cm.pose_of(kinds[i])
            view = cubes.view_of(cubes.load(s))
            want = view.project(pose, np.zeros((1, 3)))[0] + 0.5
            assert np.abs(np.array([u * view.w, (1 - v) * view.h])
                          - want).max() < 0.2
            assert abs(depth * 1000 - pose[1][2]) < 0.1, depth
            # the top of the cube is +Z of the empty
            up = empty.matrix_world.to_3x3() @ cubes.Matrix.Identity(3).col[2]
            top = s.camera.matrix_world.to_3x3() @ cubes.Matrix(
                np.diag([1.0, -1, -1]).tolist()).to_3x3() @ (
                    cubes.Matrix(pose[0].tolist())
                    @ cubes.Matrix.Identity(3).col[1])
            assert (up - top).length < 1e-3


check_empties()
scene().frame_set(AWAY[1] + 1)
assert box.matrix_world.to_scale().x < 1e-6
assert box.parent.name == "FK_Cube_green"
say("empties, a parented object, hidden while the cube is away")

# ---- the camera of the finished shot with another lens and a bent picture
bent = dict(f_px=1100.0, k=[-0.05, 0.02, 0.0], width=1920, height=1080)
pose = cm.pose_of(track("white")[3])
flat = cubes._in_shot(cubes.load(scene()), bent, pose)
seen = (flat[0] @ cm.CORNERS.T).T + flat[1]
xy = seen[:, :2] / seen[:, 2:]
r2 = (xy ** 2).sum(1, keepdims=True)
xy = xy * (1 + r2 * (bent["k"][0] + r2 * bent["k"][1])) * bent["f_px"]
want = cubes.view_of(cubes.load(scene())).corners(pose) - [959.5, 539.5]
assert np.abs(xy - want).max() < 1.5, np.abs(xy - want).max()
say("the empty also fits a camera with lens distortion")

# ---- save, close, open
both = {name: track(name) for name in TRUE}
rows = [(r.first, r.last, r.why) for r in panel.doubts]
path, work = os.path.join(clip, "test.blend"), props.work
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.read_homefile(use_empty=True)
cubes._cache.clear()
bpy.ops.wm.open_mainfile(filepath=path)
props, panel = scene().filmkit_shot, scene().filmkit_cubes
assert [(i.name, i.look) for i in panel.items] == [
    ("white", "WHITE"), ("green", "COLOUR")]
assert {name: track(name) for name in TRUE} == both
assert [(r.first, r.last, r.why) for r in panel.doubts] == rows
check_empties()
# a new file that only knows the shot folder finds the cubes too
bpy.ops.wm.read_homefile(use_empty=True)
scene().filmkit_shot.work = work
assert [i.name for i in scene().filmkit_cubes.items] == ["white", "green"]
say("save and reload")

filmkit.unregister()
filmkit.register()
print("ALL CHECKS DONE")
