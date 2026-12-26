"""Run TripoSG image-to-3D for a list of jobs in ONE process.

The old cycle invoked `python -m scripts.inference_triposg` once per image, so
every image re-downloaded/checked the weights and reloaded the whole TripoSG
pipeline (DiT + VAE) onto the one GPU. That repeated load is what churned and
exhausted VRAM. This runner loads the pipeline and the RMBG background remover
exactly once, then generates every mesh in the job list.

Job list is JSON: [{"name": ..., "image": ..., "output": ..., "faces": 20000,
"seed": 42, "steps": 50, "guidance": 7.0}, ...]. Per-job keys override the
defaults on the command line.

Usage:
    python tripio_batch.py --jobs jobs.json [--repo X:\tools\triposg]
Writes a result JSON next to the job list and exits 0 if every job succeeded.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True, help="path to the job-list JSON")
    ap.add_argument("--repo", default=r"X:\tools\triposg")
    ap.add_argument("--steps", type=int, default=50)
    ap.add_argument("--guidance", type=float, default=7.0)
    ap.add_argument("--results", default=None, help="result JSON path (default: <jobs>.result.json)")
    args = ap.parse_args()

    jobs_path = os.path.abspath(args.jobs)
    results_path = args.results or (jobs_path + ".result.json")
    with open(jobs_path, "r", encoding="utf-8-sig") as f:  # tolerate a BOM from PowerShell
        jobs = json.load(f)
    if isinstance(jobs, dict):  # a single job, not a list
        jobs = [jobs]

    torch, pipe, rmbg, prepare_image, device = load_pipeline(args.repo)

    results = []
    ok = True
    for i, job in enumerate(jobs):
        name = job.get("name") or os.path.splitext(os.path.basename(job["image"]))[0]
        out = job["output"]
        entry = {"name": name, "image": job["image"], "output": out, "ok": False}
        t0 = time.time()
        try:
            import numpy as np
            img = prepare_image(job["image"], bg_color=np.array([1.0, 1.0, 1.0]), rmbg_net=rmbg)
            outputs = pipe(
                image=img,
                generator=torch.Generator(device=pipe.device).manual_seed(int(job.get("seed", 42))),
                num_inference_steps=int(job.get("steps", args.steps)),
                guidance_scale=float(job.get("guidance", args.guidance)),
            ).samples[0]
            import trimesh
            mesh = trimesh.Trimesh(outputs[0].astype(np.float32), np.ascontiguousarray(outputs[1]))
            faces = int(job.get("faces", 20000))
            if faces > 0:
                mesh = simplify(mesh, faces)
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            mesh.export(out)
            entry.update(ok=True, seconds=round(time.time() - t0, 1))
            print(f"[{i+1}/{len(jobs)}] OK  {name} -> {out} ({entry['seconds']}s)", flush=True)
        except Exception as e:  # keep going; one bad image must not kill the batch
            entry["error"] = f"{type(e).__name__}: {e}"
            entry["seconds"] = round(time.time() - t0, 1)
            ok = False
            print(f"[{i+1}/{len(jobs)}] FAIL {name}: {entry['error']}", flush=True)
            traceback.print_exc()
        finally:
            if device == "cuda":
                torch.cuda.empty_cache()
        results.append(entry)

    with open(results_path, "w", encoding="utf-8") as f:
        json.dump({"all_ok": ok, "results": results}, f, indent=2)
    print(f"batch {'OK' if ok else 'FAILED'}; results -> {results_path}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
