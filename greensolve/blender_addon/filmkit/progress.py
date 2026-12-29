"""Progress bar for renders, also for those of another Blender.

Every render writes a small file into ~/.filmkit/renders, one per process.
Every open Blender with Film Kit reads that folder once a second and draws a
bar in the Film Kit panel, the status bar and the render window. Animations
started in Blender report by themselves. A script that renders frame by frame
calls begin(), step() and end(). Parts of one job (same name) are one bar.
"""

import json
import os
import time

FOLDER = os.path.join(os.path.expanduser("~"), ".filmkit", "renders")
KEEP_DONE = 600         # seconds a finished render stays visible
_job = None             # what this process renders now
_by_script = False
_shown = []             # what the bars show: [(text, factor, state)]
_seen = None


def _save():
    _job["updated"] = time.time()
    path = os.path.join(FOLDER, f"{os.getpid()}.json")
    try:
        os.makedirs(FOLDER, exist_ok=True)
        with open(path + ".new", "w", encoding="utf-8") as f:
            json.dump(_job, f)
        os.replace(path + ".new", path)
    except OSError:
        pass            # somebody reads it just now; the next frame tries again


def _new(name, total):
    now = time.time()
    return dict(name=name, total=max(1, int(total)), done=0, state="running",
                started=now, first=None, updated=now)


def begin(name, total):
    """A script starts to render `total` frames."""
    global _job, _by_script
    _job, _by_script = _new(name, total), True
    _save()


def step():
    """One more frame is finished."""
    _job["done"] += 1
    _job["first"] = _job["first"] or time.time()
    _save()


def end(state="done"):
    """state: done or stopped"""
    global _job, _by_script
    if _job:
        _job["state"] = state
        _save()
    _job, _by_script = None, False


# ------------------------------------------------------------------ reading

def _left(part, now):
    """Seconds this part still needs, None if not known yet."""
    if part["state"] != "running":
        return 0
    if part["done"] < 2:
        return None
    each = (part["updated"] - part["first"]) / (part["done"] - 1)
    return max(0, each * (part["total"] - part["done"])
               - (now - part["updated"]))


def _quiet(part, now):
    each = (part["updated"] - part["started"]) / max(1, part["done"])
    return now - part["updated"] > max(180, 5 * each)


def words(seconds):
    if seconds < 60:
        return "less than a minute left"
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"about {minutes} min left"
    return f"about {minutes // 60} h {minutes % 60:02d} min left"


def read(now=None):
    """[(text, factor, state)], one per job, newest first."""
    now = now or time.time()
    jobs = {}
    try:
        names = [n for n in os.listdir(FOLDER) if n.endswith(".json")]
    except OSError:
        return []
    for name in names:
        try:
            with open(os.path.join(FOLDER, name), encoding="utf-8") as f:
                part = json.load(f)
            if now - part["updated"] < KEEP_DONE:
                jobs.setdefault(part["name"], []).append(part)
        except (OSError, ValueError, KeyError):
            continue
    out = []
    for name, parts in jobs.items():
        if any(p["state"] == "running" for p in parts):
            # drop what is left of an earlier run with the same name
            begun = max(p["started"] for p in parts if p["state"] == "running")
            parts = [p for p in parts if p["state"] == "running"
                     or p["updated"] >= begun]
        done, total = (sum(p[k] for p in parts) for k in ("done", "total"))
        states = [p["state"] for p in parts]
        if "running" in states:
            lost = [p for p in parts if p["state"] == "running"
                    and _quiet(p, now)]
            left = [_left(p, now) for p in parts]
            if lost:
                state, tail = "lost", "no news, was it closed?"
            else:
                state = "running"
                tail = "starting" if None in left else words(max(left))
        elif "stopped" in states:
            state, tail = "stopped", "stopped"
        else:
            state, tail = "done", "finished"
        out.append((max(p["updated"] for p in parts),
                    (f"{name}: {done} of {total}, {tail}",
                     min(1.0, done / total), state)))
    return [row for _, row in sorted(out, key=lambda r: -r[0])]


# ------------------------------------------------------------ inside Blender

ICONS = {"done": "CHECKMARK", "stopped": "CANCEL", "lost": "ERROR"}


def draw_box(layout):
    """The bars for the Film Kit panel."""
    if not _shown:
        return
    box = layout.box()
    box.label(text="Renders", icon="RENDER_ANIMATION")
    for text, factor, state in _shown:
        name, _, rest = text.partition(": ")
        box.label(text=name, icon=ICONS.get(state, "BLANK1"))
        box.progress(factor=factor, text=rest)


def _draw_line(self, context):
    for text, factor, state in _shown:
        if state in ("running", "lost"):
            row = self.layout.row()
            row.ui_units_x = 18
            row.progress(factor=factor, text=text)


def _tick():
    global _shown, _seen
    import bpy
    now = read()
    if now != _seen:
        _shown = _seen = now
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type in {"VIEW_3D", "IMAGE_EDITOR", "CLIP_EDITOR"}:
                    area.tag_redraw()
            # redraws the status bar; a running tool may show its keys there
            if all(o.bl_idname == "RENDER_OT_render"
                   for o in window.modal_operators):
                window.workspace.status_text_set(None)
    return 1.0


def _render_init(scene, *_):
    global _job
    import bpy
    if _by_script:
        return
    path = bpy.data.filepath
    name = os.path.splitext(os.path.basename(path))[0] or "unsaved scene"
    if name in ("shot", "untitled") and path:
        name = os.path.basename(os.path.dirname(path))
    _job = _new(name, len(range(scene.frame_start, scene.frame_end + 1,
                                scene.frame_step)))


def _render_write(scene, *_):
    # comes once for every frame of an animation; a single picture has no bar
    if not _by_script and _job:
        step()


def _render_complete(scene, *_):
    if not _by_script and _job and _job["done"]:
        end()


def _render_cancel(scene, *_):
    if not _by_script and _job and _job["done"]:
        end("stopped")


HANDLERS = {"render_init": _render_init, "render_write": _render_write,
            "render_complete": _render_complete,
            "render_cancel": _render_cancel}


def register():
    import bpy
    for name, function in HANDLERS.items():
        getattr(bpy.app.handlers, name).append(
            bpy.app.handlers.persistent(function))
    if not bpy.app.background:
        bpy.app.timers.register(_tick, first_interval=1.0, persistent=True)
        bpy.types.STATUSBAR_HT_header.append(_draw_line)
        bpy.types.IMAGE_HT_header.append(_draw_line)


def unregister():
    import bpy
    for name, function in HANDLERS.items():
        handlers = getattr(bpy.app.handlers, name)
        if function in handlers:
            handlers.remove(function)
    if not bpy.app.background:
        if bpy.app.timers.is_registered(_tick):
            bpy.app.timers.unregister(_tick)
        bpy.types.STATUSBAR_HT_header.remove(_draw_line)
        bpy.types.IMAGE_HT_header.remove(_draw_line)
