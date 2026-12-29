"""Film Kit: green-screen footage to a relit actor in a Blender world.

shot.py holds the numbered steps and the relighting, imaging.py the maths.
cubes.py follows printed tag cubes and lets the user correct them, with
cube_math.py (geometry) and cube_follow.py (runs outside Blender).
progress.py draws the bar of running renders.
This file keeps the older single tools (panel "Film Kit: single tools").

Install into the Blender addons folder, enable it, then open the N sidebar in
the 3D view and find the Film Kit panel.
"""

import glob
import importlib
import math
import os
import re

import bpy
from bpy.props import EnumProperty, PointerProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup

from . import shot

bl_info = {
    "name": "Film Kit",
    "author": "film-project",
    "version": (2, 2, 0),
    "blender": (5, 2, 0),
    "location": "3D View > N panel > Film Kit",
    "description": "Green-screen footage to a relit actor in a 3D world",
    "category": "Import-Export",
}


def _set_status(context, message):
    context.scene.filmkit.status = message


def _load_image(path):
    if not os.path.isfile(path):
        return None
    return bpy.data.images.load(path, check_existing=True)


def _add_image_plane(name, path, alpha, sequence=False):
    image = _load_image(path)
    if image is None:
        return None
    if sequence:
        image.source = "SEQUENCE"
    width, height = image.size
    aspect = float(width) / float(height) if height else 1.0
    if os.path.splitext(path)[1].lower() in (".mp4", ".mov", ".mkv", ".exr"):
        try:
            image.source = "MOVIE" if image.size[0] else image.source
        except Exception:
            pass
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0.0, 0.0, 0.0),
                                     rotation=(math.pi / 2.0, 0.0, 0.0))
    obj = bpy.context.object
    obj.name = name
    if aspect >= 1.0:
        obj.scale = (aspect, 1.0, 1.0)
    else:
        obj.scale = (1.0, 1.0 / aspect, 1.0)
    material = bpy.data.materials.new(name + "_mat")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    material.node_tree.links.new(
        texture.outputs["Color"],
        nodes["Principled BSDF"].inputs["Base Color"],
    )
    if alpha:
        try:
            material.surface_render_method = "BLENDED"
        except Exception:
            material.blend_method = "BLEND"
    obj.data.materials.append(material)
    return obj


def _corridorkey_modules():
    for package in ("bl_ext.user_default.corridorkey", "corridorkey"):
        try:
            node_mod = importlib.import_module(package + ".node")
            ops_mod = importlib.import_module(package + ".operators")
            return node_mod, ops_mod
        except Exception:
            continue
    return None, None


def _scene_compositor_tree(scene):
    scene.use_nodes = True
    tree = getattr(scene, "compositing_node_group", None)
    if tree is None:
        tree = getattr(scene, "node_tree", None)
    if tree is None:
        tree = bpy.data.node_groups.new("Compositor NodeTree",
                                        "CompositorNodeTree")
        if hasattr(scene, "compositing_node_group"):
            scene.compositing_node_group = tree
        else:
            scene.node_tree = tree
    return tree


def _latest_render_frame(folder):
    renders = []
    for name in os.listdir(folder):
        full = os.path.join(folder, name)
        match = re.fullmatch(r"Render (\d+)", name)
        if match and os.path.isdir(full):
            renders.append((int(match.group(1)), full))
    latest = max(renders)[1] if renders else folder
    frames = sorted(
        glob.glob(os.path.join(latest, "*.exr"))
        + glob.glob(os.path.join(latest, "*.png"))
    )
    return frames[0] if frames else None


class FilmKitProps(PropertyGroup):
    footage: StringProperty(subtype="FILE_PATH", name="Footage")
    keyed: StringProperty(subtype="FILE_PATH", name="Keyed result")
    blend: StringProperty(subtype="FILE_PATH", name="Blend file")
    scene_mode: EnumProperty(
        name="Scene",
        items=[("current", "Current scene", "Use the open Blender scene"),
               ("file", "File path", "Open a scene from a .blend file")],
        default="current",
    )
    status: StringProperty(name="Status", default="")


class FilmKitImportFootage(Operator):
    bl_idname = "filmkit.import_footage"
    bl_label = "Import footage as object"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.filmkit
        obj = _add_image_plane("footage_plane", props.footage, alpha=False)
        if obj is None:
            _set_status(context, f"missing footage file: {props.footage}")
            return {"CANCELLED"}
        _set_status(context, f"added {obj.name} to the scene")
        return {"FINISHED"}


class FilmKitAddKeyed(Operator):
    bl_idname = "filmkit.add_keyed"
    bl_label = "Add keyed result as object"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.filmkit
        path = props.keyed
        sequence = False
        if os.path.isdir(path):
            frame = _latest_render_frame(path)
            if frame is None:
                _set_status(context, f"no rendered frames found in {path}")
                return {"CANCELLED"}
            path = frame
            sequence = True
        obj = _add_image_plane("keyed_plane", path, alpha=True,
                               sequence=sequence)
        if obj is None:
            _set_status(context, f"missing keyed file: {props.keyed}")
            return {"CANCELLED"}
        _set_status(context, f"added {obj.name} with alpha to the scene")
        return {"FINISHED"}


class FilmKitOpenScene(Operator):
    bl_idname = "filmkit.open_scene"
    bl_label = "Open scene from path"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.filmkit
        if not os.path.isfile(props.blend):
            _set_status(context, f"missing blend file: {props.blend}")
            return {"CANCELLED"}
        bpy.ops.wm.open_mainfile(filepath=props.blend)
        _set_status(context, f"opened {props.blend}")
        return {"FINISHED"}


class FilmKitLaunchCorridorKey(Operator):
    bl_idname = "filmkit.launch_corridorkey"
    bl_label = "Launch CorridorKey"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.filmkit
        node_mod, ops_mod = _corridorkey_modules()
        if node_mod is None:
            _set_status(
                context,
                "CorridorKey extension not loaded. Use Blender 5.x with the "
                "CorridorKey extension installed, then press this button again.",
            )
            return {"CANCELLED"}
        if not props.footage or not os.path.isfile(props.footage):
            _set_status(context, "pick a footage file first")
            return {"CANCELLED"}
        scene = context.scene
        tree = _scene_compositor_tree(scene)
        node = node_mod.add_corridorkey_node(tree)
        extension = os.path.splitext(props.footage)[1].lower()
        if extension in (".mp4", ".mov", ".mxf"):
            clip = bpy.data.movieclips.load(props.footage, check_existing=True)
            source = tree.nodes.new("CompositorNodeMovieClip")
            source.clip = clip
        else:
            image = bpy.data.images.load(props.footage, check_existing=True)
            source = tree.nodes.new("CompositorNodeImage")
            source.image = image
        tree.links.new(source.outputs[0], node.inputs[0])
        out_dir = os.path.join(os.path.dirname(props.footage) or ".",
                               "corridorkey_out")
        os.makedirs(out_dir, exist_ok=True)
        state = node_mod.settings(node)
        state.render_folder = out_dir
        if not ops_mod.start_render(node, scene):
            _set_status(
                context,
                "CorridorKey refused the render. Open the compositor and read "
                "the CorridorKey node's Render line.",
            )
            return {"CANCELLED"}
        props.keyed = out_dir
        _set_status(
            context,
            "CorridorKey render started. When it finishes, press "
            "Add keyed result as object.",
        )
        return {"FINISHED"}


class VIEW3D_PT_filmkit(Panel):
    bl_label = "Film Kit: single tools"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Film Kit"
    bl_order = 10
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        props = context.scene.filmkit
        layout = self.layout
        layout.label(text="Footage:")
        layout.prop(props, "footage", text="")
        layout.operator("filmkit.import_footage")
        layout.separator()
        layout.label(text="Scene:")
        layout.prop(props, "scene_mode", expand=True)
        layout.prop(props, "blend", text="")
        layout.operator("filmkit.open_scene")
        layout.separator()
        layout.label(text="Keyed result:")
        layout.prop(props, "keyed", text="")
        layout.operator("filmkit.add_keyed")
        layout.operator("filmkit.launch_corridorkey")
        box = layout.box()
        box.label(text="Status:", icon="INFO")
        box.label(text=props.status or "ready")


classes = (
    FilmKitProps,
    FilmKitImportFootage,
    FilmKitAddKeyed,
    FilmKitOpenScene,
    FilmKitLaunchCorridorKey,
    VIEW3D_PT_filmkit,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.filmkit = PointerProperty(type=FilmKitProps)
    shot.register()


def unregister():
    shot.unregister()
    del bpy.types.Scene.filmkit
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
