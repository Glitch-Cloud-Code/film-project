"""Film Kit, cubes in the hands: follow and correct on a small made-up clip
with known positions.

    python -m pytest greensolve/tests/test_filmkit_cubes.py

The first tests need numpy only. The last one makes the clip with OpenCV and
runs filmkit_cubes_in_blender.py in Blender without a window (about a minute).
Set BLENDER to use another blender.exe.
"""

import json
import os
import subprocess
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "..", "blender_addon", "filmkit")
sys.path.insert(0, KIT)
import cube_math as cm  # noqa: E402

BLENDER = os.environ.get(
    "BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
W, H, F, N = 1920, 1080, 1066.7, 24
AWAY = range(14, 18)        # the green cube is not in these frames


def test_cube_is_the_printed_one():
    path = os.path.join(HERE, "..", "data", "layouts", "tag_block.json")
    with open(path, encoding="utf-8") as fh:
        layout = json.load(fh)
    assert (layout["side_mm"], layout["tag_mm"]) == (cm.FACE, cm.TAG)
    for name, (tag, *_) in cm.SIDES.items():
        assert np.allclose(cm.side_points(name, (cm.FACE - cm.TAG) / 2),
                           layout["corners_mm"][str(tag)])


def test_four_corners_give_both_tilts():
    rng, view = np.random.default_rng(1), cm.View(F, W, H)
    for _ in range(100):
        pose = (cm.rot(rng.normal(size=3) * 2),
                np.array([rng.uniform(-150, 150), 0, rng.uniform(300, 900)]))
        side = cm.visible_sides(pose, 0.3)[0]
        found = cm.from_quad(view, view.quad(pose, side), side)
        assert min(cm.distance(p, pose)[1] for p, _ in found) < 0.01


def test_bridge_is_smooth_and_leaves_the_rest():
    move = [cm.entry((cm.rot((0, 0.02 * i, 0)),
                      np.array([4.0 * i, 0.1 * i * i, 500])), 0.9)
            for i in range(20)]
    track = [dict(kind="bridge") if 6 <= i <= 11 else e
             for i, e in enumerate(move)]
    assert cm.rebridge(track) == []
    for i, e in enumerate(track):
        mm, deg = cm.distance(cm.pose_of(e), cm.pose_of(move[i]))
        assert mm < 1 and deg < 0.1
        assert (e == move[i]) != (6 <= i <= 11)
    assert cm.rebridge([dict(kind="bridge")]) == [0]


def truth(name, i):
    if name == "white":
        return (cm.rot((0.35, 0.45 + 0.03 * i, 0.1)) @ np.diag([1., -1, -1]),
                np.array([-95 + 3.0 * i, 20 - 1.5 * i, 480 + 2.0 * i]))
    return (cm.rot((-0.4, -0.5 + 0.025 * i, 0.05)) @ np.diag([1., -1, -1]),
            np.array([70 - 1.0 * i, -30 + 2.0 * i, 520 - 1.0 * i]))


def make_clip(folder):
    """Pictures of two cubes. Returns the first one."""
    cv2 = pytest.importorskip("cv2")
    view, rng = cm.View(F, W, H), np.random.default_rng(0)
    book = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
    back = cv2.GaussianBlur(rng.normal(size=(H, W)), (0, 0), 25)
    back = 90 + 20 * back / np.abs(back).max()
    paper = dict(white=((235, 235, 235), (25, 25, 25)),
                 green=((90, 215, 110), (25, 80, 35)))
    for i in range(N):
        img = np.stack([back * 0.8, back * 1.1, back * 0.7], -1)
        cubes = [c for c in paper if c == "white" or i not in AWAY]
        for name in sorted(cubes, key=lambda c: -truth(c, i)[1][2]):
            pose = truth(name, i)
            for side in cm.visible_sides(pose, 0)[::-1]:
                bits = np.ones((10, 10), np.uint8)
                bits[1:9, 1:9] = cv2.aruco.generateImageMarker(
                    book, cm.SIDES[side][0], 8, borderBits=1) > 128
                tile = np.where(np.kron(bits, np.ones((30, 30)))[..., None]
                                > 0, *paper[name]).astype(np.float32)
                src = np.float32([(0, 0), (300, 0), (300, 300),
                                  (0, 300)]) - 0.5
                quad = view.quad(pose, side).astype(np.float32)
                G = cv2.getPerspectiveTransform(src, quad)
                warped = cv2.warpPerspective(tile, G, (W, H),
                                             flags=cv2.INTER_AREA)
                mask = cv2.warpPerspective(np.ones((300, 300), np.float32),
                                           G, (W, H))[..., None]
                img = img * (1 - mask) + warped * mask
        if 4 <= i <= 9:     # a finger on the white cube
            at = view.corners(truth("white", i)).mean(0).astype(int)
            cv2.ellipse(img, (int(at[0]), int(at[1]) + 40), (22, 60), 20, 0,
                        360, (120, 140, 190), -1)
        img = cv2.GaussianBlur(img, (0, 0), 0.8) + rng.normal(
            0, 2, img.shape)
        cv2.imwrite(os.path.join(folder, f"clip_{i + 1:04d}.png"),
                    np.clip(img, 0, 255).astype(np.uint8))
    true = {c: [[a.tolist() for a in truth(c, i)] for i in range(N)]
            for c in paper}
    with open(os.path.join(folder, "truth.json"), "w") as fh:
        json.dump(dict(true=true, away=list(AWAY), f=F), fh)


@pytest.mark.skipif(not os.path.isfile(BLENDER), reason="Blender not found")
def test_panel_steps_in_blender(tmp_path):
    make_clip(str(tmp_path))
    got = subprocess.run(
        [BLENDER, "--factory-startup", "--background", "--python-exit-code",
         "1", "--python", os.path.join(HERE, "filmkit_cubes_in_blender.py"),
         "--", str(tmp_path)], capture_output=True, text=True, timeout=300)
    assert got.returncode == 0 and "ALL CHECKS DONE" in got.stdout, (
        got.stdout[-3000:] + got.stderr[-3000:])
