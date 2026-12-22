"""Data folder layout for every script and test. One source of truth.

Layout under greensolve/data:

  assets/                shared input assets (person.glb)
  layouts/               surveyed set layouts (json files)
  print/                 printable marker sheets
  demo/                  demo pipeline artifacts
  sample_footage/        the real sample clip and derived reports
  synthetic/run_NNN/     generated synthetic solver tests
  test_footage/run_NNN/  generated test-footage generations

Generated test data lives in numbered run folders, run_001, run_002, and
so on. A descriptive suffix may follow the number, for example
run_002_13tag. The highest number is the current run. Scripts resolve the
newest run by default. Pass an explicit run name to target an older
generation.

Usage from a script or test:

  import os, sys
  ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
  sys.path.insert(0, ROOT)
  import paths

  DATA = paths.run_dir("test_footage")            # newest run
  DATA = paths.run_dir("test_footage", "run_001") # one named run
  GLB = paths.asset("person.glb")                 # shared asset
"""

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
DATA = os.path.join(HERE, "data")

_RUN_RE = re.compile(r"^run_(\d+)(?:_.*)?$")


def _run_numbers(kind):
    """Return the sorted run numbers found under data/<kind>."""
    base = os.path.join(DATA, kind)
    numbers = []
    if os.path.isdir(base):
        for name in os.listdir(base):
            match = _RUN_RE.match(name)
            if match and os.path.isdir(os.path.join(base, name)):
                numbers.append(int(match.group(1)))
    return sorted(numbers)


def latest_run(kind):
    """Return the newest run folder under data/<kind>.

    Folders that share the highest run number are ordered by name, so the
    choice is deterministic on every platform. Raises FileNotFoundError
    when the kind has no run folders.
    """
    base = os.path.join(DATA, kind)
    matches = []
    if os.path.isdir(base):
        for name in os.listdir(base):
            match = _RUN_RE.match(name)
            if match and os.path.isdir(os.path.join(base, name)):
                matches.append((int(match.group(1)), name))
    if not matches:
        raise FileNotFoundError(f"no runs under {base}")
    matches.sort()
    return os.path.join(base, matches[-1][1])


def next_run_number(kind):
    """Return the next unused run number for data/<kind>."""
    numbers = _run_numbers(kind)
    return numbers[-1] + 1 if numbers else 1


def run_dir(kind, name=None, create=False, label=""):
    """Resolve one run folder under data/<kind>.

    name: run folder name such as "run_002_13tag". None means the newest.
    create: create the folder when it does not exist yet.
    label: descriptive suffix used only when creating with name None.
    """
    if name is not None:
        path = os.path.join(DATA, kind, name)
        if create:
            os.makedirs(path, exist_ok=True)
        return path
    if create:
        number = next_run_number(kind)
        suffix = f"_{label}" if label else ""
        path = os.path.join(DATA, kind, f"run_{number:03d}{suffix}")
        os.makedirs(path, exist_ok=True)
        return path
    return latest_run(kind)


def asset(name):
    """Return the path of a shared asset under data/assets."""
    return os.path.join(DATA, "assets", name)


def layouts_dir():
    """Return the data/layouts folder that holds surveyed set layouts."""
    return os.path.join(DATA, "layouts")