"""Run TripoSG image-to-3D for a list of jobs in ONE process.

tripio.py starts this; run that instead (guide: TRIPIO.md). The pipeline and
the background remover load once, then every image in the job list is made.

Job list is JSON: [{"name": ..., "image": ..., "output": ..., "faces": 20000,
"seed": 42, "steps": 50, "guidance": 7.0}, ...].

Each step is appended to the events file as one JSON line: ready, start, done.
A mesh is written beside its target and moved into place only when it is
usable, so a failed image never damages an existing file. With --parent the
process ends when that one does, so it cannot keep the GPU on its own.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import traceback


def load_pipeline(repo: str):
    """Import TripoSG + RMBG from the repo and load both models onto the GPU once."""
    sys.path.insert(0, os.path.join(repo, "scripts"))
    sys.path.insert(0, repo)
    os.chdir(repo)  # pretrained_weights/<...> resolve relative to the repo

    import torch
    from huggingface_hub import snapshot_download

    from triposg.pipelines.pipeline_triposg import TripoSGPipeline
    import triposg.schedulers.scheduling_rectified_flow  # noqa: F401  (diffusers 0.43+)
    from image_process import prepare_image
    from briarmbg import BriaRMBG

    trip_dir = os.path.join(repo, "pretrained_weights", "TripoSG")
    rmbg_dir = os.path.join(repo, "pretrained_weights", "RMBG-1.4")
    if not os.path.isdir(trip_dir):
        snapshot_download(repo_id="VAST-AI/TripoSG", local_dir=trip_dir)
    if not os.path.isdir(rmbg_dir):
        snapshot_download(repo_id="briaai/RMBG-1.4", local_dir=rmbg_dir)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    rmbg = BriaRMBG.from_pretrained(rmbg_dir).to(device)
    rmbg.eval()
    pipe = TripoSGPipeline.from_pretrained(trip_dir).to(device, dtype)
    return torch, pipe, rmbg, prepare_image, device


def simplify(mesh, n_faces):
    """Quadric decimation to n_faces, matching inference_triposg.simplify_mesh."""
    import numpy as np
    import pymeshlab
    import trimesh
    if mesh.faces.shape[0] <= n_faces:
        return mesh
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=mesh.vertices, face_matrix=mesh.faces))
    ms.meshing_merge_close_vertices()
    ms.meshing_decimation_quadric_edge_collapse(targetfacenum=n_faces)
    out = ms.current_mesh()
    return trimesh.Trimesh(vertices=out.vertex_matrix(), faces=out.face_matrix())


def make_mesh(job, torch, pipe, rmbg, prepare_image) -> int:
    """One image -> one GLB at job["output"]. Returns the face count; raises when the mesh is unusable."""
    import numpy as np
    import trimesh
    img = prepare_image(job["image"], bg_color=np.array([1.0, 1.0, 1.0]), rmbg_net=rmbg)
    outputs = pipe(
        image=img,
        generator=torch.Generator(device=pipe.device).manual_seed(int(job.get("seed", 42))),
        num_inference_steps=int(job.get("steps", 50)),
        guidance_scale=float(job.get("guidance", 7.0)),
    ).samples[0]
    if outputs[0] is None or len(outputs[0]) == 0:
        raise ValueError("TripoSG made an empty mesh; try another --seed or a clearer reference image")
    mesh = trimesh.Trimesh(outputs[0].astype(np.float32), np.ascontiguousarray(outputs[1]))
    faces = int(job.get("faces", 20000))
    if faces > 0:
        mesh = simplify(mesh, faces)
    if len(mesh.faces) < 50 or not np.isfinite(mesh.vertices).all() or max(mesh.extents) < 1e-3:
        raise ValueError(f"unusable mesh ({len(mesh.faces)} faces); try another --seed or a clearer reference image")
    out = os.path.abspath(job["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = f"{out}.{os.getpid()}.part.glb"
    try:
        mesh.export(tmp)
        for wait in (0.5, 1, 2, 4, 8, None):      # Blender or a virus scanner may hold the old file for a moment
            try:
                os.replace(tmp, out)
                break
            except PermissionError:
                if wait is None:
                    raise
                time.sleep(wait)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return len(mesh.faces)


def exit_with_parent(pid: int) -> None:
    """End this process as soon as process `pid` ends, however it died."""
    import ctypes
    k32 = ctypes.WinDLL("kernel32")
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.WaitForSingleObject.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    handle = k32.OpenProcess(0x00100000, False, pid)

    def watch():
        if handle:
            k32.WaitForSingleObject(handle, 0xFFFFFFFF)
        os._exit(9)
    threading.Thread(target=watch, daemon=True).start()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True, help="path to the job-list JSON")
    ap.add_argument("--events", required=True, help="JSON-lines file that gets one line per step")
    ap.add_argument("--repo", default=r"X:\tools\triposg")
    ap.add_argument("--parent", type=int, default=0, help="exit when this process id ends")
    args = ap.parse_args()
    if args.parent:
        exit_with_parent(args.parent)
    events = os.path.abspath(args.events)

    def tell(event, **fields):
        with open(events, "a", encoding="utf-8") as f:
            f.write(json.dumps({"event": event, **fields}) + "\n")

    with open(args.jobs, "r", encoding="utf-8-sig") as f:
        jobs = json.load(f)
    torch, pipe, rmbg, prepare_image, device = load_pipeline(args.repo)
    if device != "cuda":
        raise SystemExit("CUDA is not available; on the CPU one image would take hours")
    tell("ready")

    ok = True
    for i, job in enumerate(jobs):
        name, t0 = job["name"], time.time()
        tell("start", name=name)
        try:
            faces = make_mesh(job, torch, pipe, rmbg, prepare_image)
            tell("done", name=name, ok=True, faces=faces, seconds=round(time.time() - t0, 1))
            print(f"[{i+1}/{len(jobs)}] OK  {name}", flush=True)
        except Exception as e:  # keep going; one bad image must not kill the batch
            ok = False
            traceback.print_exc()
            tell("done", name=name, ok=False, error=f"{type(e).__name__}: {e}"[:400],
                 seconds=round(time.time() - t0, 1))
            print(f"[{i+1}/{len(jobs)}] FAIL {name}", flush=True)
        finally:
            torch.cuda.empty_cache()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
