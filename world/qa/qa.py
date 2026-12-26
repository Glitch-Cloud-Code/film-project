"""QA entry point: audit a scene in Blender, then build the sheet.

    python qa.py [--scene village] [--rebuild]

--rebuild rebuilds the scene from source first (village only).
Exit code 1 when new issues are found. Sheet lands in
out/qa/sheet.png; details in report.md / report.json.
"""

import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLENDER = os.environ.get("BLENDER_EXE", r"D:\Blender\blender.exe")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="village")
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--sheet", action="store_true",
                    help="also montage renders into sheet.png")
    args = ap.parse_args()

    if args.rebuild and args.scene == "village":
        subprocess.run([BLENDER, "--background", "--python",
                        os.path.join(ROOT, "build_world.py")], check=True)

    audit = subprocess.run(
        [BLENDER, "--background", "--python", os.path.join(HERE, "qa_audit.py"),
         "--", "--scene", args.scene])
    if audit.returncode == 2:
        return 2
    if args.sheet:
        subprocess.run([sys.executable, os.path.join(HERE, "qa_sheet.py"),
                        "--scene", args.scene], check=True)
    return audit.returncode


if __name__ == "__main__":
    raise SystemExit(main())