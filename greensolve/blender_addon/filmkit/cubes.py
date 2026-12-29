"""Film Kit: follow printed tag cubes and correct the result by hand.

The truth is cubes.json in the shot folder: one track per cube, one entry per
frame (see cube_math.py). The picture work needs OpenCV, which Blender does
not have, so cube_follow.py runs in a normal Python beside Blender.
"""

import glob
import json
import os
import queue
import shutil
import subprocess
import threading
import time

import blf
import bpy
import gpu
import numpy as np
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty,
                       FloatProperty, IntProperty, PointerProperty,
                       StringProperty)
from bpy.types import Operator, Panel, PropertyGroup, UIList
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix

from . import cube_math as cm

FOOTAGE, EMPTY, STAND = "FK_Footage", "FK_Cube_", "FK_Cube_Camera"
UNDO_STEPS = 20
COLOURS = [(0.2, 0.9, 1.0), (0.4, 1.0, 0.3), (1.0, 0.75, 0.2),
           (0.8, 0.5, 1.0)]
RED, WHITE = (1.0, 0.25, 0.2), (1.0, 1.0, 1.0)
KINDS = dict(auto="followed", hand="fixed by you", bridge="bridged",
             hidden="not visible")


def _shot():
    from . import shot
    return shot


# ---------------------------------------------------------------- store

_cache = {}         # path: (time, data)
_filling = False    # the panel is being filled, not changed by the user
draft = None        # the outline that the user is moving now


def _path(scene):
    work = scene.filmkit_shot.work
    return os.path.join(bpy.path.abspath(work), "cubes.json") if work else ""


def load(scene):
    """The saved tracks of this shot, or None."""
    path = _path(scene)
    if not path or not os.path.isfile(path):
        return None
    stamp = os.stat(path).st_mtime_ns
    if path not in _cache or _cache[path][0] != stamp:
        with open(path, encoding="utf-8") as fh:
            _cache[path] = (stamp, json.load(fh))
    return _cache[path][1]


def _undo_files(scene):
    where = os.path.join(os.path.dirname(_path(scene)), "cube", "undo")
    return where, sorted(glob.glob(os.path.join(where, "*.json")))


def save(scene, data, remember=True):
    """Write cubes.json. The version before it can be taken back."""
    path = _path(scene)
    if remember and os.path.isfile(path):
        where, old = _undo_files(scene)
        os.makedirs(where, exist_ok=True)
        number = int(os.path.basename(old[-1])[:-5]) + 1 if old else 1
        shutil.copyfile(path, os.path.join(where, f"{number:06d}.json"))
        for extra in old[:max(0, len(old) + 1 - UNDO_STEPS)]:
            os.remove(extra)
    with open(path + ".new", "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(path + ".new", path)
    _cache.pop(path, None)
    refresh(scene)
    place(scene)


def track_of(data, uid):
    for cube in data["cubes"] if data else ():
        if cube["uid"] == uid:
            return cube
    return None


def active_item(scene):
    p = scene.filmkit_cubes
    return p.items[p.active] if 0 <= p.active < len(p.items) else None


def active(scene):
    """(data, saved cube) of the chosen cube; stops with a plain message."""
    item, data = active_item(scene), load(scene)
    if item is None:
        raise _shot().StepError("add a cube first")
    cube = track_of(data, item.uid)
    if cube is None:
        raise _shot().StepError("follow the cube first")
    return data, cube


def refresh(scene):
    """Bring the panel in line with cubes.json."""
    global _filling
    p, data = scene.filmkit_cubes, load(scene)
    if data:
        saved = [(c["uid"], c["name"], c["look"]) for c in data["cubes"]]
        if [(i.uid, i.name, i.look) for i in p.items
                if track_of(data, i.uid)] != saved:
            keep = p.active
            extra = [(i.uid, i.name, i.look) for i in p.items
                     if not track_of(data, i.uid)] if p.shot == _path(
                         scene) else []
            p.items.clear()
            _filling = True
            for uid, name, look in saved + extra:
                item = p.items.add()
                item.uid, item.name, item.look = uid, name, look
            _filling = False
            p.active = min(max(keep, 0), len(p.items) - 1)
    elif p.shot and p.shot != _path(scene):
        p.items.clear()
    p.shot = _path(scene)
    fill_doubts(scene)


def fill_doubts(scene):
    """The list of doubtful frames; neighbours with one reason are one row."""
    rows = scene.filmkit_cubes.doubts
    rows.clear()
    item = active_item(scene)
    cube = track_of(load(scene), item.uid) if item else None
    if cube is None:
        return
    track, last = cube["track"], None
    for i, why in cm.doubts(track):
        kind = why.split(" ")[0]
        score = track[i]["q"] if track[i] else 0
        if last and last["kind"] == kind and last["last"] == i:
            last["last"] = i + 1
            if score < last["score"]:
                last.update(score=score, worst=i + 1, why=why)
        else:
            last = dict(kind=kind, first=i + 1, last=i + 1, worst=i + 1,
                        score=score, why=why)
            row = rows.add()
        row.first, row.last, row.worst = (last["first"], last["last"],
                                          last["worst"])
        row.why = last["why"]


# ---------------------------------------------------------------- helper

_python = {}


def _works(python):
    if python not in _python:
        try:
            _python[python] = subprocess.run(
                [python, "-c", "import cv2, numpy; cv2.aruco.ArucoDetector"],
                capture_output=True, timeout=60, env=_environment(),
                creationflags=_quiet()).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            _python[python] = False
    return _python[python]


def _environment():
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME")}
    # one thread per process: small arrays are far slower with more
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        env[key] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _quiet():
    """No black window, and other programs go first."""
    if os.name != "nt":
        return 0
    return (subprocess.CREATE_NO_WINDOW
            | subprocess.BELOW_NORMAL_PRIORITY_CLASS)


def find_python(scene):
    """A Python with OpenCV and numpy, outside Blender."""
    chosen = bpy.path.abspath(scene.filmkit_cubes.python)
    if chosen:
        if _works(chosen):
            return chosen
        raise _shot().StepError("the chosen Python has no OpenCV")
    local = os.environ.get("LOCALAPPDATA", "")
    found = [shutil.which("python"), shutil.which("python3")]
    for where in ("C:\\", os.path.join(local, "Programs", "Python"),
                  os.environ.get("ProgramFiles", "C:\\Program Files")):
        found += sorted(glob.glob(os.path.join(where, "Python3*",
                                               "python.exe")), reverse=True)
    for python in found:
        if python and "WindowsApps" not in python and _works(python):
            return python
    raise _shot().StepError(
        "no Python with OpenCV found. Choose one at Python below, or see "
        "FILMKIT.md, Cubes in the hands")


def _cube_folder(scene, *names):
    path = os.path.join(os.path.dirname(_path(scene)), "cube", *names)
    os.makedirs(path, exist_ok=True)
    return path


def helper(scene, **job):
    """Run cube_follow.py. Yields (fraction, text), returns its answer."""
    where = _cube_folder(scene)
    name = f"job_{job['task']}.json"
    answer = os.path.join(where, "answer_" + name)
    job.update(folder=where, cubes=_path(scene), answer=answer)
    if os.path.isfile(answer):
        os.remove(answer)
    with open(os.path.join(where, name), "w", encoding="utf-8") as fh:
        json.dump(job, fh)
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "cube_follow.py")
    process = subprocess.Popen(
        [find_python(scene), script, os.path.join(where, name)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", env=_environment(),
        creationflags=_quiet())
    lines, other = queue.Queue(), []

    def listen():
        for line in process.stdout:
            lines.put(line)

    ear = threading.Thread(target=listen, daemon=True)
    ear.start()
    try:
        at = (0.0, "starting the tracker")
        yield at
        while process.poll() is None or ear.is_alive() or not lines.empty():
            try:
                while True:
                    line = lines.get_nowait()
                    if line.startswith("P "):
                        _, k, text = line.rstrip().split(" ", 2)
                        at = (float(k), text)
                    else:
                        other.append(line)
            except queue.Empty:
                pass
            yield at
            time.sleep(0.02)
    finally:
        if process.poll() is None:      # stopped with Esc
            process.kill()
        process.wait()
    if process.returncode or not os.path.isfile(answer):
        print("".join(other), flush=True)
        raise _shot().StepError("the tracker failed, see the system console")
    with open(answer, encoding="utf-8") as fh:
        return json.load(fh)


def _source(scene):
    """What to read, and a key that changes when the footage changes."""
    shot, props = _shot(), scene.filmkit_shot
    src = bpy.path.abspath(props.footage)
    if not src or not os.path.exists(src):
        raise shot.StepError("choose the footage first")
    if src.lower().endswith(shot.MOVIES):
        out, stamp = dict(movie=src), os.path.getmtime(src)
    else:
        where = src if os.path.isdir(src) else os.path.dirname(src)
        files = [os.path.join(where, f) for f in sorted(os.listdir(where))
                 if f.lower().endswith((".png", ".jpg", ".jpeg", ".tif",
                                        ".tiff"))]
        if not files:
            raise shot.StepError("no pictures found in the footage folder")
        out, stamp = dict(files=files), os.path.getmtime(files[0])
    key = f"{os.path.normcase(src)} {stamp} {props.squeeze:.4f}"
    return out, key


def _read(scene):
    """Full size grey pictures and the tags in them, once per footage."""
    n = _shot().need_plate(scene.filmkit_shot)
    source, key = _source(scene)
    path = os.path.join(_cube_folder(scene), "tags.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            tags = json.load(fh)
        if (tags["key"] == key and tags["frames"] == n
                and os.path.isfile(_cube_folder(scene, "grey")
                                   + f"/{n:04d}.jpg")):
            return tags
    for old in glob.glob(os.path.join(_cube_folder(scene, "grey"), "*.jpg")):
        os.remove(old)
    got = yield from helper(scene, task="read", frames=n, key=key,
                            squeeze=scene.filmkit_shot.squeeze, **source)
    if got["frames"] != n:
        raise _shot().StepError(
            f"step 1 made {n} pictures but the footage has {got['frames']}: "
            "run step 1 again")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _prepare(scene, tags):
    """cubes.json for the cubes in the panel."""
    data = load(scene)
    f = scene.filmkit_shot.lens / 36 * tags["width"]
    n = tags["frames"]
    if data and (data["frames"], data["width"]) != (n, tags["width"]):
        raise _shot().StepError(
            "cubes.json belongs to other footage: choose another shot folder")
    if data is None:
        data = dict(version=1, width=tags["width"], height=tags["height"],
                    frames=n, f=f, cubes=[])
    if abs(data["f"] / f - 1) > 1e-4:       # the lens was changed
        old = cm.View(data["f"], data["width"], data["height"])
        new = cm.View(f, data["width"], data["height"])
        for cube in data["cubes"]:
            for e in cube["track"]:
                pose = cm.pose_of(e)
                if pose is not None:
                    near = pose[0], pose[1] * [1, 1, f / data["f"]]
                    pose = cm.fit(new, near, cm.CORNERS, old.corners(pose))[0]
                    e["R"], e["T"] = pose[0].tolist(), pose[1].tolist()
        data["f"] = f
    for item in scene.filmkit_cubes.items:
        cube = track_of(data, item.uid)
        if cube is None:
            cube = dict(uid=item.uid, track=[None] * n, todo=[])
            data["cubes"].append(cube)
        cube["name"], cube["look"] = item.name, item.look
    return data


# ---------------------------------------------------------------- steps

def _summary(data, cubes):
    text = []
    for cube in cubes:
        track = cube["track"]
        lost = sum(e is None for e in track)
        weak = len(cm.doubts(track)) - lost
        part = f"{cube['name']}: {len(track) - lost} of {len(track)} frames"
        if weak:
            part += f", {weak} to check"
        text.append(part)
    return "; ".join(text)


def _follow(context, uids):
    scene, shot = context.scene, _shot()
    if not uids:
        raise shot.StepError("add a cube first")
    find_python(scene)
    looks = [i.look for i in scene.filmkit_cubes.items]
    tags = yield from _read(scene)
    scene.frame_start, scene.frame_end = 1, tags["frames"]
    data = _prepare(scene, tags)
    save(scene, data, remember=False)
    got = yield from helper(scene, task="follow", uids=uids)
    done = []
    for uid, answer in got.items():
        cube = track_of(data, uid)
        cube["track"], cube["todo"] = answer["track"], []
        done.append(cube)
    save(scene, data)
    note = _summary(data, done)
    if len(looks) > 1 and "ANY" in looks:
        note += ". Set the paper colour of each cube, or they can swap"
    return note


def step_follow(context, _props):
    item = active_item(context.scene)
    return (yield from _follow(context, [item.uid] if item else []))


def step_follow_all(context, _props):
    return (yield from _follow(
        context, [i.uid for i in context.scene.filmkit_cubes.items]))


def step_redo(context, _props):
    """Only the frames around the corrections."""
    scene, shot = context.scene, _shot()
    data, cube = active(scene)
    frames = [i for i in cube.get("todo", []) if cube["track"][i]
              and cube["track"][i]["kind"] == "hand"]
    here = cube["track"][_index(scene, data)]
    if not frames and here and here["kind"] == "hand":
        frames = [_index(scene, data)]
    if not frames:
        raise shot.StepError("correct a frame first")
    yield from _read(scene)
    got = yield from helper(scene, task="redo", uid=cube["uid"],
                            frames=frames)
    cube["track"], cube["todo"] = got["track"], []
    save(scene, data)
    where = ", ".join(f"{a + 1}-{b + 1}" for a, b in got["spans"])
    return f"redone: frames {where}. " + _summary(data, [cube])


def step_redo_range(context, _props):
    """Follow a range anew; takes back bridges, marks and corrections."""
    scene = context.scene
    data, cube = active(scene)
    lo, hi = _range(scene, data)
    yield from _read(scene)
    for i in range(lo, hi + 1):
        cube["track"][i] = None
    # The helper reads the cleared range from the file; undo gets the old one
    save(scene, data)
    got = yield from helper(scene, task="redo", uid=cube["uid"],
                            range=[lo, hi])
    cube["track"] = got["track"]
    cube["todo"] = [i for i in cube["todo"] if not lo <= i <= hi]
    save(scene, data, remember=False)
    return f"redone: frames {lo + 1}-{hi + 1}. " + _summary(data, [cube])


STEPS = {
    "follow": ("Follow this cube", step_follow),
    "follow_all": ("Follow all cubes", step_follow_all),
    "redo": ("Redo around corrections", step_redo),
    "redo_range": ("Follow again", step_redo_range),
}


# ---------------------------------------------------------------- by hand

def _index(scene, data):
    return min(max(scene.frame_current, 1), data["frames"]) - 1


def _range(scene, data):
    p, n = scene.filmkit_cubes, data["frames"]
    if p.first > p.last or p.first > n:
        raise _shot().StepError("From must be before To, inside the clip")
    return p.first - 1, min(p.last, n) - 1


def view_of(data):
    return cm.View(data["f"], data["width"], data["height"])


def current_draft(scene):
    """The draft, if it belongs to this shot, cube and frame."""
    item = active_item(scene)
    if (draft and item and draft["uid"] == item.uid
            and draft["path"] == _path(scene)
            and draft["frame"] == scene.frame_current):
        return draft
    return None


def _tilts(d, view):
    """Both tilts for the four corners; keep the one chosen before."""
    found = cm.from_quad(view, d["quad"], d["side"])
    d["other"] = None
    if not found:
        return False
    found.sort(key=lambda p: cm.distance(p[0], d["pose"])[1])
    d["pose"] = found[0][0]
    if len(found) > 1 and cm.distance(found[1][0], found[0][0])[1] > 2:
        d["other"] = found[1][0]
    return True


def _hold_side(d, view, side):
    d["side"], d["quad"] = side, view.quad(d["pose"], side)
    _tilts(d, view)


def start_draft(scene):
    global draft
    data, cube = active(scene)
    i, view, track = _index(scene, data), view_of(data), cube["track"]
    near = sorted((j for j in range(len(track))
                   if cm.pose_of(track[j]) is not None),
                  key=lambda j: abs(j - i))
    if near:
        pose = cm.pose_of(track[near[0]])
    else:       # nothing yet: a cube in the middle of the picture
        pose = (np.diag([1.0, -1.0, -1.0]) @ cm.rot((0.3, 0.35, 0)),
                np.array([0, 0, data["f"] * cm.FACE / (0.12 * data["width"])]))
    draft = dict(uid=cube["uid"], path=_path(scene), frame=i + 1, pose=pose,
                 picked=False)
    _hold_side(draft, view, cm.visible_sides(pose, 0)[0])
    return draft


def set_kind(scene, data, cube, lo, hi, kind):
    for i in range(lo, hi + 1):
        cube["track"][i] = dict(kind=kind)
    cube["todo"] = [i for i in cube.get("todo", []) if not lo <= i <= hi]


class Plain:
    """Operator that puts problems into the status line."""

    @classmethod
    def poll(cls, context):
        return not context.scene.filmkit_shot.busy

    def execute(self, context):
        props = context.scene.filmkit_shot
        try:
            note = self.work(context, context.scene)
        except _shot().StepError as error:
            props.status = f"Stopped: {error}"
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        if note:
            props.status = note
        redraw()
        return {"FINISHED"}


def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type in ("CLIP_EDITOR", "VIEW_3D"):
                area.tag_redraw()


class FILMKIT_OT_cube_add(Plain, Operator):
    bl_idname = "filmkit.cube_add"
    bl_label = "Add cube"
    bl_description = "One entry for each printed cube in the shot"

    name: StringProperty(default="")
    look: StringProperty(default="ANY")

    def work(self, _context, scene):
        p = scene.filmkit_cubes
        used = {i.uid for i in p.items}
        uid = next(f"c{k}" for k in range(1, 1000) if f"c{k}" not in used)
        item = p.items.add()
        item.uid = uid
        item.name = self.name or f"cube {len(p.items)}"
        item.look = self.look
        p.shot = _path(scene)
        p.active = len(p.items) - 1


class FILMKIT_OT_cube_remove(Plain, Operator):
    bl_idname = "filmkit.cube_remove"
    bl_label = "Remove cube"
    bl_description = "Remove this cube and its result from the shot"

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def work(self, _context, scene):
        p, item, data = scene.filmkit_cubes, active_item(scene), load(scene)
        if item is None:
            return None
        cube = track_of(data, item.uid)
        name = item.name
        p.items.remove(p.active)
        p.active = max(0, p.active - 1)
        if cube:
            data["cubes"].remove(cube)
            save(scene, data)
        return f"{name} removed"


class FILMKIT_OT_cube_view(Operator):
    bl_idname = "filmkit.cube_view"
    bl_label = "Show footage"
    bl_description = ("Change this view to the footage with the outlines, and "
                      "back again")

    @classmethod
    def poll(cls, context):
        return context.area is not None

    def execute(self, context):
        area, scene = context.area, context.scene
        if area.type == "CLIP_EDITOR":
            area.type = "VIEW_3D"
            area.spaces.active.show_region_ui = True
            return {"FINISHED"}
        shot, props = _shot(), scene.filmkit_shot
        try:
            n = shot.need_plate(props)
        except shot.StepError as error:
            props.status = f"Stopped: {error}"
            return {"CANCELLED"}
        clip = footage_clip(props)
        scene.frame_start, scene.frame_end = 1, n
        area.type = "CLIP_EDITOR"
        space = area.spaces.active
        space.clip, space.mode, space.view = clip, "TRACKING", "CLIP"
        space.show_region_ui = True
        space.show_region_toolbar = False
        for region in area.regions:
            if region.type == "WINDOW":
                with context.temp_override(area=area, region=region,
                                           space_data=space):
                    bpy.ops.clip.view_all(fit_view=True)
        show_frame(scene)
        if not bpy.app.background:
            open_tab(area)
        return {"FINISHED"}


def open_tab(area, tries=20):
    """Open the Film Kit tab beside the footage. The tabs exist only after
    the area was drawn once, so this waits for that."""
    left = [tries]

    def later():
        try:
            region = next(r for r in area.regions if r.type == "UI")
            region.active_panel_category = "Film Kit"
            area.tag_redraw()
            done = region.active_panel_category == "Film Kit"
        except (AttributeError, TypeError, ReferenceError, StopIteration):
            done = False
        left[0] -= 1
        return None if done or not left[0] else 0.05

    bpy.app.timers.register(later, first_interval=0.05)


def show_frame(scene):
    """The footage must show the same frame as the outline: Blender moves it
    along with the timeline, but not when a script sets the frame."""
    for window in bpy.context.window_manager.windows:
        if window.scene != scene:
            continue
        for area in window.screen.areas:
            if area.type == "CLIP_EDITOR":
                space = area.spaces.active
                if (space.clip and space.clip.name.startswith("FK_")
                        and space.clip_user.frame_current
                        != scene.frame_current):
                    space.clip_user.frame_current = scene.frame_current
                    area.tag_redraw()


@bpy.app.handlers.persistent
def _frame_changed(scene, *_args):
    if not bpy.app.background:
        show_frame(scene)


class FILMKIT_OT_cube_zoom(Operator):
    bl_idname = "filmkit.cube_zoom"
    bl_label = "Zoom to cube"
    bl_description = ("Show the chosen cube large, or the whole picture "
                      "again. The mouse wheel zooms too")

    whole: BoolProperty()

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "CLIP_EDITOR"

    def execute(self, context):
        scene, space = context.scene, context.space_data
        region = next(r for r in context.area.regions if r.type == "WINDOW")
        with context.temp_override(region=region):
            bpy.ops.clip.view_all(fit_view=True)
            item, data = active_item(scene), load(scene)
            cube = track_of(data, item.uid) if item else None
            if self.whole or cube is None:
                return {"FINISHED"}
            d, i = current_draft(scene), _index(scene, data)
            near = sorted((j for j, e in enumerate(cube["track"])
                           if cm.pose_of(e) is not None),
                          key=lambda j: abs(j - i))
            pose = d["pose"] if d else (
                cm.pose_of(cube["track"][near[0]]) if near else None)
            if pose is None:
                return {"FINISHED"}
            view = view_of(data)
            at = view.corners(pose)
            # view_all has centred the picture. The view itself is brought up
            # to date only when it is drawn, so do not measure it here.
            wide, high = space.clip.size
            size = np.ptp(at, axis=0).max() * wide / view.w
            middle = (at.mean(0) + 0.5) / [view.w, view.h] - 0.5
            bpy.ops.clip.view_zoom_ratio(
                ratio=min(8, 0.45 * region.height / max(size, 1)))
            bpy.ops.clip.view_pan(offset=(middle[0] * wide,
                                          -middle[1] * high))
        return {"FINISHED"}


def footage_clip(props):
    first = _shot().frame_file(props, "plate", 1)
    clip = bpy.data.movieclips.get(FOOTAGE)
    if clip is None or os.path.normcase(bpy.path.abspath(
            clip.filepath)) != os.path.normcase(first):
        if clip:
            bpy.data.movieclips.remove(clip)
        clip = bpy.data.movieclips.load(first)
        clip.name = FOOTAGE
    clip.frame_start = 1
    return clip


class FILMKIT_OT_cube_jump(Operator):
    bl_idname = "filmkit.cube_jump"
    bl_label = "Go to frame"
    bl_description = "Go to this frame"

    frame: IntProperty()
    step: IntProperty(description="1: next doubtful place, -1: the one before")

    def execute(self, context):
        scene, rows = context.scene, context.scene.filmkit_cubes.doubts
        target = self.frame
        if self.step:
            now = scene.frame_current
            places = [r.worst for r in rows if (r.worst - now) * self.step > 0]
            if not places:
                scene.filmkit_shot.status = "no more doubtful frames that way"
                return {"CANCELLED"}
            target = min(places) if self.step > 0 else max(places)
        scene.frame_set(target)
        show_frame(scene)
        redraw()
        return {"FINISHED"}


class FILMKIT_OT_cube_correct(Plain, Operator):
    bl_idname = "filmkit.cube_correct"
    bl_label = "Correct this frame"
    bl_description = ("Shows four handles on one side of the cube. Drag them "
                      "onto the corners of that side in the footage")

    def work(self, _context, scene):
        start_draft(scene)
        return ("drag the four corners onto the side of the cube, then press "
                "Keep")


class FILMKIT_OT_cube_drag(Operator):
    """Also the way for scripts: handle 0-3 (4: all), x and y as a part of the
    picture width and height from the top left."""
    bl_idname = "filmkit.cube_drag"
    bl_label = "Drag a corner of the cube"
    bl_options = {"INTERNAL"}

    handle: IntProperty(default=0, min=0, max=4)
    x: FloatProperty()
    y: FloatProperty()

    def _move(self, scene):
        d, data = current_draft(scene), load(scene)
        if d is None or data is None:
            return False
        view = view_of(data)
        to = np.array([self.x * view.w, self.y * view.h]) - 0.5
        if self.handle == 4:
            d["quad"] = d["quad"] + to - d["quad"].mean(0)
        else:
            d["quad"] = d["quad"].copy()
            d["quad"][self.handle] = to
        _tilts(d, view)
        return True

    def execute(self, context):
        return {"FINISHED"} if self._move(context.scene) else {"CANCELLED"}

    def invoke(self, context, event):
        d, data = current_draft(context.scene), load(context.scene)
        if (d is None or data is None or context.region is None
                or context.region.type != "WINDOW"
                or context.scene.filmkit_shot.busy):
            return {"PASS_THROUGH"}
        view = view_of(data)
        mouse = np.array([event.mouse_region_x, event.mouse_region_y], float)
        spots = np.array(to_region(context.region, view, d["quad"]))
        away = np.linalg.norm(spots - mouse, axis=1)
        reach = 16 * context.preferences.system.ui_scale
        if away.min() < reach:
            self.handle = int(away.argmin())
            self._grab = spots[self.handle] - mouse
        elif cm.inside(spots, mouse):
            self.handle = 4
            self._grab = np.array(to_region(
                context.region, view, [d["quad"].mean(0)])[0]) - mouse
        else:
            return {"PASS_THROUGH"}
        self._before = d["quad"].copy(), d["pose"], d["other"]
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            at = (event.mouse_region_x + self._grab[0],
                  event.mouse_region_y + self._grab[1])
            self.x, y = context.region.view2d.region_to_view(*at)
            self.y = 1 - y
            self._move(context.scene)
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            redraw()
            return {"FINISHED"}
        elif event.type in ("RIGHTMOUSE", "ESC"):
            d = current_draft(context.scene)
            if d:
                d["quad"], d["pose"], d["other"] = self._before
            redraw()
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class FILMKIT_OT_cube_tilt(Plain, Operator):
    bl_idname = "filmkit.cube_tilt"
    bl_label = "Other tilt"
    bl_description = ("The four corners fit two tilts of the cube. This takes "
                      "the other one, drawn thin")

    def work(self, _context, scene):
        d = current_draft(scene) or start_draft(scene)
        if d["other"] is None:
            return "this side is seen straight on: there is only one tilt"
        d["pose"], d["other"] = d["other"], d["pose"]
        d["picked"] = True      # Keep must not change the user's choice
        return "other tilt. Press Keep if the outline fits now"


class FILMKIT_OT_cube_side(Plain, Operator):
    bl_idname = "filmkit.cube_side"
    bl_label = "Other side"
    bl_description = "Put the four handles on the next side that you can see"

    def work(self, _context, scene):
        d = current_draft(scene) or start_draft(scene)
        sides = cm.visible_sides(d["pose"], 0.02)
        if d["side"] in sides and len(sides) > 1:
            side = sides[(sides.index(d["side"]) + 1) % len(sides)]
            _hold_side(d, view_of(load(scene)), side)
        elif len(sides) < 2:
            return "only one side can be seen"


class FILMKIT_OT_cube_keep(Plain, Operator):
    bl_idname = "filmkit.cube_keep"
    bl_label = "Keep"
    bl_description = ("Save this outline. The frame is then fixed: the "
                      "tracker does not change it any more")

    def work(self, _context, scene):
        global draft
        d = current_draft(scene)
        if d is None:
            raise _shot().StepError("press Correct this frame first")
        data, cube = active(scene)
        i, snap = d["frame"] - 1, scene.filmkit_cubes.snap
        note = "kept as you drew it"
        try:
            tilts = [p for p in (d["pose"], d["other"]) if p is not None]
            job = helper(
                scene, task="fit", uid=cube["uid"], frame=i, snap=snap,
                side=d["side"], picked=d["picked"],
                tilts=[dict(R=R.tolist(), T=T.tolist()) for R, T in tilts])
            while True:
                next(job)
        except StopIteration as end:
            entry = end.value["entry"]
            if end.value["snapped"]:
                note = "kept, and moved exactly onto the print"
            elif snap:
                note = "kept as you drew it, the print is not clear enough"
        except _shot().StepError as error:
            entry = cm.entry(d["pose"], 0, "hand")
            note = f"kept as you drew it ({error})"
        cube["track"][i] = entry
        cube["todo"] = sorted(set(cube.get("todo", [])) | {i})
        cm.rebridge(cube["track"])
        draft = None
        save(scene, data)
        return f"frame {i + 1} {note}. Now press Redo around corrections"


class FILMKIT_OT_cube_cancel(Plain, Operator):
    bl_idname = "filmkit.cube_cancel"
    bl_label = "Cancel"
    bl_description = "Forget this outline and show the saved one"

    def work(self, _context, _scene):
        global draft
        draft = None


class FILMKIT_OT_cube_right(Plain, Operator):
    bl_idname = "filmkit.cube_right"
    bl_label = "Looks right"
    bl_description = ("The outline is right here. Fixes this frame, or the "
                      "whole row of the list that it belongs to")

    def work(self, _context, scene):
        data, cube = active(scene)
        now = scene.frame_current
        row = next((r for r in scene.filmkit_cubes.doubts
                    if r.first <= now <= r.last), None)
        lo, hi = (row.first, row.last) if row else (now, now)
        done = 0
        for i in range(lo - 1, hi):
            e = cube["track"][i]
            if cm.pose_of(e) is not None:
                e["kind"] = "hand"
                done += 1
        if not done:
            raise _shot().StepError("there is no outline in this frame")
        save(scene, data)
        return f"frames {lo} to {hi} are fixed now"


RANGE_TEXT = dict(
    BRIDGE="Fill these frames smoothly from the frames before and after them",
    HIDDEN="The cube is covered, out of the picture or under clothing. The "
           "object is hidden too")


class FILMKIT_OT_cube_range(Plain, Operator):
    bl_idname = "filmkit.cube_range"
    bl_label = "Change a range of frames"

    action: EnumProperty(items=[
        ("BRIDGE", "Bridge", ""), ("HIDDEN", "Not visible", "")])

    @classmethod
    def description(cls, _context, properties):
        return RANGE_TEXT[properties.action]

    def work(self, _context, scene):
        data, cube = active(scene)
        lo, hi = _range(scene, data)
        set_kind(scene, data, cube, lo, hi, self.action.lower())
        if cm.rebridge(cube["track"]):
            _cache.clear()      # drop the half-made change
            raise _shot().StepError("there is no good frame next to this range")
        save(scene, data)
        what = ("bridged" if self.action == "BRIDGE"
                else "marked as not visible")
        return f"{cube['name']}: frames {lo + 1} to {hi + 1} {what}"


class FILMKIT_OT_cube_here(Operator):
    bl_idname = "filmkit.cube_here"
    bl_label = "This frame"
    bl_description = "Take the frame that is shown now"

    end: BoolProperty()

    def execute(self, context):
        p, now = context.scene.filmkit_cubes, context.scene.frame_current
        if self.end:
            p.last = now
            p.first = min(p.first, now)
        else:
            p.first = now
            p.last = max(p.last, now)
        return {"FINISHED"}


class FILMKIT_OT_cube_undo(Plain, Operator):
    bl_idname = "filmkit.cube_undo"
    bl_label = "Undo last cube change"
    bl_description = ("Takes back the last change of the cubes (Ctrl+Z does "
                      f"not). Up to {UNDO_STEPS} steps")

    def work(self, _context, scene):
        global draft
        _, old = _undo_files(scene) if _path(scene) else (None, [])
        if not old:
            raise _shot().StepError("nothing to take back")
        os.replace(old[-1], _path(scene))
        _cache.pop(_path(scene), None)
        draft = None
        refresh(scene)
        place(scene)
        return "last cube change taken back"


# ---------------------------------------------------------------- empties

def _in_shot(data, placed, pose):
    """The pose as FK_Camera sees it: its lens may differ from the one used
    for following, and step 5 straightens the picture."""
    from . import imaging as im
    w, h = placed["width"], placed["height"]
    lens = im.Lens(placed["f_px"], *placed["k"], w, h)
    uv = (view_of(data).corners(pose) + 0.5) * [w / data["width"],
                                                h / data["height"]]
    rays = np.array([lens.ray(x, y) for x, y in uv])
    view = cm.View(placed["f_px"], w, h)
    flat = np.stack([rays[:, 0], -rays[:, 1]], 1) * view.f + view.c
    start = pose[0], pose[1] * [1, 1, placed["f_px"] / w
                                / (data["f"] / data["width"])]
    return cm.fit(view, start, cm.CORNERS, flat)[0]


def _stand_camera(scene, data):
    """A still camera with the footage behind it, before step 6."""
    cam = bpy.data.objects.get(STAND)
    if cam is None or cam.library:
        lens = bpy.data.cameras.new(STAND)
        lens.sensor_width = 36
        cam = _shot()._object(STAND, lens, None, scene)
        cam.location = (0, 0, 1.3)
        cam.rotation_euler = (np.pi / 2, 0, 0)
        scene.camera = cam
        scene.render.resolution_x, scene.render.resolution_y = footage_clip(
            scene.filmkit_shot).size
    cam.data.lens = data["f"] / data["width"] * 36
    cam.data.clip_start = 0.01
    if not cam.data.background_images:
        back = cam.data.background_images.new()
        back.source, back.alpha = "MOVIE_CLIP", 1.0
        back.clip = footage_clip(scene.filmkit_shot)
        cam.data.show_background_images = True
    return cam


def empty_name(cube):
    return EMPTY + cube["name"]


def place(scene, only_existing=True):
    """Make or renew the animated empty of each cube. It hangs on the shot
    camera, so it always lies on the cube in the picture."""
    data = load(scene)
    if not data:
        return []
    mine = {o.get("filmkit_cube"): o for o in scene.objects
            if o.library is None and o.get("filmkit_cube")}
    if only_existing and not mine:
        return []
    shot = _shot()
    camera, placed = bpy.data.objects.get(shot.CAMERA), None
    if camera and camera.library is None and camera.name in scene.objects:
        placed = shot.load_json(scene.filmkit_shot, "placed.json", 3)
        old = bpy.data.objects.get(STAND)
        if old:
            bpy.data.objects.remove(old)
    else:
        camera = _stand_camera(scene, data)
    flip = np.diag([1.0, -1.0, -1.0])
    turn = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)   # top is +Z
    out = []
    for cube in data["cubes"]:
        if not any(cm.pose_of(e) is not None for e in cube["track"]):
            continue
        obj = mine.pop(cube["uid"], None)
        if obj is None:
            obj = shot._object(empty_name(cube), None, camera, scene)
            obj["filmkit_cube"] = cube["uid"]
        obj.name = empty_name(cube)
        obj.empty_display_type = "CUBE"
        obj.empty_display_size = cm.H / 1000
        obj.parent = camera
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.animation_data_clear()
        obj.rotation_mode = "QUATERNION"
        n = data["frames"]
        curves = {("location", k): [] for k in range(3)}
        curves.update({("rotation_quaternion", k): [] for k in range(4)})
        size, last, shown = [], None, None
        for i, e in enumerate(cube["track"]):
            pose = cm.pose_of(e)
            if (pose is not None) != shown:
                shown = pose is not None
                size.append((i + 1, float(shown)))
            if pose is None:
                last = None
                continue
            if placed:
                pose = _in_shot(data, placed, pose)
            q = Matrix((flip @ pose[0] @ turn).tolist()).to_quaternion()
            if last and last.dot(q) < 0:
                q.negate()
            last = q
            for k, v in enumerate(flip @ pose[1] / 1000):
                curves["location", k].append((i + 1, v))
            for k, v in enumerate(q):
                curves["rotation_quaternion", k].append((i + 1, v))
        # Size 0 hides everything that hangs on the empty.
        curves.update({("scale", k): size for k in range(3)})
        for (path, k), keys in curves.items():
            obj.keyframe_insert(path, index=k, frame=keys[0][0])
            curve = _curve(obj, path, k)
            curve.keyframe_points.clear()
            curve.keyframe_points.add(len(keys))
            curve.keyframe_points.foreach_set("co", np.ravel(keys))
            mode = "CONSTANT" if path == "scale" else "LINEAR"
            for point in curve.keyframe_points:
                point.interpolation = mode
            curve.update()
        out.append(obj)
    for obj in mine.values():       # its cube was removed
        obj.animation_data_clear()
        obj.name = "old_" + obj.name
        del obj["filmkit_cube"]
    if out and not bpy.app.background:
        redraw()
    return out


def _curve(obj, path, index):
    data = obj.animation_data
    bag = data.action.layers[0].strips[0].channelbag(data.action_slot)
    return bag.fcurves.find(path, index=index)


class FILMKIT_OT_cube_empties(Plain, Operator):
    bl_idname = "filmkit.cube_empties"
    bl_label = "Make empties"
    bl_description = ("One empty per cube that moves like the cube. Later "
                      "corrections change it by themselves")

    def work(self, _context, scene):
        made = place(scene, only_existing=False)
        if not made:
            raise _shot().StepError("follow a cube first")
        scene.frame_set(scene.frame_current)
        return "ready: " + ", ".join(o.name for o in made)


class FILMKIT_OT_cube_attach(Plain, Operator):
    bl_idname = "filmkit.cube_attach"
    bl_label = "Put selected object on this cube"
    bl_description = ("Moves the selected object to the cube and lets it "
                      "follow. Move, turn or size it afterwards as you like")

    def work(self, context, scene):
        _, cube = active(scene)
        names = {o.get("filmkit_cube"): o for o in place(
            scene, only_existing=False)}
        empty, obj = names.get(cube["uid"]), context.view_layer.objects.active
        if empty is None:
            raise _shot().StepError("follow the cube first")
        if (obj is None or obj.library or obj.get("filmkit_cube")
                or obj.name.startswith("FK_")):
            raise _shot().StepError("click the object in the 3D view first")
        obj.parent = empty
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.location = (0, 0, 0)
        return f"{obj.name} follows {cube['name']}"


# ---------------------------------------------------------------- outline

def to_region(region, view, points):
    """Footage pixels -> pixels of the clip editor."""
    return [region.view2d.view_to_region((x + 0.5) / view.w,
                                         1 - (y + 0.5) / view.h, clip=False)
            for x, y in points]


def _lines(points, colour, width):
    if not points:
        return
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    shader.uniform_float("lineWidth", width)
    shader.uniform_float("color", colour)
    batch_for_shader(shader, "LINES", {
        "pos": [(x, y, 0) for x, y in points]}).draw(shader)


def _outline(region, view, pose, colour, width):
    at = to_region(region, view, view.corners(pose))
    sides = [np.abs(cm.CORNERS @ cm.side_normal(s) - cm.H) < 1
             for s in cm.visible_sides(pose, 0)]
    front, back = [], []
    for a, b in cm.EDGES:
        seen = any(s[a] and s[b] for s in sides)
        (front if seen else back).extend((at[a], at[b]))
    _lines(back, (*colour, 0.25), 1)
    _lines(front, (*colour, 1), width)
    return at


def _write(x, y, text, colour, size):
    blf.size(0, size)
    blf.color(0, *colour, 1)
    blf.enable(0, blf.SHADOW)
    blf.shadow(0, 5, 0, 0, 0, 1)
    blf.position(0, x, y, 0)
    blf.draw(0, text)
    blf.disable(0, blf.SHADOW)


def draw_outlines():
    context = bpy.context
    space, scene, region = context.space_data, context.scene, context.region
    if (space is None or space.type != "CLIP_EDITOR" or space.clip is None
            or not space.clip.name.startswith("FK_")):
        return
    data = load(scene)
    if not data:
        return
    view, ui = view_of(data), context.preferences.system.ui_scale
    i, d = scene.frame_current - 1, current_draft(scene)
    chosen = active_item(scene)
    if not 0 <= i < data["frames"]:
        return
    gpu.state.blend_set("ALPHA")
    line = 14 * ui
    for k, item in enumerate(scene.filmkit_cubes.items):
        cube = track_of(data, item.uid)
        if cube is None:
            continue
        colour, e = COLOURS[k % len(COLOURS)], cube["track"][i]
        doubt = e is None or any(
            r.first <= i + 1 <= r.last for r in scene.filmkit_cubes.doubts
        ) if item == chosen else e is None
        text = f"{item.name}: " + (
            "no result" if e is None else KINDS[e["kind"]]
            + (f" {e['q']:.2f}" if e["kind"] == "auto" else ""))
        if d and item == chosen:
            text = f"{item.name}: your outline, not saved yet"
        _write(12 * ui, line, text, RED if doubt else colour, 14 * ui)
        line += 20 * ui
        if d and item == chosen:
            continue
        pose = cm.pose_of(e)
        if pose is not None:
            _outline(region, view, pose, RED if doubt else colour,
                     (2.5 if item == chosen else 1.5) * ui)
    if d:
        colour = COLOURS[scene.filmkit_cubes.active % len(COLOURS)]
        if d["other"] is not None:
            _outline(region, view, d["other"], WHITE, 0.8 * ui)
        _outline(region, view, d["pose"], colour, 2.5 * ui)
        quad = to_region(region, view, d["quad"])
        for x, y in quad:
            r = 6 * ui
            box = [(x - r, y - r), (x + r, y - r), (x + r, y + r),
                   (x - r, y + r)]
            _lines([p for j in range(4) for p in (box[j], box[j - 1])],
                   (1, 1, 0, 1), 2 * ui)
    gpu.state.blend_set("NONE")


# ---------------------------------------------------------------- panel

def _renamed(self, _context):
    scene = self.id_data
    data = None if _filling else load(scene)
    cube = track_of(data, self.uid)
    if cube and (cube["name"], cube["look"]) != (self.name, self.look):
        cube["name"], cube["look"] = self.name, self.look
        save(scene, data)


class FilmKitCube(PropertyGroup):
    uid: StringProperty()
    name: StringProperty(name="Name", update=_renamed)
    look: EnumProperty(
        name="Paper", update=_renamed, default="ANY", items=[
            ("ANY", "Any", "There is only one cube in the shot"),
            ("WHITE", "White", "Printed in black and white"),
            ("COLOUR", "Coloured", "Printed in a colour, such as green")],
        description="Tells cubes with the same tag numbers apart")


class FilmKitDoubt(PropertyGroup):
    first: IntProperty()
    last: IntProperty()
    worst: IntProperty()
    why: StringProperty()


class FilmKitCubes(PropertyGroup):
    items: CollectionProperty(type=FilmKitCube)
    active: IntProperty(
        update=lambda self, _context: fill_doubts(self.id_data))
    doubts: CollectionProperty(type=FilmKitDoubt)
    doubt: IntProperty()
    shot: StringProperty()
    first: IntProperty(name="From", default=1, min=1)
    last: IntProperty(name="To", default=1, min=1)
    snap: BoolProperty(
        name="Snap to the print", default=True,
        description="Keep moves your outline the last bit onto the print, if "
                    "it can be read. Off: exactly as you drew it")
    python: StringProperty(
        name="Python", subtype="FILE_PATH",
        description="python.exe that has OpenCV. Empty: Film Kit looks for it")


class FILMKIT_UL_cubes(UIList):
    def draw_item(self, _context, layout, _data, item, _icon, _active,
                  _prop):
        row = layout.row(align=True)
        row.prop(item, "name", text="", emboss=False, icon="CUBE")
        row.prop(item, "look", text="")


class FILMKIT_UL_doubts(UIList):
    def draw_item(self, _context, layout, _data, item, _icon, _active,
                  _prop):
        frames = (f"{item.first}" if item.first == item.last
                  else f"{item.first}-{item.last}")
        layout.operator("filmkit.cube_jump", text=f"{frames}   {item.why}",
                        emboss=False).frame = item.worst


def draw_panel(layout, context):
    scene = context.scene
    p, props = scene.filmkit_cubes, scene.filmkit_shot
    footage = context.area.type == "CLIP_EDITOR"
    if footage:
        _shot().status_box(props, layout)
    layout.operator("filmkit.cube_view",
                    text="Back to 3D view" if footage else "Show footage",
                    icon="VIEW3D" if footage else "SEQUENCE")
    if footage:
        row = layout.row(align=True)
        row.operator("filmkit.cube_zoom", icon="ZOOM_IN").whole = False
        row.operator("filmkit.cube_zoom", text="Whole picture").whole = True
    row = layout.row()
    row.template_list("FILMKIT_UL_cubes", "", p, "items", p, "active", rows=2)
    col = row.column(align=True)
    col.operator("filmkit.cube_add", text="", icon="ADD")
    col.operator("filmkit.cube_remove", text="", icon="REMOVE")
    if not len(p.items):
        layout.label(text="Press + once for each cube")
        return
    col = layout.column(align=True)
    col.prop(props, "lens")
    if len(p.items) > 1:
        col.operator("filmkit.cube_step",
                     text=STEPS["follow_all"][0]).step = "follow_all"
    col.operator("filmkit.cube_step", text=STEPS["follow"][0]).step = "follow"

    data, item = load(scene), active_item(scene)
    cube = track_of(data, item.uid) if item else None
    if p.python or any(not ok for ok in _python.values()) and not any(
            _python.values()):
        layout.prop(p, "python")
    if cube is None:
        return
    box = layout.box()
    row = box.row(align=True)
    row.label(text=f"Look at these: {item.name}" if len(p.doubts)
              else f"{item.name}: nothing to check",
              icon="ERROR" if len(p.doubts) else "CHECKMARK")
    row.operator("filmkit.cube_jump", text="", icon="TRIA_LEFT").step = -1
    row.operator("filmkit.cube_jump", text="", icon="TRIA_RIGHT").step = 1
    if len(p.doubts):
        box.template_list("FILMKIT_UL_doubts", "", p, "doubts", p, "doubt",
                          rows=4, maxrows=8)

    box = layout.box()
    i = scene.frame_current - 1
    if not 0 <= i < data["frames"]:
        box.label(text="outside the clip")
        return
    e = cube["track"][i]
    box.label(text=f"Frame {i + 1}: "
              + ("no result" if e is None else KINDS[e["kind"]]))
    if current_draft(scene):
        box.label(text="Drag the yellow corners")
        row = box.row(align=True)
        row.operator("filmkit.cube_tilt")
        row.operator("filmkit.cube_side")
        box.prop(p, "snap")
        row = box.row(align=True)
        row.operator("filmkit.cube_keep", icon="CHECKMARK")
        row.operator("filmkit.cube_cancel")
    else:
        row = box.row(align=True)
        row.enabled = footage
        row.operator("filmkit.cube_correct")
        row.operator("filmkit.cube_right")
        if not footage:
            box.label(text="Press Show footage to correct")
    todo = len(cube.get("todo", []))
    box.operator("filmkit.cube_step", icon="FILE_REFRESH",
                 text=STEPS["redo"][0] + (f" ({todo})" if todo else "")
                 ).step = "redo"

    box = layout.box()
    box.label(text="A range of frames")
    row = box.row(align=True)
    row.prop(p, "first")
    row.operator("filmkit.cube_here", text="", icon="EYEDROPPER").end = False
    row.prop(p, "last")
    row.operator("filmkit.cube_here", text="", icon="EYEDROPPER").end = True
    row = box.row(align=True)
    row.operator("filmkit.cube_range", text="Bridge").action = "BRIDGE"
    row.operator("filmkit.cube_range", text="Not visible").action = "HIDDEN"
    row.operator("filmkit.cube_step",
                 text=STEPS["redo_range"][0]).step = "redo_range"

    layout.operator("filmkit.cube_undo", icon="LOOP_BACK")
    col = layout.column(align=True)
    col.operator("filmkit.cube_empties", icon="EMPTY_AXIS")
    if not footage:
        col.operator("filmkit.cube_attach", icon="CONSTRAINT")


class VIEW3D_PT_filmkit_cubes(Panel):
    bl_label = "Cubes in the hands"
    bl_space_type, bl_region_type = "VIEW_3D", "UI"
    bl_category = "Film Kit"
    bl_parent_id = "VIEW3D_PT_filmkit_shot"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        draw_panel(self.layout, context)


class CLIP_PT_filmkit_cubes(Panel):
    """The same panel beside the footage."""
    bl_label = "Film Kit: cubes in the hands"
    bl_space_type, bl_region_type = "CLIP_EDITOR", "UI"
    bl_category = "Film Kit"

    def draw(self, context):
        draw_panel(self.layout, context)


# ---------------------------------------------------------------- register

_classes, _keys, _handle = [], [], None


@bpy.app.handlers.persistent
def _again(*_args):
    """After loading a file or Ctrl+Z the panel must match cubes.json."""
    for scene in bpy.data.scenes:
        if scene.library is None and scene.filmkit_shot.work:
            refresh(scene)


def register():
    global _handle
    shot = _shot()

    class FILMKIT_OT_cube_step(shot.StepRunner, Operator):
        bl_idname = "filmkit.cube_step"
        bl_label = "Film Kit cube step"
        STEPS = STEPS

        step: EnumProperty(items=[(k, v[0], "") for k, v in STEPS.items()])

        @classmethod
        def description(cls, _context, properties):
            return {
                "follow": "Find the chosen cube in the whole clip. Frames "
                          "that you fixed, bridged or hid stay",
                "follow_all": "The same for every cube in the list",
                "redo": "Follow again only near your corrections, up to the "
                        "next good or fixed frames",
                "redo_range": "Forget everything in this range, also your "
                              "corrections, and follow the cube there again",
            }[properties.step]

    _classes[:] = [
        FilmKitCube, FilmKitDoubt, FilmKitCubes, FILMKIT_OT_cube_step,
        FILMKIT_OT_cube_add, FILMKIT_OT_cube_remove, FILMKIT_OT_cube_view,
        FILMKIT_OT_cube_zoom, FILMKIT_OT_cube_jump, FILMKIT_OT_cube_correct, FILMKIT_OT_cube_drag,
        FILMKIT_OT_cube_tilt, FILMKIT_OT_cube_side, FILMKIT_OT_cube_keep,
        FILMKIT_OT_cube_cancel, FILMKIT_OT_cube_right, FILMKIT_OT_cube_range,
        FILMKIT_OT_cube_here, FILMKIT_OT_cube_undo, FILMKIT_OT_cube_empties,
        FILMKIT_OT_cube_attach, FILMKIT_UL_cubes, FILMKIT_UL_doubts,
        VIEW3D_PT_filmkit_cubes, CLIP_PT_filmkit_cubes]
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.filmkit_cubes = PointerProperty(type=FilmKitCubes)
    for name in ("load_post", "undo_post", "redo_post"):
        getattr(bpy.app.handlers, name).append(_again)
    bpy.app.handlers.frame_change_post.append(_frame_changed)
    if not bpy.app.background:
        _handle = bpy.types.SpaceClipEditor.draw_handler_add(
            draw_outlines, (), "WINDOW", "POST_PIXEL")
    config = bpy.context.window_manager.keyconfigs.addon
    if config:
        keys = config.keymaps.new(name="Clip Editor", space_type="CLIP_EDITOR")
        _keys.append((keys, keys.keymap_items.new(
            "filmkit.cube_drag", "LEFTMOUSE", "PRESS", head=True)))


def unregister():
    global _handle, draft
    draft = None
    for keys, key in _keys:
        keys.keymap_items.remove(key)
    _keys.clear()
    if _handle:
        bpy.types.SpaceClipEditor.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for name in ("load_post", "undo_post", "redo_post"):
        handlers = getattr(bpy.app.handlers, name)
        if _again in handlers:
            handlers.remove(_again)
    if _frame_changed in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_frame_changed)
    del bpy.types.Scene.filmkit_cubes
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
