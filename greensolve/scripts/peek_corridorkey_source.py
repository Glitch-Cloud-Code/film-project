import re
import zipfile

ZIP = (
    r"C:\Program Files\Common Files\OFX\Plugins\CorridorKey2.ofx.bundle"
    r"\Contents\Resources\blender\corridorkey.zip"
)

with zipfile.ZipFile(ZIP) as archive:
    names = archive.namelist()
    source = archive.read("source.py").decode("utf-8")
    folder = archive.read("render_folder.py").decode("utf-8")
    support = archive.read("support.py").decode("utf-8")

print("=== source.py (first 90 lines) ===")
print("\n".join(source.splitlines()[:90]))
print("=== render_folder.py (first 60 lines) ===")
print("\n".join(folder.splitlines()[:60]))
print("=== has_footage / _target definitions ===")
for name in ("support.py", "runtime.py", "node.py"):
    text = archive.read(name).decode("utf-8")
    for match in re.finditer(
        r"^def (has_footage|_target|settings)\(.*?(?:\n(?:    .*)?\n)*", text, re.MULTILINE
    ):
        print(f"--- {name} ---")
        print(match.group(0)[:900])