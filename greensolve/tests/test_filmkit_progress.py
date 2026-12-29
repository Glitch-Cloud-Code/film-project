"""The render bar: counting, time left, and two real renders in Blender.

python -m pytest greensolve/tests/test_filmkit_progress.py
"""

import importlib.util
import json
import os
import subprocess
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.join(HERE, "..", "blender_addon")
BLENDER = os.environ.get(
    "BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")


@pytest.fixture
def progress(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "progress", os.path.join(ADDON, "filmkit", "progress.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FOLDER = str(tmp_path / ".filmkit" / "renders")
    os.makedirs(module.FOLDER)
    return module


def put(progress, number, **values):
    part = dict(name="clip", total=100, done=50, state="running",
                started=900.0, first=1000.0, updated=1098.0)
    part.update(values)
    with open(os.path.join(progress.FOLDER, f"{number}.json"), "w") as f:
        json.dump(part, f)


def test_time_left_and_two_halves(progress):
    put(progress, 1)                                # 2 s a frame, 100 s left
    assert progress.read(1098) == [
        ("clip: 50 of 100, about 2 min left", 0.5, "running")]
    put(progress, 2, done=100, state="done")
    assert progress.read(1098)[0][:2] == (
        "clip: 150 of 200, about 2 min left", 0.75)
    put(progress, 1, done=100, state="done")
    assert progress.read(1098)[0] == (
        "clip: 200 of 200, finished", 1.0, "done")


def test_old_stopped_and_lost(progress):
    put(progress, 1)
    assert progress.read(1098 + 200)[0][2] == "lost"
    assert progress.read(1098 + 700) == []
    put(progress, 1, state="stopped")
    assert progress.read(1100)[0][2] == "stopped"
    # a new run does not count what an earlier one with this name left
    put(progress, 2, started=1200.0, first=1201.0, updated=1202.0, done=2)
    assert progress.read(1203)[0][0].startswith("clip: 2 of 100")


def test_broken_file_is_skipped(progress):
    with open(os.path.join(progress.FOLDER, "9.json"), "w") as f:
        f.write("{")
    assert progress.read() == []


SCENE = """
import bpy, sys
sys.path.insert(0, {addon!r})
import filmkit
filmkit.register()
s = bpy.context.scene
s.render.engine = 'BLENDER_WORKBENCH'
s.render.resolution_x, s.render.resolution_y = 64, 36
s.frame_start, s.frame_end = 1, 6
bpy.ops.wm.save_as_mainfile(filepath={blend!r})
s.render.filepath = {out!r}
bpy.ops.render.render(animation=True)
"""


def blender(home, log, *args):
    env = dict(os.environ, USERPROFILE=str(home), HOME=str(home))
    with open(home / log, "w") as out:       # a pipe nobody reads would block
        return subprocess.Popen([BLENDER, "-b", "--factory-startup",
                                 "--python-exit-code", "1", *args], env=env,
                                stdout=out, stderr=subprocess.STDOUT)


def test_real_renders(progress, tmp_path):
    blend, script = str(tmp_path / "scene.blend"), tmp_path / "s.py"
    script.write_text(SCENE.format(addon=ADDON, blend=blend,
                                   out=str(tmp_path / "a" / "a_")))
    run = blender(tmp_path, "one.log", "--python", str(script))
    assert run.wait(60) == 0, (tmp_path / "one.log").read_text()[-2000:]
    assert progress.read()[0][0] == "scene: 6 of 6, finished"
    # two halves side by side, watched while they run
    halves = [blender(tmp_path, part + ".log", "--python",
                      os.path.join(ADDON, "render_shot.py"), "--", blend,
                      str(tmp_path / "b"), part, "both")
              for part in ("1-30", "31-60")]
    seen = set()
    end = time.time() + 60
    while any(h.poll() is None for h in halves) and time.time() < end:
        seen |= {row[2] for row in progress.read()
                 if row[0].startswith("both")}
        time.sleep(0.02)
    assert [h.returncode for h in halves] == [0, 0], (
        tmp_path / "1-30.log").read_text()[-2000:]
    assert "running" in seen
    assert len(os.listdir(tmp_path / "b")) == 60
    assert ("both: 60 of 60, finished", 1.0, "done") in progress.read()
