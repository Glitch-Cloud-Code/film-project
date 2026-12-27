"""Failure tests for tripio.py: python test_tripio.py   (about a minute, no GPU, no Basalt needed)

Each case runs the real tool against a stand-in Basalt server and a stand-in
TripoSG, in its own temporary folder, and checks that the server always ends
up awake with its model loaded.
"""
import json, os, struct, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent

FAKE_BATCH = r'''
import argparse, ctypes, json, os, struct, sys, threading, time
ap = argparse.ArgumentParser()
for x in ("--jobs", "--events", "--repo"): ap.add_argument(x)
ap.add_argument("--parent", type=int); a = ap.parse_args()
sys.path.insert(0, os.environ["REAL_DIR"])
import tripio_batch; tripio_batch.exit_with_parent(a.parent)
def tell(**e): open(a.events, "a").write(json.dumps(e) + "\n")
def glb(n=100):
    j = json.dumps({"accessors": [{"type": "VEC3", "count": n, "min": [0, 0, 0], "max": [1, 1, 1]}]}).encode()
    return struct.pack("<4sII", b"glTF", 2, 20 + len(j)) + struct.pack("<I4s", len(j), b"JSON") + j
mark = a.jobs + ".pid"; open(mark, "w").write(str(os.getpid()))
if os.environ.get("NO_START"): sys.exit(5)
tell(event="ready")
for job in json.load(open(a.jobs)):
    n = job["name"]; tell(event="start", name=n)
    tried = a.jobs + "." + n; first = not os.path.exists(tried); open(tried, "w").close()
    if n == "slow": time.sleep(8)
    if n == "hang" and first: time.sleep(999)
    if n == "crash" and first: os._exit(77)
    if n == "bad": tell(event="done", name=n, ok=False, error="ValueError: empty", seconds=0); continue
    open(job["output"], "wb").write(b"junk" if n == "junk" else glb())
    tell(event="done", name=n, ok=True, seconds=0.1)
'''


def glb(n=100):
    j = json.dumps({"accessors": [{"type": "VEC3", "count": n, "min": [0, 0, 0], "max": [1, 1, 1]}]}).encode()
    return struct.pack("<4sII", b"glTF", 2, 20 + len(j)) + struct.pack("<I4s", len(j), b"JSON") + j


class Basalt:
    """The parts of Basalt's router the tool relies on (serve/router.py: pause, sleep_control, load)."""

    def __init__(self, port=0):
        self.paused, self.loaded, self.busy_until, self.fail_loads, self.calls = False, True, 0, 0, []
        me = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def out(self, code, obj):
                b = json.dumps(obj).encode()
                self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

            def do_GET(self):
                if self.path == "/health":
                    return self.out(200, {"service": "basalt", "model": "m", "loaded": me.loaded})
                self.out(200, {"busy": time.time() < me.busy_until, "queued": 0})

            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length") or 0)); me.calls.append(self.path)
                if self.path == "/pause":
                    me.paused = True
                    if time.time() < me.busy_until: return self.out(200, {"status": "paused", "unload": "busy"})
                    was, me.loaded = me.loaded, False
                    return self.out(200, {"status": "paused", "unload": "unloaded" if was else "not loaded"})
                if self.path == "/wake":
                    me.paused = False; return self.out(200, {"status": "awake"})
                if me.paused: return self.out(503, {"error": {"message": "paused"}})
                if me.fail_loads > 0: me.fail_loads -= 1; return self.out(503, {"error": {"message": "GpuBusy"}})
                me.loaded = True; self.out(200, {"status": "loaded"})
        self.srv = ThreadingHTTPServer(("127.0.0.1", port), H); self.port = self.srv.server_port
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self): self.srv.shutdown(); self.srv.server_close()
    def fine(self): return self.loaded and not self.paused


class Case:
    def __init__(self, names, **env):
        self.dir = Path(tempfile.mkdtemp(prefix="tripio_test_")); (self.dir / "refs").mkdir()
        for n in names: (self.dir / "refs" / f"{n}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (self.dir / "fake.py").write_text(FAKE_BATCH)
        for w in ("TripoSG", "RMBG-1.4"): (self.dir / "pretrained_weights" / w).mkdir(parents=True)
        self.b = Basalt()
        self.env = dict(os.environ, TRIPIO_ASSETS=str(self.dir), TRIPIO_REPO=str(self.dir), TRIPIO_PYTHON=sys.executable,
                        TRIPIO_BATCH=str(self.dir / "fake.py"), TRIPIO_PORT=str(self.b.port), TRIPIO_MIN_FREE_MB="0",
                        TRIPIO_IMAGE_LIMIT="12", REAL_DIR=str(HERE), PYTHONDONTWRITEBYTECODE="1", **env)

    def start(self, *args):
        return subprocess.Popen([sys.executable, str(HERE / "tripio.py"), *args], env=self.env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)

    def run(self, *args):
        p = self.start(*args); out = p.communicate(timeout=100)[0]; return p.returncode, out

    def state(self):
        for _ in range(20):
            try: return json.loads((self.dir / ".tripio" / "state.json").read_text())
            except (OSError, ValueError): time.sleep(0.05)
        return {}

    def until(self, what, limit=40):
        end = time.time() + limit
        while time.time() < end:
            if what(): return True
            time.sleep(0.2)
        return False

    def generating(self): return self.until(lambda: "generating" in str(self.state().get("phase")))
    def mesh(self, n): p = self.dir / f"gen_{n}.glb"; return p.exists() and p.read_bytes() == glb()

    def batch_gone(self):
        pid = (self.dir / ".tripio" / "jobs.json.pid").read_text()
        return self.until(lambda: pid not in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout.split(), 10)


def kill(pid): subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)


def good_run():
    c = Case(["a", "b"]); code, out = c.run("run", "a, gen_b.glb")
    assert code == 0 and c.mesh("a") and c.mesh("b") and c.b.fine(), out
    assert c.b.calls == ["/pause", "/wake", "/v1/load"], c.b.calls
    code, out = c.run("run", "a", "b"); assert code == 0 and "nothing to do" in out and len(c.b.calls) == 3, out

def typo_touches_nothing():
    c = Case(["apple"]); code, out = c.run("run", "aple"); assert code == 2 and "apple" in out and not c.b.calls, out

def crash_is_retried():
    c = Case(["crash", "b"]); code, out = c.run("run", "crash", "b"); assert code == 0 and c.mesh("crash") and c.mesh("b") and c.b.fine(), out

def hang_is_killed_and_retried():
    c = Case(["hang"]); code, out = c.run("run", "hang"); assert code == 0 and c.mesh("hang") and c.b.fine(), out

def bad_images_do_not_stop_others():
    c = Case(["bad", "junk", "ok"]); code, out = c.run("run", "bad", "junk", "ok")
    assert code == 1 and c.mesh("ok") and "run bad junk" in out and c.b.fine(), out

def triposg_never_starts():
    c = Case(["a"], NO_START="1"); code, out = c.run("run", "a"); assert code == 3 and "does not start" in out and c.b.fine(), out

def caller_killed():
    c = Case(["slow"]); p = c.start("run", "slow"); assert c.generating(); t = time.time(); kill(p.pid)
    assert c.until(c.b.fine, 15), c.state(); took = time.time() - t; assert c.batch_gone(); return f"model back after {took:.1f} s"

def worker_killed():
    c = Case(["slow"]); p = c.start("run", "slow"); assert c.generating(); kill(c.state()["worker"]["pid"])
    out = p.communicate(timeout=60)[0]; assert p.returncode == 1 and c.b.fine() and c.batch_gone(), out

def everything_killed_then_next_run():
    c = Case(["slow", "a"]); p = c.start("run", "slow"); assert c.generating()
    w = c.state()["worker"]["pid"]
    ps = f"(Get-CimInstance Win32_Process -Filter 'ProcessId={w}').ParentProcessId"
    sup = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
    for x in (sup, p.pid, w): kill(x)
    assert not c.b.fine(); s = c.state(); s["started"] = 0; (c.dir / ".tripio" / "state.json").write_text(json.dumps(s))
    code, out = c.run("recover"); assert code == 0 and c.b.fine(), out
    code, out = c.run("run", "a"); assert code == 0 and c.mesh("a") and c.b.fine(), out

def busy_basalt_is_waited_for():
    c = Case(["a"]); c.b.busy_until = time.time() + 8; code, out = c.run("run", "a")
    assert code == 0 and c.b.fine() and c.b.calls.count("/pause") == 1, (out, c.b.calls)

def always_busy_gives_up_cleanly():
    c = Case(["a"], TRIPIO_IDLE_WAIT="6"); c.b.busy_until = time.time() + 999; code, out = c.run("run", "a")
    assert code == 3 and not c.b.paused and not c.b.calls, out

def load_fails_twice():
    c = Case(["a"]); c.b.fail_loads = 2; code, out = c.run("run", "a"); assert code == 0 and c.b.fine(), out

def basalt_dies_and_returns():
    c = Case(["slow"]); p = c.start("run", "slow"); assert c.generating(); port = c.b.port; c.b.close(); time.sleep(14)
    c.b = Basalt(port); c.b.loaded = False; out = p.communicate(timeout=60)[0]; assert p.returncode == 0 and c.b.fine(), out

def basalt_never_returns():
    c = Case(["a"], TRIPIO_RESTORE_LIMIT="12"); p = c.start("run", "a"); assert c.until(lambda: "/pause" in c.b.calls); c.b.close()
    out = p.communicate(timeout=60)[0]; assert p.returncode == 4 and "recover" in out and c.mesh("a"), out

def two_callers():
    c = Case(["slow", "b"]); p = c.start("run", "slow"); assert c.generating(); code, out = c.run("run", "b")
    assert code == 0 and "waiting" in out and c.mesh("b"), out
    out = p.communicate(timeout=30)[0]; assert p.returncode == 0 and c.mesh("slow") and c.b.fine(), out


CASES = [good_run, typo_touches_nothing, crash_is_retried, hang_is_killed_and_retried, bad_images_do_not_stop_others,
         triposg_never_starts, caller_killed, worker_killed, everything_killed_then_next_run, busy_basalt_is_waited_for,
         always_busy_gives_up_cleanly, load_fails_twice, basalt_dies_and_returns, basalt_never_returns, two_callers]

if __name__ == "__main__":
    def one(f):
        try: return f.__name__, True, f() or ""
        except BaseException as e: return f.__name__, False, f"{type(e).__name__}: {e}"
    with ThreadPoolExecutor(5) as ex: res = list(ex.map(one, CASES))
    for n, ok, note in res: print("PASS" if ok else "FAIL", n, note)
    print(f"{sum(r[1] for r in res)} of {len(res)} passed"); sys.exit(not all(r[1] for r in res))
