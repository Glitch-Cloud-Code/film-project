import re
import zipfile

ZIP = (
    r"C:\Program Files\Common Files\OFX\Plugins\CorridorKey2.ofx.bundle"
    r"\Contents\Resources\blender\corridorkey.zip"
)

WANTED = ("CORRIDORKEY_OT_add_node", "CORRIDORKEY_OT_render")

with zipfile.ZipFile(ZIP) as archive:
    text = archive.read("operators.py").decode("utf-8")

blocks = re.split(r"(?=^class )", text, flags=re.MULTILINE)
for block in blocks:
    header = block.splitlines()[0] if block else ""
    if any(name in header for name in WANTED):
        print("=" * 70)
        print(block[:2600])