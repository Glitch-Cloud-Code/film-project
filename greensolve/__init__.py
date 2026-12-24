"""greensolve: marker-based camera solver for green-screen footage.

Importable as a package once installed (pip install -e .). The
sys.path bootstrap in scripts/ keeps working for Blender's own Python,
which cannot use the installed package.
"""

from .paths import DATA  # noqa: F401  (re-export for scripts)
from .solver import __version__  # noqa: F401