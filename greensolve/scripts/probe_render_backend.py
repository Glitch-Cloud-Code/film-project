"""Print which render engine branch the test script would take, plus the
Cycles device defaults on this machine."""
import bpy

scene = bpy.context.scene
try:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    picked = "eevee_next"
except TypeError:
    scene.render.engine = "CYCLES"
    picked = "cycles"
print("PICKED", picked)
print("ENGINE_NOW", scene.render.engine)
print("CYCLES_DEVICE_DEFAULT", scene.cycles.device)
print("CYCLES_COMPUTE_TYPE", scene.cycles.compute_device_type)
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for ctype in ("OPTIX", "CUDA"):
        try:
            names = [d.name for d in prefs.get_devices_for_type(ctype)]
        except Exception as exc:
            names = "err: %s" % exc
        print("DEVICES", ctype, names)
except Exception as exc:
    print("CYCLES_PREFS_ERR", exc)