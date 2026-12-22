import re
import zipfile

ZIP = (
    r"C:\Program Files\Common Files\OFX\Plugins\CorridorKey2.ofx.bundle"
    r"\Contents\Resources\blender\corridorkey.zip"
)

WANTED_FUNCS = ("strip_of", "_upstream", "_data_of", "start_render")

with zipfile.ZipFile(ZIP) as archive:
    for name in archive.namelist():
        if not name.endswith(".py"):
            continue
        text = archive.read(name).decode("utf-8")
        for fname in WANTED_FUNCS:
            for match in re.finditer(
                rf"^def {fname}\(.*?(?:\n\n|\Z)", text, re.MULTILINE | re.DOTALL
            ):
                print(f"===== {name}:{fname} =====")
                print(match.group(0)[:1300])
        if name == "node.py":
            for line_no, line in enumerate(text.splitlines(), 1):
                if "render_folder" in line and ("prop" in line or "=" in line):
                    print(f"===== node.py:{line_no} =====")
                    print(line.strip()[:160])