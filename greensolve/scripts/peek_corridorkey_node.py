import re
import zipfile

ZIP = (
    r"C:\Program Files\Common Files\OFX\Plugins\CorridorKey2.ofx.bundle"
    r"\Contents\Resources\blender\corridorkey.zip"
)

PATTERNS = {
    "node.py": r"^def add_corridorkey_node.*?(?:\n\n|\Z)",
    "support.py": r"^def (has_footage|_target|settings)\(.*?(?:\n\n|\Z)",
    "runtime.py": r"^def (has_footage|_target|settings|start_render)\(.*?(?:\n\n|\Z)",
    "node.py|props": r"render_folder|footage",
}

with zipfile.ZipFile(ZIP) as archive:
    for name in archive.namelist():
        if not name.endswith(".py"):
            continue
        text = archive.read(name).decode("utf-8")
        for key, pattern in PATTERNS.items():
            base = key.split("|")[0]
            if base != name:
                continue
            for match in re.finditer(pattern, text, re.MULTILINE | re.DOTALL):
                print(f"===== {name} =====")
                print(match.group(0)[:1500])
    # where does footage come from: search every file for has_footage definition
    for name in archive.namelist():
        if not name.endswith(".py"):
            continue
        text = archive.read(name).decode("utf-8")
        for match in re.finditer(r"^def has_footage\(.*?(?:\n\n|\Z)", text, re.MULTILINE | re.DOTALL):
            print(f"===== {name} has_footage =====")
            print(match.group(0)[:1200])