"""confine.py — the runtime jail: a study's card code never runs in the process that prints its answers.

A card's closed world is its declared inputs, and an argument list is not a wall (audit A12,
Appendix M-P1): imported card code could always `import socket`, write a file or fork. From
2026-12-17 (owner: "runtime confinement") every place that EXECUTES card source runs it in a
forked child instead, and that child carries the wall:

* `resource` limits — CPU seconds and an address-space ceiling, set in the child at once;
* an audit hook that REFUSES: any file opened for writing (a card's answer travels back in
  memory through a pipe, never onto a disk), any read outside the study roots it was given,
  imports of the network / process / escape modules, socket use, and every `os.system`,
  `exec`, `spawn`, `remove`, `rename`, `mkdir`, `fork`… syscall event;
* a wall-clock deadline in the parent: a card that hangs is killed and answers `refused`.

Nothing here needs a card to cooperate: the hook raises inside the card's own call stack, and
the envelope says so in the card's words. Forgetting the jail is impossible by construction —
`enginefolder` only executes card source through this module (gate 25 proves it stays true).
"""
from __future__ import annotations

import os
import pickle
import select
import signal
import sys
import sysconfig
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# modules that are not a card's world, whatever a card says it needs them for.
# `urllib`/`http` deny only the escape-shaped submodules: pandas imports urllib.parse at
# module load, and a jail that breaks the study's own libraries confines nobody — it just lies.
_DENY_NAMES = frozenset({
    "subprocess", "multiprocessing", "ctypes", "pty", "fcntl", "termios",
    "telnetlib", "ftplib", "smtplib", "poplib", "imaplib", "nntplib",
})
_DENY_DOTTED = frozenset({
    "socket", "ssl", "asyncio", "urllib.request", "urllib.robotparser",
    "http.client", "xmlrpc.client", "multiprocessing.connection",
})
# audit events that are outright escapes (writes are handled per-path in the hook)
DENY_EVENTS = frozenset({
    "os.system", "os.exec", "os.spawn", "os.startfile", "os.fork", "os.forkpty",
    "os.remove", "os.rename", "os.replace", "os.mkdir", "os.rmdir", "os.link",
    "os.symlink", "os.truncate", "os.chmod", "os.fchmod", "os.chown", "os.kill",
    "os.utime",
    # use-events, not just imports: even a subprocess/ctypes a FORK inherited cannot be USED
    "subprocess.Popen", "multiprocessing.Process", "ctypes.dlopen",
})
_READ_ROOTS_ALWAYS = tuple(dict.fromkeys((
    str(Path(sys.prefix).resolve()), str(Path(sys.base_prefix).resolve()),
    str(Path(sysconfig.get_paths()["stdlib"]).resolve()),
    str(Path(sysconfig.get_paths()["platstdlib"]).resolve()),
    str(Path(sys.executable).resolve().parent),
    "/usr", "/lib", "/lib64", "/proc", "/sys", "/dev", "/etc",
)))


class _Jail:
    """The child's audit hook. Raises in the card's own frame — every refusal is the card's."""

    def __init__(self, read_roots: list[str]):
        self.reads = [os.path.realpath(p) for p in list(read_roots) + list(_READ_ROOTS_ALWAYS)]
        self.reads = [r for r in dict.fromkeys(self.reads) if r]
        # What the BOOTSTRAP already had loaded when the wall went up (a fork inherits the
        # parent's modules; the calc harness warms its loader on purpose). An import
        # statement for one of these adds no capability the wall did not already face —
        # numpy legitimately pulls ctypes at its own load, and confining the study's own
        # libraries would confine nobody. What a card may not do is LOAD a forbidden module
        # fresh, and what it may never do — with cached modules or without — is USE one:
        # every socket / os.* / subprocess / ctypes.dlopen event below stays refused.
        self.loaded = frozenset(sys.modules)

    def _under(self, p: str) -> bool:
        return any(p == r or p.startswith(r + os.sep) for r in self.reads)

    def __call__(self, event, args):
        if event == "import":
            name = str(args[0])
            if name in self.loaded:
                return
            if name.split(".")[0] in _DENY_NAMES or name in _DENY_DOTTED:
                raise PermissionError(f"confine: importing {name!r} is not a card's tool")
            return
        if event == "open" or event == "os.open":
            try:
                p = os.path.realpath(str(args[0]))
            except Exception:
                raise PermissionError("confine: a card may only name real paths at it")
            if p == "/dev/null":
                return
            mode = args[1] if len(args) > 1 else None
            write = (isinstance(mode, str) and any(c in mode for c in "wxa+")) or \
                    (isinstance(mode, int) and bool(mode & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC)))
            if write:
                raise PermissionError("confine: a card may not write files — its answer travels back in memory, never onto a disk")
            if not self._under(p):
                raise PermissionError(f"confine: reading {p} is outside the study the card was given")
            return
        if event.startswith("socket"):
            raise PermissionError("confine: the network is not a card's world")
        if event in DENY_EVENTS:
            raise PermissionError(f"confine: {event} is not a card's tool")


def install(read_roots=(), warm=()) -> None:
    """Install the jail hook in this process — for harnesses that already fork their own
    child (the browser card runner) and just need the wall inside it.

    `warm` names the modules the HARNESS itself needs (its loader, the study's libraries).
    They are imported while the process is still plain bootstrap — exactly what the exporter
    does before it forks — and the wall then records them as already-loaded: a card may use
    them and must not replace or freshly load a forbidden module around them."""
    import importlib
    for mod in warm:
        try:
            importlib.import_module(str(mod))
        except Exception:
            pass  # the card that actually needs it will hear the honest refusal
    sys.addaudithook(_Jail([str(x) for x in read_roots]))


def _send(pipe: int, obj) -> None:
    payload = pickle.dumps(obj, protocol=4)
    view = memoryview(payload)
    while view:
        n = os.write(pipe, view)
        view = view[n:]


def _child_body(w: int, path: Path, entry: str, ctx, roots: list[str], cpu: int, mem: int) -> None:
    try:
        import resource as _res
        _res.setrlimit(_res.RLIMIT_CPU, (cpu, cpu + 5))
        _res.setrlimit(_res.RLIMIT_AS, (mem, mem))
    except Exception:
        pass
    sys.dont_write_bytecode = True
    sys.addaudithook(_Jail(roots))
    scope: dict = {}
    try:
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), scope)  # noqa: S102 — the card, in jail
    except SyntaxError as exc:
        _send(w, {"kind": "syntax", "msg": f"{type(exc).__name__}: {exc}"})
        return
    except PermissionError as exc:
        _send(w, {"kind": "escape", "msg": str(exc)})
        return
    except Exception as exc:  # noqa: BLE001 — the card's own words, not a traceback
        _send(w, {"kind": "error", "msg": f"{type(exc).__name__}: {str(exc)[:200]}"})
        return
    fn = scope.get(entry)
    if not callable(fn):
        _send(w, {"kind": "noentry", "msg": f"the file defines no {entry}() the run could call"})
        return
    try:
        out = fn(ctx)
    except PermissionError as exc:
        _send(w, {"kind": "escape", "msg": str(exc)})
        return
    except MemoryError:
        _send(w, {"kind": "overload", "msg": "it ran out of the room the run could give it"})
        return
    except Exception as exc:  # noqa: BLE001
        line = traceback.extract_tb(sys.exc_info()[2])
        where = line[-1].name if line else entry
        _send(w, {"kind": "error", "msg": f"{type(exc).__name__} in {where}(): {str(exc)[:200]}"})
        return
    try:
        _send(w, {"kind": "ok", "value": out})
    except Exception as exc:  # noqa: BLE001
        _send(w, {"kind": "unsendable", "msg": f"it returned something that cannot leave the child: {type(exc).__name__}"})


def run_card_file(path, entry: str, ctx, extra_roots=(), wall: float = 180.0,
                  cpu: int = 120, mem_mb: int = 4096) -> dict:
    """Execute `path`'s `entry(ctx)` in a confined fork child; return an envelope dict.

    Envelopes: {"kind":"ok","value":…} or {"kind": syntax|escape|error|noentry|overload|
    unsendable|timeout|died|oom, "msg": str}. The parent never executes card source itself.
    """
    path = Path(path)
    r_fd, w_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r_fd)
        try:
            _child_body(w_fd, path, entry, ctx, [str(x) for x in extra_roots] + [str(ROOT)], cpu, mem_mb * 2**20)
        except BaseException:  # noqa: BLE001 — the child answers in words, never a traceback dump
            try:
                _send(w_fd, {"kind": "died", "msg": "the confined child could not start"})
            except Exception:
                pass
        os._exit(0)
    os.close(w_fd)
    data = bytearray()
    deadline = time.monotonic() + wall
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            os.close(r_fd)
            return {"kind": "timeout", "msg": f"it ran over its {int(wall)}-second wall clock"}
        ready, _, _ = select.select([r_fd], [], [], min(0.5, left))
        if ready:
            chunk = os.read(r_fd, 1 << 20)
            if not chunk:
                break
            data.extend(chunk)
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass
    os.close(r_fd)
    if not data:
        return {"kind": "oom", "msg": "the confined child died before it could answer — "
                                      "it asked for more room than the run could give it"}
    try:
        return pickle.loads(bytes(data))
    except Exception as exc:  # noqa: BLE001
        return {"kind": "died", "msg": f"the confined child's answer did not survive the pipe: {type(exc).__name__}"}
