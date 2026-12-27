"""tripio.py - make 3D prop meshes from reference images with TripoSG, next to Basalt.

The assistant model (served by Basalt) and TripoSG cannot share the 8 GB GPU.
This tool borrows the GPU from Basalt, makes the meshes, and always gives the
GPU back. Guide for agents: TRIPIO.md.

    python tripio.py check                    look only, changes nothing
    python tripio.py list                     references and which have a mesh
    python tripio.py run veg_potato tool_axe  refs/NAME.png -> gen_NAME.glb
    python tripio.py status                   what the current or last run did
    python tripio.py recover                  give the GPU back to Basalt now

`run` blocks until the meshes are saved AND the assistant model is loaded again.

Exit codes: 0 all good, 1 some meshes failed, 2 bad request (nothing done),
3 the machine is not ready (nothing done), 4 Basalt could not be restored.

How it stays safe when nobody is watching:
    run (waits, prints) -> supervisor (detached) -> worker -> tripio_batch.py
  * run is killed (tool timeout, closed window): the worker stops TripoSG and
    returns the GPU at once, so the agent's next request works.
  * TripoSG hangs or crashes: it is killed and restarted, two tries per image.
  * the worker dies: TripoSG exits with it and the supervisor restores Basalt.
  * Basalt dies: it is started again with the config file it was running.
"""
from __future__ import annotations

import argparse
import ctypes
import difflib
import json
import os
import re
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = Path(os.environ.get("TRIPIO_ASSETS", HERE))
REFS = ASSETS / "refs"
RUN = ASSETS / ".tripio"                       # run files, gitignored
STATE, LOCK, LOG = RUN / "state.json", RUN / "lock", RUN / "run.log"
JOBS, EVENTS, BATCH_LOG = RUN / "jobs.json", RUN / "events.jsonl", RUN / "batch.log"
REPO = Path(os.environ.get("TRIPIO_REPO", r"X:\tools\triposg"))
VENV_PY = Path(os.environ.get("TRIPIO_PYTHON", REPO / ".venv" / "Scripts" / "python.exe"))
BATCH = Path(os.environ.get("TRIPIO_BATCH", HERE / "tripio_batch.py"))

PORT = int(os.environ.get("TRIPIO_PORT", "8090"))
IDLE_WAIT = float(os.environ.get("TRIPIO_IDLE_WAIT", "900"))     # for other requests to finish
START_LIMIT = float(os.environ.get("TRIPIO_START_LIMIT", "900"))  # TripoSG loading its weights
IMAGE_LIMIT = float(os.environ.get("TRIPIO_IMAGE_LIMIT", "2400"))  # one image (slowest seen: 1209 s)
RESTORE_LIMIT = float(os.environ.get("TRIPIO_RESTORE_LIMIT", "900"))
MIN_FREE_MB = int(os.environ.get("TRIPIO_MIN_FREE_MB", "5000"))
TRIES = 2
NO_WINDOW = 0x08000000
NEW_GROUP = 0x00000200
NEW_CONSOLE = 0x00000010


class Problem(Exception):
    """A failure with an exit code and a message the caller can act on."""

    def __init__(self, code: int, text: str):
        super().__init__(text)
        self.code = code


# ---------------------------------------------------------------- small helpers
def log(text: str) -> None:
    try:
        RUN.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:
        pass                                   # logging must never stop a run


def write_json(path: Path, data) -> None:
    """Atomic; retried, because Windows refuses to replace a file someone is reading."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for i in range(50):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 + i * 0.01)
    os.replace(tmp, path)


def read_state() -> dict:
    for _ in range(20):
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            time.sleep(0.05)
    return {}


def update(**fields) -> dict:
    s = read_state()
    s.update(fields, updated=time.time())
    write_json(STATE, s)
    return s


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
_k32.CloseHandle.argtypes = (wintypes.HANDLE,)
_k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4


class Proc:
    """A process held by handle and birth time, so a reused id is never mistaken for it."""

    def __init__(self, pid: int, born: int | None = None):
        self.pid, self.born = pid, 0
        self.handle = _k32.OpenProcess(0x00100000 | 0x1000, False, pid) if pid else None
        if self.handle:
            t = [wintypes.FILETIME() for _ in range(4)]
            if _k32.GetProcessTimes(self.handle, *[ctypes.byref(x) for x in t]):
                self.born = (t[0].dwHighDateTime << 32) | t[0].dwLowDateTime
            if born is not None and born != self.born:
                _k32.CloseHandle(self.handle)
                self.handle = None

    def alive(self) -> bool:
        return bool(self.handle) and _k32.WaitForSingleObject(self.handle, 0) == 0x102

    def kill(self) -> None:
        if self.alive():
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.pid)], capture_output=True,
                           creationflags=NO_WINDOW, timeout=60)


def me() -> dict:
    p = Proc(os.getpid())
    return {"pid": p.pid, "born": p.born}


def known(ident) -> Proc:
    return Proc(ident["pid"], ident["born"]) if ident else Proc(0)


class Lock:
    """One run at a time. The OS drops the lock when its process dies, so it cannot go stale."""

    def __init__(self):
        self.f = None

    def take(self) -> bool:
        import msvcrt
        RUN.mkdir(parents=True, exist_ok=True)
        f = open(LOCK, "a+b")
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            f.close()
            return False
        self.f = f
        return True

    def drop(self) -> None:
        if self.f:
            self.f.close()
            self.f = None


def running() -> bool:
    lock = Lock()
    if lock.take():
        lock.drop()
        return False
    return True


def gpu_mb() -> tuple[int, int] | None:
    """(free, total) in MB."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW).stdout
        free, total = out.strip().splitlines()[0].split(",")
        return int(free), int(total)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def glb_problem(path: Path) -> str | None:
    """Why this file is not a usable mesh, or None when it is one."""
    try:
        data = path.read_bytes()
        magic, version, size = struct.unpack("<4sII", data[:12])
        if magic != b"glTF" or version != 2 or size != len(data):
            return "not a complete GLB file"
        n = struct.unpack("<I", data[12:16])[0]
        acc = json.loads(data[20:20 + n])["accessors"]
        pos = [a for a in acc if a["type"] == "VEC3" and "max" in a]
        if not pos or max(a["count"] for a in pos) < 50:
            return "almost no geometry"
        if max(hi - lo for a in pos for lo, hi in zip(a["min"], a["max"])) < 1e-3:
            return "zero size"
        return None
    except FileNotFoundError:
        return "missing"
    except (OSError, ValueError, KeyError, struct.error) as e:
        return f"unreadable ({type(e).__name__})"


# ------------------------------------------------------------------------ Basalt
def api(method: str, path: str, body=None, timeout: float = 15) -> tuple[int, dict]:
    """(status, json). Status 0 means no answer. Never raises."""
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    key = os.environ.get("BASALT_API_KEY", "").strip()
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as r:
            code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    except (OSError, ValueError) as e:
        return 0, {"error": f"{type(e).__name__}: {e}"}
    try:
        out = json.loads(raw or b"{}")
        return code, out if isinstance(out, dict) else {"value": out}
    except ValueError:
        return code, {}


def health() -> dict | None:
    code, h = api("GET", "/health")
    return h if code and h.get("service") == "basalt" else None


def engine_command() -> dict | None:
    """How the running Basalt server was started, so it can be started again if it dies."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='basalt.exe'\" | "
          "ForEach-Object { $_.CommandLine }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                             text=True, timeout=60, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for line in out.splitlines():
        if "serve.server" not in line:
            continue
        exe = re.search(r'--engine-bin\s+"?(.+?basalt\.exe)', line)
        cfg = re.search(r'--config\s+"?(.+?\.json)', line)
        if exe and cfg and Path(cfg[1]).is_file():
            try:
                port = json.loads(Path(cfg[1]).read_text(encoding="utf-8")).get("server", {}).get("port")
            except (OSError, ValueError):
                port = None
            if port in (None, PORT):
                return {"exe": exe[1], "config": cfg[1], "cwd": str(Path(exe[1]).parent.parent)}
    return None


def borrow_gpu(agent: Proc) -> None:
    """Pause Basalt and unload its model. Raises Problem; the caller restores."""
    end = time.time() + IDLE_WAIT
    while time.time() < end:                   # let running requests finish before refusing new ones
        code, s = api("GET", "/status")
        if code == 200 and not s.get("busy") and not s.get("queued"):
            break
        if not agent.alive():
            raise Problem(1, "the calling command was stopped")
        time.sleep(2)
    else:
        raise Problem(3, f"Basalt stayed busy with other requests for {IDLE_WAIT:.0f} s; nothing was generated")
    update(engine_held=True, phase="unloading the assistant model")     # recorded first: a crash here is recovered
    last = {}
    while time.time() < end + 60:
        code, last = api("POST", "/pause", {"unload": True}, timeout=180)
        if code == 200 and last.get("unload") in ("unloaded", "not loaded"):
            log(f"basalt paused: {last}")
            return
        if code in (400, 401, 403, 404, 501) or last.get("unload") == "unsupported":
            break
        if not agent.alive():
            raise Problem(1, "the calling command was stopped")
        time.sleep(2)
    raise Problem(3, f"Basalt did not release the GPU: {last}")


def restore_engine(state: dict) -> str | None:
    """Resume Basalt and load its model. Returns a problem text, or None when it is ready."""
    end = time.time() + RESTORE_LIMIT
    down_since, restarted, last = None, False, {}
    while time.time() < end:
        h = health()
        if h is None:
            down_since = down_since or time.time()
            cmd = state.get("engine_command")
            if time.time() - down_since > 20 and cmd and not restarted:
                log(f"basalt is gone; starting it again with {cmd['config']}")
                restarted = True
                try:
                    subprocess.Popen([cmd["exe"], "serve", "--config", cmd["config"]], cwd=cmd["cwd"],
                                     creationflags=NEW_CONSOLE | NEW_GROUP, close_fds=True)
                except OSError as e:
                    return f"Basalt stopped and could not be started again: {e}"
            time.sleep(3)
            continue
        down_since = None
        code, last = api("POST", "/wake", {}, timeout=180)
        if code == 200:
            update(engine_held=False)          # requests are accepted again; the rest only saves waiting time
            code, last = api("POST", "/v1/load", {}, timeout=max(30.0, end - time.time()))
            h = health()
            if h and h.get("loaded"):
                log("basalt is ready again")
                return None
        log(f"basalt not ready yet: {code} {last}")
        time.sleep(3)
    return f"Basalt was not ready within {RESTORE_LIMIT:.0f} s (last answer: {last})"


# ------------------------------------------------------------------------ worker
def run_batch(todo: list[dict], agent: Proc, results: dict) -> bool:
    """One TripoSG process over `todo`. Returns whether it got as far as starting an image."""
    write_json(JOBS, todo)
    EVENTS.write_text("", encoding="utf-8")
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    with open(BATCH_LOG, "ab") as out:
        child = subprocess.Popen([str(VENV_PY), str(BATCH), "--jobs", str(JOBS), "--events", str(EVENTS),
                                  "--repo", str(REPO), "--parent", str(os.getpid())],
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=NO_WINDOW)
    proc = Proc(child.pid)
    update(batch={"pid": proc.pid, "born": proc.born})
    started, current, since, seen = False, None, time.time(), 0

    def drain():
        nonlocal started, current, since, seen
        with open(EVENTS, "r", encoding="utf-8") as f:
            f.seek(seen)
            for line in iter(f.readline, ""):
                if not line.endswith("\n"):
                    break                      # half a line; read it next time
                seen = f.tell()
                e = json.loads(line)
                since = time.time()
                if e["event"] == "start":
                    started, current = True, e["name"]
                    results[current]["tries"] += 1
                    update(phase=f"generating {current}", results=results)
                elif e["event"] == "done":
                    r = results[e["name"]]
                    bad = None if e["ok"] else e.get("error", "failed")
                    if e["ok"]:
                        bad = glb_problem(Path(r["output"]))
                    r.update(ok=bad is None, error=bad, seconds=e.get("seconds"))
                    log(f"{e['name']}: {'ok' if bad is None else bad} ({e.get('seconds')} s)")
                    current = None
                    update(results=results)

    try:
        while True:
            code = child.poll()
            drain()
            if code is not None:
                if current:
                    results[current]["error"] = f"TripoSG stopped (exit {code}); see {BATCH_LOG}"
                    log(f"{current}: {results[current]['error']}")
                return started
            if not agent.alive():
                raise Problem(1, "the calling command was stopped, so generation was stopped too")
            limit = IMAGE_LIMIT if started else START_LIMIT
            if time.time() - since > limit:
                what = current or "start-up"
                log(f"{what}: no progress for {limit:.0f} s; stopping TripoSG")
                if current:
                    results[current]["error"] = f"took longer than {limit:.0f} s"
                return started
            time.sleep(1)
    finally:
        proc.kill()
        try:
            child.wait(60)
        except subprocess.TimeoutExpired:
            log("TripoSG did not exit after a kill")
        update(batch=None, results=results)


def generate(state: dict, agent: Proc) -> None:
    results = state["results"]
    if health() is not None:
        update(engine_command=engine_command(), phase="waiting for Basalt to be idle")
        borrow_gpu(agent)
    else:
        log("no Basalt server; using the GPU directly")
    end = time.time() + 90
    while True:                                # the driver frees memory a little after the unload
        gpu = gpu_mb()
        if gpu and gpu[0] >= MIN_FREE_MB:
            break
        if time.time() > end:
            raise Problem(3, f"only {gpu[0] if gpu else '?'} MB of GPU memory is free, {MIN_FREE_MB} needed; "
                             "close other programs that use the GPU (Strata, Blender renders, games)")
        time.sleep(2)
    log(f"gpu free: {gpu[0]} MB")
    update(phase="loading TripoSG")
    false_starts = 0
    while True:
        todo = [r["job"] for r in results.values() if not r["ok"] and r["tries"] < TRIES]
        if not todo:
            return
        if run_batch(todo, agent, results):
            false_starts = 0
        else:
            false_starts += 1
            if false_starts >= 2:
                raise Problem(3, f"TripoSG does not start; see the end of {BATCH_LOG}")


def worker() -> int:
    lock = Lock()
    for _ in range(50):
        if lock.take():
            break
        time.sleep(0.1)
    else:
        return 3
    state = update(worker=me(), phase="starting")
    _k32.SetThreadExecutionState(0x80000001)   # no automatic sleep while this runs
    code, problem = 0, None
    try:
        generate(state, known(state["agent"]))
    except Problem as e:
        code, problem = e.code, str(e)
    except BaseException as e:                 # anything at all: the engine still goes back
        code, problem = 1, f"internal error: {type(e).__name__}: {e}"
    if problem:
        log(f"problem: {problem}")
    finish(code, problem)
    return 0


def finish(code: int, problem: str | None) -> None:
    """Give the GPU back, then record the end of the run."""
    state = read_state()
    engine = None
    if state.get("engine_held"):
        update(phase="loading the assistant model again")
        engine = restore_engine(state)
        if engine:
            log(f"RESTORE FAILED: {engine}")
    results = read_state().get("results", {})
    if code == 0 and any(not r["ok"] for r in results.values()):
        code = 1
    update(phase="finished", finished=True, problem=problem, engine_problem=engine, exit_code=4 if engine else code)


def clean_up(reason: str) -> None:
    """After a worker that died: stop a leftover TripoSG, then restore Basalt."""
    lock = Lock()
    for _ in range(100):
        if lock.take():
            break
        time.sleep(0.1)
    else:
        return                                 # someone else is already at it
    try:
        state = read_state()
        if state.get("finished"):
            return
        log(f"recovering: {reason}")
        known(state.get("batch")).kill()
        finish(1, reason)
    finally:
        lock.drop()


def supervisor() -> int:
    """Outlives the calling command and the worker; its only job is that Basalt comes back."""
    try:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "_worker"], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    finally:
        if not read_state().get("finished"):
            clean_up("the worker process died")
    return 0


# ---------------------------------------------------------------------- commands
def ref_names() -> list[str]:
    return sorted(p.stem for p in REFS.glob("*.png"))


def parse_names(raw: list[str]) -> list[str]:
    names = []
    for part in re.split(r"[,\s]+", " ".join(raw)):
        n = re.sub(r"\.(png|glb)$", "", re.split(r"[\\/]", part.strip("'\"@()"))[-1], flags=re.I)
        n = n[4:] if n.startswith("gen_") else n
        if n and n not in names:
            names.append(n)
    if not names:
        raise Problem(2, "no reference names given; see: python tripio.py list")
    have, bad = ref_names(), []
    for n in names:
        if n not in have:
            near = difflib.get_close_matches(n, have, 3, 0.5)
            bad.append(f"no refs/{n}.png" + (f" (did you mean {', '.join(near)}?)" if near else ""))
        elif (REFS / f"{n}.png").read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            bad.append(f"refs/{n}.png is not a PNG image")
    if bad:
        raise Problem(2, "; ".join(bad) + ". Nothing was generated.")
    return names


def machine_problems() -> list[str]:
    out = []
    for p, what in ((VENV_PY, "the TripoSG Python"), (BATCH, "tripio_batch.py"),
                    (REPO / "pretrained_weights" / "TripoSG", "the TripoSG weights"),
                    (REPO / "pretrained_weights" / "RMBG-1.4", "the background-removal weights")):
        if not p.exists():
            out.append(f"{what} is missing: {p}")
    import shutil
    if shutil.disk_usage(ASSETS).free < 2 * 1024 ** 3:
        out.append("less than 2 GB of disk space is free")
    gpu = gpu_mb()
    if gpu is None:
        out.append("nvidia-smi gives no answer; the GPU driver is not working")
    elif health() is None and gpu[0] < MIN_FREE_MB:
        out.append(f"no Basalt server on port {PORT} and only {gpu[0]} MB of GPU memory is free: another program "
                   "holds the GPU (this tool can only unload Basalt, not Strata)")
    return out


def recover_if_needed() -> None:
    s = read_state()
    if s and not s.get("finished") and not running() and time.time() - s.get("started", 0) > 30:   # not one just starting
        clean_up("an earlier run did not finish")


def cmd_check(_a) -> int:
    probs = machine_problems()
    h, gpu = health(), gpu_mb()
    print(f"basalt: {'not running' if h is None else str(h.get('model')) + (' loaded' if h.get('loaded') else ' not loaded')}")
    print(f"gpu: {f'{gpu[0]} of {gpu[1]} MB free' if gpu else 'no answer'}")
    print(f"a run is active: {'yes' if running() else 'no'}")
    for p in probs:
        print(f"PROBLEM: {p}")
    print("READY" if not probs else "NOT READY")
    return 3 if probs else 0


def cmd_list(_a) -> int:
    for n in ref_names():
        bad = glb_problem(ASSETS / f"gen_{n}.glb")
        print(f"{n}: {'has a mesh' if bad is None else 'no mesh' if bad == 'missing' else 'bad mesh: ' + bad}")
    return 0


def report(s: dict) -> int:
    results = s.get("results", {})
    for n, r in results.items():
        if r["ok"]:
            print(f"OK     {n} -> {r['output']}" + (f" ({r['seconds']} s)" if r.get("seconds") else ""))
        else:
            print(f"FAILED {n}: {r.get('error') or 'not generated'}")
    if not s.get("finished"):
        print(f"RUNNING: {s.get('phase')}")
        return 0
    if s.get("problem"):
        print(f"PROBLEM: {s['problem']}")
    if s.get("engine_problem"):
        print(f"ENGINE PROBLEM: {s['engine_problem']}. Run: python tripio.py recover")
    left = [n for n, r in results.items() if not r["ok"]]
    code = s.get("exit_code", 1)
    print(f"RESULT: {len(results) - len(left)} of {len(results)} meshes ready, exit {code}")
    if left:
        print(f"To retry only the failed ones: python tripio.py run {' '.join(left)}" + (" --force" if s.get("force") else ""))
    return code


def cmd_status(_a) -> int:
    recover_if_needed()
    s = read_state()
    if not s:
        print("no run yet")
        return 0
    report(s)
    return 0


def cmd_recover(_a) -> int:
    if running():
        print("a run is active and will restore Basalt itself; see: python tripio.py status")
        return 0
    recover_if_needed()
    s = read_state()
    if health() is None and not s.get("engine_command"):
        print("Basalt is not running and it is not known how it was started; start it from X:\\Basalt-Ampere")
        return 4
    bad = restore_engine(s)
    print(f"ENGINE PROBLEM: {bad}" if bad else "Basalt is running with its model loaded")
    return 4 if bad else 0


def follow(seen: dict) -> dict:
    """Print progress until the run ends. If worker and supervisor are both gone, recover here."""
    phase, quiet = None, 0
    while True:
        s = read_state()
        for n, r in s.get("results", {}).items():
            now = (r["ok"], r["tries"], r.get("error"))
            if now != seen.get(n) and (r["ok"] or r.get("error")):
                print(f"  {n}: {'ok' if r['ok'] else 'try ' + str(r['tries']) + ' failed: ' + str(r['error'])}", flush=True)
            seen[n] = now
        if s.get("phase") != phase:
            phase = s.get("phase")
            print(f"{time.strftime('%H:%M:%S')} {phase}", flush=True)
        if s.get("finished"):
            return s
        quiet = 0 if running() else quiet + 1
        if quiet > 15:                         # nobody has held the lock for about 30 s
            clean_up("the run disappeared")
            quiet = 0
        time.sleep(2)


def cmd_run(a) -> int:
    names = parse_names(a.names)
    probs = machine_problems()
    if probs:
        raise Problem(3, "; ".join(probs) + ". Nothing was generated.")
    if not 100 <= a.faces <= 200000 or not 5 <= a.steps <= 200:
        raise Problem(2, "--faces must be 100 to 200000 and --steps 5 to 200")
    gate = open(RUN_GATE(), "a+b")
    import msvcrt
    said = False
    while True:                                # one starter at a time; a second caller waits its turn
        try:
            gate.seek(0)
            msvcrt.locking(gate.fileno(), msvcrt.LK_NBLCK, 1)
            if not running():
                break
            gate.seek(0)
            msvcrt.locking(gate.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        if not said:
            print("another run is active; waiting for it to finish", flush=True)
            said = True
        time.sleep(3)
    recover_if_needed()

    results = {}
    for n in names:
        out = ASSETS / f"gen_{n}.glb"
        have = glb_problem(out) is None and not a.force
        results[n] = {"ok": have, "tries": 0, "error": None, "output": str(out), "seconds": None,
                      "job": {"name": n, "image": str(REFS / f"{n}.png"), "output": str(out), "faces": a.faces,
                              "seed": a.seed, "steps": a.steps, "guidance": a.guidance}}
        if have:
            print(f"  {n}: already has a mesh, skipped (use --force to make it again)", flush=True)
    todo = sum(not r["ok"] for r in results.values())
    if not todo:
        print("RESULT: nothing to do, exit 0")
        return 0
    for f in (LOG, BATCH_LOG):                 # keep the logs small
        if f.exists() and f.stat().st_size > 5_000_000:
            f.unlink()
    write_json(STATE, {"agent": me(), "phase": "starting", "finished": False, "engine_held": False, "force": a.force,
                       "started": time.time(), "results": results})
    log(f"--- run: {' '.join(names)}")
    print(f"generating {todo} mesh(es), usually 1 to 5 minutes each. This command must keep running until it "
          "prints RESULT.", flush=True)
    # The middle process exits at once, so the supervisor has no living parent and survives a kill of this process tree.
    subprocess.run([sys.executable, str(Path(__file__).resolve()), "_launch"], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=60)
    s = follow({n: (r["ok"], 0, None) for n, r in results.items()})
    gate.close()
    return report(s)


def RUN_GATE() -> Path:
    RUN.mkdir(parents=True, exist_ok=True)
    return RUN / "gate"


def launch() -> int:
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "_supervise"], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                     creationflags=NO_WINDOW | NEW_GROUP)
    return 0


def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] in ("_launch", "_supervise", "_worker"):
        return {"_launch": launch, "_supervise": supervisor, "_worker": worker}[sys.argv[1]]()
    ap = argparse.ArgumentParser(description="Make prop meshes with TripoSG next to Basalt. Guide: TRIPIO.md")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="make gen_NAME.glb from refs/NAME.png; blocks until done")
    r.add_argument("names", nargs="+", help="reference names, separated by spaces or commas")
    r.add_argument("--faces", type=int, default=20000, help="target face count (default 20000; small props: 3000)")
    r.add_argument("--force", action="store_true", help="make meshes again that already exist")
    r.add_argument("--seed", type=int, default=42, help="another seed gives another shape")
    r.add_argument("--steps", type=int, default=50)
    r.add_argument("--guidance", type=float, default=7.0)
    for name, text in (("check", "test the setup, change nothing"), ("list", "list the references"),
                       ("status", "show the current or last run"), ("recover", "give the GPU back to Basalt")):
        sub.add_parser(name, help=text)
    a = ap.parse_args()
    try:
        return {"run": cmd_run, "check": cmd_check, "list": cmd_list, "status": cmd_status,
                "recover": cmd_recover}[a.cmd](a)
    except Problem as e:
        print(f"PROBLEM: {e}")
        return e.code


if __name__ == "__main__":
    sys.exit(main())
