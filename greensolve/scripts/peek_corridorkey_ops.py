import re
import zipfile

ZIP = (
    r"C:\Program Files\Common Files\OFX\Plugins\CorridorKey2.ofx.bundle"
    r"\Contents\Resources\blender\corridorkey.zip"
)

with zipfile.ZipFile(ZIP) as archive:
    text = archive.read("operators.py").decode("utf-8")

blocks = re.split(r"(?=^class )", text, flags=re.MULTILINE)
for block in blocks:
    if not block.startswith("class "):
        continue
    header = block.splitlines()[0]
    idname = re.search(r'bl_idname\s*=\s*"([^"]+)"', block)
    props = re.findall(r"^\s{4}(\w+)\s*:\s*bpy\.props\.(\w+)\(([^)]*)\)", block, re.MULTILINE)
    if idname:
        print(header)
        print("  idname:", idname.group(1))
        for name, kind, args in props:
            print("  prop:", name, kind, args.strip()[:90])