import re
import zipfile

ZIP = (
    r"C:\Program Files\Common Files\OFX\Plugins\CorridorKey2.ofx.bundle"
    r"\Contents\Resources\blender\corridorkey.zip"
)

with zipfile.ZipFile(ZIP) as archive:
    print(archive.read("blender_manifest.toml").decode("utf-8"))
    for name in ("operators.py", "panel.py"):
        text = archive.read(name).decode("utf-8")
        ids = re.findall(r'bl_idname\s*=\s*"([^"]+)"', text)
        print(name, "idnames:", ids)