"""Film Kit shot steps: raw green-screen footage to a relit actor in a world.

Each step is a generator that yields (fraction, text). The step operator runs
it from a timer so that Blender stays usable; in background mode it runs
straight through. Results go to the shot folder, so a step can be repeated.
"""

import glob
import importlib
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import bpy
import numpy as np
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, IntProperty,
                       PointerProperty, StringProperty)
from bpy.types import Operator, Panel, PropertyGroup
from mathutils import Matrix, Vector

from . import imaging as im

MOVIES = (".mp4", ".mov", ".mxf", ".mkv", ".avi")
SPOT, CAMERA, CARD, CASTER = "FK_Spot", "FK_Camera", "FK_Actor", "FK_Shadow"
CONTACT, MATERIAL, CLIP = "FK_Contact", "FK_Actor_mat", "FK_Track"


class StepError(Exception):
    """A problem the user can fix. The text goes to the status line."""


# ---------------------------------------------------------------- files

def _oiio():
    import OpenImageIO
    return OpenImageIO


def read(path):
    oi = _oiio()
    buf = oi.ImageBuf(path)
    if buf.has_error:
        raise StepError(f"cannot read {path}")
    return np.asarray(buf.get_pixels(oi.FLOAT), np.float32)


def write(path, img, bits=8):
    oi = _oiio()
    img = np.ascontiguousarray(img, np.float32)
    if img.ndim == 2:
        img = np.repeat(img[..., None], 3, 2)
    spec = oi.ImageSpec(img.shape[1], img.shape[0], img.shape[2],
                        oi.UINT16 if bits == 16 else oi.UINT8)
    spec.attribute("png:compressionLevel", 2)
    if img.shape[2] == 4:
        spec.alpha_channel = 3
        spec.attribute("oiio:UnassociatedAlpha", 1)
    out = oi.ImageOutput.create(path)
    if out is None or not out.open(path, spec) or not out.write_image(img):
        raise StepError(f"cannot write {path}")
    out.close()


def folder(props, *names):
    if not props.work:
        raise StepError("choose the footage first")
    path = os.path.join(bpy.path.abspath(props.work), *names)
    os.makedirs(path, exist_ok=True)
    return path


def frame_file(props, kind, frame):
    return os.path.join(folder(props, kind), f"{kind}_{frame:04d}.png")


def count(props, kind="plate"):
    return len(glob.glob(os.path.join(folder(props, kind), "*.png")))


def need_plate(props):
    n = count(props)
    if not n:
        raise StepError("run step 1 first")
    return n


def load_json(props, name, step):
    path = os.path.join(folder(props), name)
    if not os.path.isfile(path):
        raise StepError(f"run step {step} first")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save_json(props, name, data):
    with open(os.path.join(folder(props), name), "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def in_threads(job, frames, text):
    """Run job(frame) for all frames on a few threads; yields progress."""
    workers = max(2, min(6, (os.cpu_count() or 4) // 2))
    with ThreadPoolExecutor(workers) as pool:
        tasks = [pool.submit(job, f) for f in frames]
        for i, task in enumerate(tasks):
            while not task.done():
                yield i / len(tasks), text
                time.sleep(0.01)
            task.result()


# ---------------------------------------------------------------- step 1

def _plate_size(props, w, h):
    """Size of the working pictures: widened, and not above the wanted width."""
    w = w * props.squeeze
    scale = min(1.0, props.max_width / w)
    return int(round(w * scale / 2)) * 2, int(round(h * scale / 2)) * 2


def step_prepare(context, props):
    """Copy the footage to numbered pictures and find the actor."""
    src = bpy.path.abspath(props.footage)
    if not os.path.exists(src):
        raise StepError("choose the footage first")
    for kind in ("plate", "hint", "boost"):
        for old in glob.glob(os.path.join(folder(props, kind), "*.png")):
            os.remove(old)
    if src.lower().endswith(MOVIES):
        yield 0.0, "reading the movie (Blender waits)"
        _movie_to_plate(props, src)
    else:
        where = src if os.path.isdir(src) else os.path.dirname(src)
        ext = (".png", ".jpg", ".jpeg", ".tif", ".tiff")
        files = sorted(f for f in os.listdir(where) if f.lower().endswith(ext))
        if not files:
            raise StepError("no pictures found in the footage folder")

        def one(frame):
            oi = _oiio()
            img = read(os.path.join(where, files[frame - 1]))[..., :3]
            w, h = _plate_size(props, img.shape[1], img.shape[0])
            if (h, w) != img.shape[:2]:
                a = oi.ImageBuf(oi.ImageSpec(img.shape[1], img.shape[0], 3,
                                             oi.FLOAT))
                a.set_pixels(oi.ROI(), np.ascontiguousarray(img))
                b = oi.ImageBufAlgo.resize(
                    a, roi=oi.ROI(0, w, 0, h, 0, 1, 0, 3))
                img = np.asarray(b.get_pixels(oi.FLOAT))
            write(frame_file(props, "plate", frame), np.clip(img, 0, 1))
        yield from in_threads(one, range(1, len(files) + 1), "copying frames")

    n = need_plate(props)
    marks, sizes, state = [], [], {"mask": None}

    def analyse(frame):
        img = read(frame_file(props, "plate", frame))[..., :3]
        big = im.boost(img[..., 1])
        write(frame_file(props, "boost", frame), big)
        return im.half(img), im.half(big), img.shape

    workers = max(2, min(6, (os.cpu_count() or 4) // 2))
    with ThreadPoolExecutor(workers) as pool:
        for start in range(1, n + 1, workers):
            batch = range(start, min(n + 1, start + workers))
            for frame, (small, big, shape) in zip(batch,
                                                  pool.map(analyse, batch)):
                # the mask follows the one before it, so this part is in order
                mask = im.rough_mask(small, state["mask"])
                if mask is None:
                    mask = np.zeros(small.shape[:2], bool)
                    state["mask"] = None
                else:
                    state["mask"] = mask
                sizes.append(int(mask.sum()))
                full = np.repeat(np.repeat(mask, 2, 0), 2, 1)
                write(frame_file(props, "hint", frame), full)
                marks.append(im.find_marks(big, im.is_green(small), mask))
                yield frame / n, "finding actor and crosses"
    chains = im.link_marks(marks)
    save_json(props, "crosses.json", dict(
        width=shape[1], height=shape[0], frames=n, chains=chains))
    lowest = min(len(m) for m in marks)
    lost = sum(s == 0 for s in sizes)
    note = f"{n} frames, {len(chains)} crosses, at least {lowest} per frame"
    if lost:
        note += f"; no actor found in {lost} frames"
    if lowest < 8:
        note += "; fewer than 8 crosses is risky"
    return note


def _movie_to_plate(props, src):
    """Write a movie as pictures through a temporary sequencer scene."""
    clip = bpy.data.movieclips.load(src)
    w, h = clip.size
    n, fps = clip.frame_duration, clip.fps
    bpy.data.movieclips.remove(clip)
    scene = bpy.data.scenes.new("FK_temp")
    try:
        r = scene.render
        r.resolution_x, r.resolution_y = _plate_size(props, w, h)
        r.resolution_percentage = 100
        r.fps = max(1, round(fps))
        scene.view_settings.view_transform = "Standard"
        strip = scene.sequence_editor_create().strips.new_movie(
            "m", src, 1, 1, fit_method="STRETCH")
        scene.frame_start, scene.frame_end = 1, min(n, strip.frame_duration)
        r.image_settings.file_format = "PNG"
        r.image_settings.color_mode = "RGB"
        r.filepath = os.path.join(folder(props, "plate"), "plate_####")
        bpy.ops.render.render(animation=True, scene=scene.name)
        props.fps = max(1, round(fps))
    finally:
        bpy.data.scenes.remove(scene)


# ---------------------------------------------------------------- step 2

def _clip_area():
    """Lend an area to the clip editor. Returns (override, area, old type)."""
    window = bpy.context.window or bpy.context.window_manager.windows[0]
    areas = window.screen.areas
    area = max(areas, key=lambda a: a.width * a.height)
    old = area.type
    area.type = "CLIP_EDITOR"
    region = next(r for r in area.regions if r.type == "WINDOW")
    return dict(window=window, area=area, region=region,
                space_data=area.spaces.active), area, old


def step_track(context, props):
    """Track the crosses with Blender's tracker and solve the camera."""
    data = load_json(props, "crosses.json", 1)
    chains, w, h, n = (data["chains"], data["width"], data["height"],
                       data["frames"])
    if len(chains) < 8:
        raise StepError(f"only {len(chains)} crosses found, 8 or more needed")
    # No yield below: a borrowed editor and its override do not survive one.
    yield 0.05, "tracking and solving, about 20 s (Blender waits)"
    old = bpy.data.movieclips.get(CLIP)
    if old:
        bpy.data.movieclips.remove(old)
    clip = bpy.data.movieclips.load(frame_file(props, "boost", 1))
    clip.name = CLIP
    scene = context.scene
    scene.frame_start, scene.frame_end = 1, n
    over, area, kind = _clip_area()
    try:
        space = area.spaces.active
        space.clip, space.mode = clip, "TRACKING"
        trk = clip.tracking
        st, tracks = trk.settings, trk.tracks
        st.default_motion_model = "Affine"
        st.default_correlation_min = 0.8
        with bpy.context.temp_override(**over):
            middle = {}
            for i, c in enumerate(chains):
                f, x, y, size = c[len(c) // 2]
                box = min(75, max(21, int(1.7 * size ** 0.5) + 12))
                st.default_pattern_size = box
                st.default_search_size = box + 40
                t = tracks.new(name=f"cross{i:02d}", frame=f)
                t.markers[0].co = (x / w, 1 - y / h)
                middle.setdefault(f, []).append(t.name)
            for f, names in middle.items():
                for t in tracks:
                    t.select = t.name in names
                for back in (False, True):
                    scene.frame_set(f)
                    space.clip_user.frame_current = f
                    bpy.ops.clip.track_markers(backwards=back, sequence=True)
            for i, c in enumerate(chains):
                seen = {p[0]: p for p in c}
                for m in tracks[f"cross{i:02d}"].markers:
                    p = seen.get(m.frame)
                    if p is None or math.hypot(m.co[0] * w - p[1],
                                               (1 - m.co[1]) * h - p[2]) > 4:
                        m.mute = True
            cam = trk.camera
            cam.sensor_width = 36
            cam.focal_length = props.lens
            cam.distortion_model = "POLYNOMIAL"
            st.use_keyframe_selection = True
            st.refine_intrinsics_focal_length = True
            for turn in range(8):
                st.refine_intrinsics_radial_distortion = turn > 0
                try:
                    bpy.ops.clip.solve_camera()
                except RuntimeError as error:
                    raise StepError(f"solve failed: {error}") from error
                errors = sorted(t.average_error for t in tracks
                                if t.has_bundle)
                if not errors:
                    raise StepError("solve failed: no crosses in 3D")
                limit = max(1.0, 3 * errors[len(errors) // 2])
                bad = [t for t in tracks
                       if not t.has_bundle or t.average_error > limit]
                if turn and (not bad or len(tracks) - len(bad) < 10):
                    break
                if turn:
                    for t in tracks:
                        t.select = t in bad
                    bpy.ops.clip.delete_track()
    finally:
        area.type = kind
    rec = trk.reconstruction
    if not rec.is_valid:
        raise StepError("solve failed: film more crosses at more depths")
    solved = {c.frame: [list(r) for r in c.matrix] for c in rec.cameras}
    save_json(props, "camera.json", dict(
        width=w, height=h, frames=n, error=rec.average_error,
        f_px=cam.focal_length / 36 * w, k=[cam.k1, cam.k2, cam.k3],
        cameras=solved,
        points={t.name: list(t.bundle) for t in tracks if t.has_bundle}))
    verdict = ("good" if rec.average_error < 0.5 else
               "usable" if rec.average_error < 1.5 else "bad, do not use")
    return (f"camera error {rec.average_error:.2f} px ({verdict}), "
            f"{len(solved)} of {n} frames, lens {cam.focal_length:.1f} mm")


# ---------------------------------------------------------------- step 3

def step_floor(context, props):
    """Find the floor and the scale, and follow the feet of the actor."""
    data = load_json(props, "camera.json", 2)
    n = data["frames"]
    lens = im.Lens(data["f_px"], *data["k"], data["width"], data["height"])
    cams = {int(k): np.array(v) for k, v in data["cameras"].items()}
    names = list(data["points"])
    pts = np.array([data["points"][k] for k in names])
    up = np.mean([m[:3, 1] for m in cams.values()], 0)
    up /= np.linalg.norm(up)
    place = np.mean([m[:3, 3] for m in cams.values()], 0)
    clip = bpy.data.movieclips.get(CLIP)
    chosen = ([t.name for t in clip.tracking.tracks
               if t.select and t.name in names] if clip else [])
    yield 0.0, "finding the floor"
    if props.floor_mode == "selected":
        if len(chosen) < 3:
            raise StepError("select 3 or more floor crosses in the "
                            "Movie Clip Editor")
        index = [names.index(c) for c in chosen]
        centre, normal = im.fit_plane(pts[index], up)
    else:
        found = im.find_floor(pts, up, place)
        if found is None or len(found[2]) < 4:
            raise StepError("floor not found: select the floor crosses and "
                            "set Floor to Selected")
        centre, normal, index = found

    def ray(frame, x, y):
        m = cams[frame]
        return m[:3, 3], m[:3, :3] @ lens.ray(x, y)

    def on_floor(frame, x, y):
        o, d = ray(frame, x, y)
        s = d @ normal
        if s > -1e-3:
            return None
        return o + d * ((centre - o) @ normal) / s

    feet, other, heights = [], [], []
    blank = [math.nan] * 3
    for frame in range(1, n + 1):
        mask = (read(frame_file(props, "hint", frame))[..., 0] > 0.5
                if frame in cams else np.zeros((1, 1), bool))
        ys, xs = np.nonzero(mask)
        # a cut-off actor shows no feet: that frame is filled in from the rest
        if not len(ys) or ys.max() >= mask.shape[0] - 4:
            feet.append(blank)
            other.append(blank)
            continue
        low = ys.max()
        fx = np.median(xs[ys >= low - 2])
        foot = on_floor(frame, fx, low)
        feet.append(blank if foot is None else foot)
        tall = low - ys.min()
        away = np.abs(xs - fx) > 0.09 * tall
        second = blank
        if away.any() and ys[away].max() > low - 0.13 * tall:
            sy = ys[away].max()
            hit = on_floor(frame, np.median(xs[away & (ys >= sy - 2)]), sy)
            second = blank if hit is None else hit
        other.append(second)
        if foot is not None:
            o, d = ray(frame, np.median(xs[ys <= ys.min() + 2]), ys.min())
            flat = d - (d @ normal) * normal
            s = ((foot - o) @ flat) / (flat @ flat)
            heights.append((o + d * s - centre) @ normal)
        if frame % 10 == 0:
            yield frame / n, "following the feet"
    if not heights:
        raise StepError("the feet are never visible, so the actor cannot be "
                        "placed")
    if props.scale_mode == "distance":
        if len(chosen) != 2:
            raise StepError("select exactly the 2 crosses you measured in the "
                            "Movie Clip Editor")
        a, b = (pts[names.index(c)] for c in chosen)
        scale = props.distance / np.linalg.norm(a - b)
    else:
        scale = props.actor_height / float(np.median(heights))
    feet = im.smooth(feet, max(2, props.fps // 10))
    origin = feet[0]
    ahead = cams[min(cams)][:3, :3] @ np.array([0, 0, -1.0])
    ahead -= (ahead @ normal) * normal
    ahead /= np.linalg.norm(ahead)
    turn = np.stack([np.cross(ahead, normal), ahead, normal])

    def move(p):
        return [None if not math.isfinite(v) else float(v)
                for v in turn @ (np.asarray(p, float) - origin) * scale]

    poses = {}
    for k, m in cams.items():
        t = np.eye(4)
        t[:3, :3] = turn @ m[:3, :3]
        t[:3, 3] = move(m[:3, 3])
        poses[k] = t.tolist()
    save_json(props, "placed.json", dict(
        width=data["width"], height=data["height"], frames=n,
        f_px=data["f_px"], k=data["k"], cameras=poses,
        feet=[move(f) for f in feet], other=[move(f) for f in other]))
    off = np.abs((pts[index] - centre) @ normal).max() * scale * 1000
    tall = float(np.median(heights)) * scale
    return (f"floor from {len(index)} crosses, flat to {off:.0f} mm, "
            f"actor {tall:.2f} m tall")


# ---------------------------------------------------------------- step 4

def corridorkey():
    """The CorridorKey add-on: the enabled one, else the installed files of
    another Blender version, loaded for this session only."""
    for package in ("bl_ext.user_default.corridorkey", "corridorkey"):
        try:
            node = importlib.import_module(package + ".node")
            ops = importlib.import_module(package + ".operators")
            if hasattr(bpy.types.Scene, "bl_rna") and package in sys.modules:
                return node, ops
        except Exception:
            continue
    base = os.path.dirname(bpy.utils.resource_path("USER"))
    for path in sorted(glob.glob(os.path.join(
            base, "*", "extensions", "user_default", "corridorkey")),
            reverse=True):
        try:
            sys.path.insert(0, os.path.dirname(path))
            package = importlib.import_module("corridorkey")
            package.register()
            return (importlib.import_module("corridorkey.node"),
                    importlib.import_module("corridorkey.operators"))
        except Exception as error:
            print("Film Kit: CorridorKey did not load:", error)
        finally:
            sys.path.remove(os.path.dirname(path))
    raise StepError("CorridorKey not found. Install it in Blender first")


def _key_frames(props):
    """Frames of the newest finished CorridorKey render."""
    runs = glob.glob(os.path.join(folder(props, "key"), "Render *"))
    runs.sort(key=lambda p: int(p.rsplit(" ", 1)[1]))
    return sorted(glob.glob(os.path.join(runs[-1], "*.exr"))) if runs else []


def step_key(context, props):
    """Key the plate with CorridorKey, guided by the rough mask."""
    n = need_plate(props)
    node_mod, ops_mod = corridorkey()
    scene = bpy.data.scenes.new("FK_key")
    try:
        scene.frame_start, scene.frame_end = 1, n
        scene.render.fps = props.fps
        tree = bpy.data.node_groups.new("FK_key", "CompositorNodeTree")
        scene.compositing_node_group = tree
        node = node_mod.add_corridorkey_node(tree)
        for slot, kind in ((0, "plate"), (1, "hint")):
            clip = bpy.data.movieclips.load(frame_file(props, kind, 1))
            scene.render.resolution_x, scene.render.resolution_y = clip.size
            source = tree.nodes.new("CompositorNodeMovieClip")
            source.clip = clip
            tree.links.new(source.outputs[0], node.inputs[slot])
        state = node_mod.settings(node)
        state.render_folder = folder(props, "key")
        before = len(glob.glob(os.path.join(folder(props, "key"), "Render *")))
        if not ops_mod.start_render(node, scene):
            raise StepError(f"CorridorKey refused: {state.render_line}")
        quiet, last = time.time(), 0
        while True:
            runs = len(glob.glob(os.path.join(folder(props, "key"),
                                              "Render *")))
            done = len(_key_frames(props)) if runs > before else 0
            if done != last:
                quiet, last = time.time(), done
            if done >= n:
                break
            if time.time() - quiet > 180:
                raise StepError(f"CorridorKey stopped: {state.render_line} "
                                f"{state.runtime_message}")
            if bpy.app.background:
                ops_mod.tick()
                time.sleep(0.5)
            yield done / n, f"CorridorKey: {done} of {n}"
        until = time.time() + 2   # the last file may still be open
        while time.time() < until:
            yield 1.0, "CorridorKey: finishing"
    finally:
        bpy.data.scenes.remove(scene)
    return f"keyed {n} frames"


# ---------------------------------------------------------------- step 5

def step_actor(context, props):
    """Straighten the lens, remove green spill, make the relight pass."""
    data = load_json(props, "placed.json", 3)
    n, w, h = data["frames"], data["width"], data["height"]
    keyed = _key_frames(props)
    if len(keyed) < n:
        raise StepError(f"keying has {len(keyed)} of {n} frames: run step 4")
    u, v = im.Lens(data["f_px"], *data["k"], w, h).source_maps()
    levels = {}

    def one(frame):
        img = read(keyed[frame - 1])
        actor = np.zeros((h, w, 4), np.float32)
        light = np.zeros((h, w, 4), np.float32)
        light[...] = (0.5, 0.5, 0.5, 1)
        ys, xs = np.nonzero(img[..., 3] > 0.004)
        if len(ys):
            hit = ((u > xs.min() - 3) & (u < xs.max() + 3)
                   & (v > ys.min() - 3) & (v < ys.max() + 3))
            ry, rx = np.nonzero(hit.any(1))[0], np.nonzero(hit.any(0))[0]
            box = (slice(max(0, ry[0] - 12), ry[-1] + 13),
                   slice(max(0, rx[0] - 12), rx[-1] + 13))
            part = im.straighten(img, u[box], v[box])
            alpha = np.clip(part[..., 3], 0, 1)
            rgb = im.despill(part[..., :3] / np.maximum(alpha, 1e-3)[..., None])
            rgb = np.clip(rgb, 0, 1) * (alpha > 0.004)[..., None]
            actor[box] = np.concatenate([rgb, alpha[..., None]], -1)
            light[box] = im.relight_pass(rgb, alpha)
            levels[frame] = float(np.median(light[box][..., 2][alpha > 0.9])
                                  if (alpha > 0.9).any() else 0.5)
        write(frame_file(props, "actor", frame), actor)
        write(frame_file(props, "relight", frame), light, 16)

    yield from in_threads(one, range(1, n + 1), "preparing the actor")
    data["level"] = float(np.median(list(levels.values()))) ** 2
    save_json(props, "placed.json", data)
    return f"actor ready, {n} frames"


# ---------------------------------------------------------------- step 6

def _object(name, data, parent, scene):
    old = bpy.data.objects.get(name)
    if old and old.library is None:
        bpy.data.objects.remove(old)
    obj = bpy.data.objects.new(name, data)
    group = scene.collection.children.get("FilmKit_Shot")
    if group is None:
        group = bpy.data.collections.new("FilmKit_Shot")
        scene.collection.children.link(group)
    group.objects.link(obj)
    obj.parent = parent
    return obj


def _card(name, corners):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new()
    for loop, co in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = co
    return mesh


def _picture(nodes, path, frames, data):
    image = bpy.data.images.load(path)
    image.source = "SEQUENCE"
    if data:
        image.colorspace_settings.name = "Non-Color"
    node = nodes.new("ShaderNodeTexImage")
    node.image = image
    node.extension = "CLIP"
    node.image_user.frame_duration = frames
    node.image_user.frame_start = 1
    node.image_user.use_auto_refresh = True
    return node


def _fresh_material(name):
    old = bpy.data.materials.get(name)
    if old and old.library is None:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    return mat, mat.node_tree.nodes, mat.node_tree.links


def _actor_material(props, frames, level):
    """Plate colour lit by the lights of the scene.

    The surface direction comes from the relight pass, so any sun, lamp, sky
    or shadow in the world acts on the actor. Named value nodes are what the
    sliders of the panel change.
    """
    mat, nodes, links = _fresh_material(MATERIAL)

    def math_node(kind, a, b=None):
        node = nodes.new("ShaderNodeMath")
        node.operation = kind
        for i, value in enumerate((a, b)):
            if value is None:
                continue
            if isinstance(value, (int, float)):
                node.inputs[i].default_value = value
            else:
                links.new(value, node.inputs[i])
        return node.outputs[0]

    def value_node(name):
        node = nodes.new("ShaderNodeValue")
        node.name = node.label = name
        return node.outputs[0]

    def scaled(vector, factor):
        node = nodes.new("ShaderNodeVectorMath")
        node.operation = "SCALE"
        links.new(vector, node.inputs[0])
        links.new(factor, node.inputs["Scale"])
        return node.outputs[0]

    plate = _picture(nodes, frame_file(props, "actor", 1), frames, False)
    light = _picture(nodes, frame_file(props, "relight", 1), frames, True)
    split = nodes.new("ShaderNodeSeparateColor")
    links.new(light.outputs[0], split.inputs[0])
    round_ = value_node("roundness")
    x = math_node("MULTIPLY", math_node("MULTIPLY_ADD", split.outputs[0], 2.0),
                  round_)
    y = math_node("MULTIPLY", math_node("MULTIPLY_ADD", split.outputs[1], 2.0),
                  round_)
    for out in (x, y):   # value * 2 - 1
        out.node.inputs[0].links[0].from_node.inputs[2].default_value = -1.0
    rest = math_node("SUBTRACT", math_node(
        "SUBTRACT", 1.0, math_node("MULTIPLY", x, x)),
        math_node("MULTIPLY", y, y))
    z = math_node("SQRT", math_node("MAXIMUM", rest, 0.0025))
    join = nodes.new("ShaderNodeCombineXYZ")
    for i, out in enumerate((x, y, z)):
        links.new(out, join.inputs[i])
    turn = nodes.new("ShaderNodeVectorTransform")
    turn.vector_type = "NORMAL"
    turn.convert_from, turn.convert_to = "OBJECT", "WORLD"
    links.new(join.outputs[0], turn.inputs[0])
    # studio light: (usual level / level here) ^ flatten
    studio = math_node("MAXIMUM",
                       math_node("MULTIPLY", split.outputs[2],
                                 split.outputs[2]), 0.01)
    even = math_node("POWER", math_node("DIVIDE", level, studio),
                     value_node("flatten"))
    even = math_node("MINIMUM", even, 4.0)
    skin = scaled(plate.outputs[0], math_node("MULTIPLY", even,
                                              value_node("brightness")))
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    links.new(skin, diffuse.inputs["Color"])
    links.new(turn.outputs[0], diffuse.inputs["Normal"])
    glow = nodes.new("ShaderNodeEmission")
    links.new(plate.outputs[0], glow.inputs[0])
    mix = nodes.new("ShaderNodeMixShader")
    links.new(value_node("strength"), mix.inputs[0])
    links.new(glow.outputs[0], mix.inputs[1])
    links.new(diffuse.outputs[0], mix.inputs[2])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    cut = nodes.new("ShaderNodeMixShader")
    links.new(plate.outputs[1], cut.inputs[0])
    links.new(clear.outputs[0], cut.inputs[1])
    links.new(mix.outputs[0], cut.inputs[2])
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(cut.outputs[0], out.inputs[0])
    mat.surface_render_method = "DITHERED"
    return mat


def _caster_material(props, frames):
    mat, nodes, links = _fresh_material("FK_Shadow_mat")
    plate = _picture(nodes, frame_file(props, "actor", 1), frames, False)
    clear = nodes.new("ShaderNodeBsdfTransparent")
    solid = nodes.new("ShaderNodeBsdfDiffuse")
    cut = nodes.new("ShaderNodeMixShader")
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(plate.outputs[1], cut.inputs[0])
    links.new(clear.outputs[0], cut.inputs[1])
    links.new(solid.outputs[0], cut.inputs[2])
    links.new(cut.outputs[0], out.inputs[0])
    mat.surface_render_method = "DITHERED"
    return mat


def _contact_material():
    """Soft dark patch under a foot."""
    mat, nodes, links = _fresh_material("FK_Contact_mat")
    where = nodes.new("ShaderNodeTexCoord")
    ball = nodes.new("ShaderNodeTexGradient")
    ball.gradient_type = "SPHERICAL"
    links.new(where.outputs["Object"], ball.inputs[0])
    amount = nodes.new("ShaderNodeValue")
    amount.name = amount.label = "contact"
    power = nodes.new("ShaderNodeMath")
    power.operation = "MULTIPLY"
    links.new(ball.outputs[1], power.inputs[0])
    links.new(amount.outputs[0], power.inputs[1])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    dark = nodes.new("ShaderNodeEmission")
    dark.inputs[0].default_value = (0, 0, 0, 1)
    mix = nodes.new("ShaderNodeMixShader")
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(power.outputs[0], mix.inputs[0])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(dark.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs[0])
    mat.surface_render_method = "BLENDED"
    return mat


def all_objects(scene):
    while scene:
        yield from scene.objects
        scene = scene.background_set


def main_sun(scene):
    suns = [o for o in all_objects(scene)
            if o.type == "LIGHT" and o.data.type == "SUN" and o.data.energy > 0]
    return max(suns, key=lambda o: o.data.energy, default=None)


def step_build(context, props):
    """Put camera and actor into the scene, under one empty."""
    data = load_json(props, "placed.json", 3)
    if "level" not in data:
        raise StepError("run step 5 first")
    n, w, h = data["frames"], data["width"], data["height"]
    scene = context.scene
    world = bpy.path.abspath(props.world) if props.world else ""
    if world and not scene.background_set:
        if not os.path.isfile(world):
            raise StepError("world file not found")
        yield 0.1, "linking the world (Blender waits)"
        with bpy.data.libraries.load(world, link=True) as (src, dst):
            name = props.world_scene or src.scenes[0]
            if name not in src.scenes:
                raise StepError(f"no scene '{name}' in the world file")
            dst.scenes = [name]
        linked = dst.scenes[0]
        scene.background_set = linked
        scene.world = linked.world
        scene.render.engine = linked.render.engine
        for key in ("view_transform", "exposure", "gamma"):
            setattr(scene.view_settings, key,
                    getattr(linked.view_settings, key))
    yield 0.3, "building the shot"
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.fps = props.fps
    scene.frame_start, scene.frame_end = 1, n
    scene.eevee.taa_render_samples = 32

    old = bpy.data.objects.get(SPOT)
    at = old.matrix_world.copy() if old and old.library is None else None
    spot = _object(SPOT, None, None, scene)
    spot.empty_display_type = "ARROWS"
    if at is not None:
        spot.matrix_world = at
    else:
        spot.location = scene.cursor.location
    lens = bpy.data.cameras.new(CAMERA)
    lens.sensor_width = 36
    lens.lens = data["f_px"] / w * 36
    lens.clip_start = 0.05
    lens.clip_end = 1000
    cam = _object(CAMERA, lens, spot, scene)
    scene.camera = cam
    a, b = w / 2 / data["f_px"], h / 2 / data["f_px"]
    mesh = _card(CARD, [(-a, -b, -1), (a, -b, -1), (a, b, -1), (-a, b, -1)])
    card = _object(CARD, mesh, spot, scene)
    mesh.materials.append(_actor_material(props, n, data["level"]))
    # The card cannot shade itself: a second, unseen card makes the shadow.
    card.visible_shadow = False
    shade = _object(CASTER, mesh.copy(), spot, scene)
    shade.data.materials.clear()
    shade.data.materials.append(_caster_material(props, n))
    shade.visible_camera = False
    shade.visible_diffuse = shade.visible_glossy = False
    dark = _contact_material()
    dots = []
    for i in range(2):
        flat = _card(f"{CONTACT}{i}", [(-1, -1, 0), (1, -1, 0), (1, 1, 0),
                                       (-1, 1, 0)])
        flat.materials.append(dark)
        dot = _object(f"{CONTACT}{i}", flat, spot, scene)
        dot.scale = (0.19, 0.19, 0.19)
        dot.visible_shadow = False
        dots.append(dot)

    last = None
    for f in range(1, n + 1):
        pose = data["cameras"].get(str(f))
        if pose is None:
            continue
        place, turn, _ = Matrix(pose).decompose()
        if last and last.dot(turn) < 0:
            turn.negate()
        last = turn.copy()
        foot = Vector(data["feet"][f - 1])
        depth = -(Matrix(pose).inverted() @ foot).z * 0.97
        for obj in (cam, card):
            obj.rotation_mode = "QUATERNION"
            obj.location, obj.rotation_quaternion = place, turn
            obj.keyframe_insert("location", frame=f)
            obj.keyframe_insert("rotation_quaternion", frame=f)
        card.scale = (depth,) * 3
        card.keyframe_insert("scale", frame=f)
        for dot, p in zip(dots, (foot, data["other"][f - 1])):
            seen = p is not None and None not in p
            dot.hide_render = dot.hide_viewport = not seen
            dot.keyframe_insert("hide_render", frame=f)
            dot.keyframe_insert("hide_viewport", frame=f)
            if seen:
                dot.location = Vector(p) + Vector((0, 0, 0.03))
                dot.keyframe_insert("location", frame=f)
        if f % 40 == 0:
            yield 0.3 + 0.6 * f / n, "building the shot"
    apply_look(props, context)
    apply_time(props)
    face_light(scene)
    scene.frame_set(1)
    return ("shot built. Move the empty FK_Spot to place it, then press "
            "Drop to ground")


def face_light(scene):
    """Place the unseen shadow card for the present sun.

    Every point of it slides along the sun direction until half its height is
    left. That keeps the shadow on the ground where it was, but takes the card
    out of the light that reaches the actor. With the sun from the side a flat
    card would throw a line, so it is also turned until the sun meets it at 45
    degrees or less. The four corners are keyed, because this is a shear.
    """
    props = scene.filmkit_shot
    shade, spot = bpy.data.objects.get(CASTER), bpy.data.objects.get(SPOT)
    if not shade or not spot or not props.work:
        return
    path = os.path.join(bpy.path.abspath(props.work), "placed.json")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    bpy.context.view_layer.update()
    sun = main_sun(scene)
    ray = Vector((0, 1, -1))
    if sun:
        ray = (spot.matrix_world.to_3x3().inverted_safe()
                  @ (sun.matrix_world.to_3x3() @ Vector((0, 0, -1))))
    travel = Vector((ray.x, ray.y, 0))
    drop = max(-ray.z, 0.2 * travel.length, 1e-3)   # very low sun: 11 degrees
    slide = travel / drop       # sideways way per metre of height
    travel = travel.normalized() if travel.length > 0.05 else Vector((0, 1, 0))
    frames = sorted(int(k) for k in data["cameras"])
    middle = Matrix(data["cameras"][str(frames[len(frames) // 2])])
    look = middle.to_3x3() @ Vector((0, 0, -1))
    angle = math.atan2(travel.y, travel.x) - math.atan2(look.y, look.x)
    angle = (angle + math.pi / 2) % math.pi - math.pi / 2
    turn = math.copysign(max(0.0, abs(angle) - math.pi / 4), angle)
    mesh = shade.data
    corners = [v.co.copy() for v in bpy.data.objects[CARD].data.vertices]
    shade.animation_data_clear()
    mesh.animation_data_clear()
    shade.matrix_basis = Matrix.Identity(4)
    for f in frames:
        pose, foot = Matrix(data["cameras"][str(f)]), Vector(data["feet"][f - 1])
        depth = -(pose.inverted() @ foot).z
        spin = Matrix.Rotation(turn, 3, "Z")
        for vertex, corner in zip(mesh.vertices, corners):
            p = spin @ (pose @ (corner * depth) - foot)
            p += slide * (0.5 * p.z) + travel * 0.03
            p.z *= 0.5
            vertex.co = p + foot
            vertex.keyframe_insert("co", frame=f)


# ---------------------------------------------------------------- look

def apply_look(props, _context=None):
    for name, keys in ((MATERIAL, ("strength", "flatten", "roundness",
                                   "brightness")),
                       ("FK_Contact_mat", ("contact",))):
        mat = bpy.data.materials.get(name)
        if mat:
            for key in keys:
                node = mat.node_tree.nodes.get(key)
                if node:
                    node.outputs[0].default_value = getattr(props, key)


def apply_time(props, _context=None):
    """Set the hour of a linked world that has a day_night object. Blender
    does not save changes to linked data, so this also runs on file load."""
    if props.world_time < 0:
        return
    for scene in bpy.data.scenes:
        for obj in scene.objects:
            if obj.name == "day_night" and "time" in obj:
                obj["time"] = props.world_time
                obj.update_tag()
    face_light(props.id_data)


@bpy.app.handlers.persistent
def _after_load(_file):
    for scene in bpy.data.scenes:
        if scene.library is None and scene.background_set:
            apply_time(scene.filmkit_shot)


def _choose_footage(self, _context):
    src = bpy.path.abspath(self.footage)
    base = src.rstrip("\\/") if os.path.isdir(src) else src
    if not os.path.isdir(src) and not src.lower().endswith(MOVIES):
        base = os.path.dirname(src)     # one picture of a sequence
    if src:
        name = os.path.splitext(os.path.basename(base))[0]
        self.work = os.path.join(os.path.dirname(base), name + "_filmkit")


class FilmKitShot(PropertyGroup):
    footage: StringProperty(
        name="Footage", subtype="FILE_PATH", update=_choose_footage,
        description="Movie file, or one picture of a picture sequence")
    work: StringProperty(
        name="Shot folder", subtype="DIR_PATH",
        description="All files of this shot go here")
    squeeze: FloatProperty(
        name="Widen", default=1.0, min=0.5, max=2.5,
        description="1 for normal cameras. 1.5 for 1280x1080 plates that must "
                    "become 1920x1080")
    max_width: IntProperty(
        name="Largest width", default=1920, min=640, max=7680,
        description="Wider footage is made smaller, e.g. 4K to 1920")
    fps: IntProperty(name="Frame rate", default=30, min=1, max=240)
    lens: FloatProperty(
        name="Lens (35 mm eq.)", default=24, min=8, max=200,
        description="First guess, the solver improves it. DJI Pocket 3: 20")
    floor_mode: EnumProperty(name="Floor", items=[
        ("auto", "Automatic", "Find the floor crosses"),
        ("selected", "Selected", "Use the crosses selected in the Movie Clip "
                                 "Editor")])
    scale_mode: EnumProperty(name="Size from", items=[
        ("height", "Actor height", "Head to floor, shoes included"),
        ("distance", "Two crosses", "Measured distance between the two "
                                    "selected crosses")])
    actor_height: FloatProperty(name="Height (m)", default=1.75, min=0.3,
                                max=3)
    distance: FloatProperty(name="Distance (m)", default=2.0, min=0.05, max=50)
    world: StringProperty(
        name="World", subtype="FILE_PATH",
        description="The .blend is linked and never changed. Empty: use the "
                    "open scene")
    world_scene: StringProperty(name="World scene", default="")
    world_time: FloatProperty(
        name="World time", default=-1, min=-1, max=24, update=apply_time,
        description="Hour of the day in the village. -1: as saved there")
    strength: FloatProperty(
        name="Relight", default=0.9, min=0, max=1, update=apply_look,
        description="0: studio light. 1: only light of the world")
    flatten: FloatProperty(
        name="Remove studio light", default=0.5, min=0, max=1,
        update=apply_look,
        description="Evens out light and shade that were filmed")
    roundness: FloatProperty(
        name="Roundness", default=0.8, min=0, max=1, update=apply_look,
        description="0: lit like flat paper. 1: lit like a round body")
    brightness: FloatProperty(name="Brightness", default=1.0, min=0.1, max=4,
                              update=apply_look)
    contact: FloatProperty(name="Foot shadow", default=0.5, min=0, max=1,
                           update=apply_look)
    status: StringProperty(default="Choose the footage")
    busy: BoolProperty(default=False)
    progress: FloatProperty(default=0, min=0, max=1)


# ---------------------------------------------------------------- operators

STEPS = {
    "prepare": ("1  Prepare footage", step_prepare),
    "track": ("2  Track camera", step_track),
    "floor": ("3  Find floor", step_floor),
    "key": ("4  Key with CorridorKey", step_key),
    "actor": ("5  Prepare actor", step_actor),
    "build": ("6  Build shot", step_build),
}


class FILMKIT_OT_step(Operator):
    bl_idname = "filmkit.step"
    bl_label = "Film Kit step"
    bl_description = "Run this step"

    step: EnumProperty(items=[(k, v[0], "") for k, v in STEPS.items()])
    _job = _timer = None

    @classmethod
    def poll(cls, context):
        return not context.scene.filmkit_shot.busy

    def _advance(self, props):
        """One piece of work. Returns None while there is more to do."""
        try:
            props.progress, props.status = next(self._job)
            return None
        except StopIteration as end:
            props.status, result = end.value, {"FINISHED"}
        except StepError as error:
            props.status, result = f"Stopped: {error}", {"CANCELLED"}
        except Exception as error:
            import traceback
            traceback.print_exc()
            props.status = f"Failed: {error} (see the system console)"
            result = {"CANCELLED"}
        props.busy, props.progress = False, 0
        print(f"Film Kit {self.step}: {props.status}", flush=True)
        kind = "INFO" if result == {"FINISHED"} else "WARNING"
        self.report({kind}, props.status)
        return result

    def execute(self, context):
        props = context.scene.filmkit_shot
        self._job = STEPS[self.step][1](context, props)
        props.busy = True
        if bpy.app.background:
            while True:
                result = self._advance(props)
                if result:
                    return result
        self._scene = context.scene
        self._timer = context.window_manager.event_timer_add(
            0.05, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        props = self._scene.filmkit_shot
        if event.type == "ESC":
            self._job.close()
            props.busy, props.progress = False, 0
            props.status = "Stopped by you"
            result = {"CANCELLED"}
        elif event.type == "TIMER":
            result = self._advance(props)
        else:
            return {"PASS_THROUGH"}
        for area in context.screen.areas:
            area.tag_redraw()
        if result:
            context.window_manager.event_timer_remove(self._timer)
            return result
        return {"RUNNING_MODAL"}


class FILMKIT_OT_drop(Operator):
    bl_idname = "filmkit.drop"
    bl_label = "Drop to ground"
    bl_description = "Move the shot up or down until the feet touch the ground"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        spot = bpy.data.objects.get(SPOT)
        if spot is None:
            self.report({"WARNING"}, "build the shot first")
            return {"CANCELLED"}
        context.view_layer.update()
        top = spot.matrix_world.translation + Vector((0, 0, 1.2))
        best = None
        for obj in all_objects(context.scene):
            if (obj.type != "MESH" or obj.name.startswith("FK_")
                    or obj.hide_render or not len(obj.data.polygons)):
                continue
            inv = obj.matrix_world.inverted_safe()
            a, d = inv @ top, inv.to_3x3() @ Vector((0, 0, -1))
            lo, hi = Vector(obj.bound_box[0]), Vector(obj.bound_box[6])
            if all(abs(d[i]) > 1e-6 or lo[i] - 0.01 <= a[i] <= hi[i] + 0.01
                   for i in range(3)):
                ok, hit, _, _ = obj.ray_cast(a, d.normalized())
                if ok:
                    z = (obj.matrix_world @ hit).z
                    best = z if best is None else max(best, z)
        props = context.scene.filmkit_shot
        if best is None:
            props.status = "no ground under FK_Spot"
            return {"CANCELLED"}
        spot.location.z += best - spot.matrix_world.translation.z
        props.status = f"feet at height {best:.2f} m"
        face_light(context.scene)
        return {"FINISHED"}


class FILMKIT_OT_light(Operator):
    bl_idname = "filmkit.light"
    bl_label = "Add lamp for actor"
    bl_description = "Add a soft lamp beside the actor. It also lights the world"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        spot = bpy.data.objects.get(SPOT)
        if spot is None:
            self.report({"WARNING"}, "build the shot first")
            return {"CANCELLED"}
        data = bpy.data.lights.new("FK_Lamp", "AREA")
        data.energy, data.size = 60, 0.8
        data.color = (1.0, 0.72, 0.45)
        lamp = bpy.data.objects.new("FK_Lamp", data)
        spot.users_collection[0].objects.link(lamp)
        lamp.parent = spot
        lamp.location = (-1.6, -1.2, 2.0)
        aim = Vector((0, 0, 1.2)) - lamp.location
        lamp.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
        return {"FINISHED"}


class FILMKIT_OT_refresh(Operator):
    bl_idname = "filmkit.refresh"
    bl_label = "Light has changed"
    bl_description = ("Press after you moved the shot, the sun or the time of "
                      "day: puts the shadow card on the right side")

    def execute(self, context):
        face_light(context.scene)
        return {"FINISHED"}


class FILMKIT_OT_output(Operator):
    bl_idname = "filmkit.output"
    bl_label = "Render movie"
    bl_description = "Render the shot to shot.mp4 in the shot folder"

    def execute(self, context):
        scene, props = context.scene, context.scene.filmkit_shot
        if bpy.data.objects.get(CAMERA) is None:
            self.report({"WARNING"}, "build the shot first")
            return {"CANCELLED"}
        r = scene.render
        r.use_sequencer = False
        r.image_settings.media_type = "VIDEO"
        r.image_settings.file_format = "FFMPEG"
        r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
        r.ffmpeg.constant_rate_factor = "HIGH"
        r.use_file_extension = False
        r.filepath = os.path.join(folder(props), "shot.mp4")
        if bpy.app.background:
            bpy.ops.render.render(animation=True)
        else:
            bpy.ops.render.render("INVOKE_DEFAULT", animation=True)
        props.status = f"movie: {r.filepath}"
        return {"FINISHED"}


class VIEW3D_PT_filmkit_shot(Panel):
    bl_label = "Film Kit: green screen to world"
    bl_space_type, bl_region_type = "VIEW_3D", "UI"
    bl_category = "Film Kit"
    bl_order = 0

    def draw(self, context):
        p, layout = context.scene.filmkit_shot, self.layout
        box = layout.box()
        if p.busy:
            box.progress(factor=p.progress, text=p.status)
            box.label(text="Esc stops the step")
        else:
            col = box.column(align=True)
            words, line = p.status.split(), ""
            for word in words:
                if len(line) + len(word) > 38:
                    col.label(text=line)
                    line = ""
                line += word + " "
            col.label(text=line)

        def step(key, *names):
            col = layout.column(align=True)
            for name in names:
                col.prop(p, name)
            col.operator("filmkit.step", text=STEPS[key][0]).step = key

        step("prepare", "footage", "work", "squeeze", "max_width",
             "fps")
        step("track", "lens")
        size = "actor_height" if p.scale_mode == "height" else "distance"
        step("floor", "floor_mode", "scale_mode", size)
        step("key")
        step("actor")
        step("build", "world", "world_scene")
        col = layout.column(align=True)
        col.operator("filmkit.drop")
        layout.label(text="Relight", icon="LIGHT_SUN")
        col = layout.column(align=True)
        for name in ("world_time", "strength", "flatten", "roundness",
                     "brightness", "contact"):
            col.prop(p, name, slider=True)
        row = layout.row(align=True)
        row.operator("filmkit.refresh")
        row.operator("filmkit.light")
        layout.operator("filmkit.output", icon="RENDER_ANIMATION")


CLASSES = (FilmKitShot, FILMKIT_OT_step, FILMKIT_OT_drop, FILMKIT_OT_light,
           FILMKIT_OT_refresh, FILMKIT_OT_output, VIEW3D_PT_filmkit_shot)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.filmkit_shot = PointerProperty(type=FilmKitShot)
    bpy.app.handlers.load_post.append(_after_load)


def unregister():
    if _after_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_after_load)
    del bpy.types.Scene.filmkit_shot
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
