"""Host facts and process-tree memory (RSS everywhere, PSS on Linux)."""

from __future__ import annotations

import os
import pathlib
import platform
import subprocess
import sys
import time
from importlib import metadata
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent
OUT_DIR = pathlib.Path(os.environ.get("BENCH_OUT_DIR", str(ROOT / "results")))

PACKAGES = ("curl_cffi", "playwright", "camoufox", "selectolax", "html-to-markdown")


def _run(cmd: list[str]) -> str:
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""


def _cpu_model() -> str:
    if sys.platform == "darwin":
        return _run(["sysctl", "-n", "machdep.cpu.brand_string"])
    for line in pathlib.Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return ""


def host_info(rounds: int) -> dict[str, Any]:
    ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    versions = {}
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu": _cpu_model(),
        "cpu_count": os.cpu_count(),
        "ram_gib": round(ram / 1024**3, 1),
        # "1" means this Python is an Intel build translated by Rosetta 2.
        "rosetta_python": _run(["sysctl", "-n", "sysctl.proc_translated"]) == "1",
        "python": platform.python_version(),
        "packages": versions,
        "rounds": rounds,
        "run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def process_tree(root_pid: int) -> list[tuple[int, int]]:
    """(pid, rss_kb) of root_pid and all its descendants."""
    out = _run(["ps", "-axo", "pid=,ppid=,rss="])
    children: dict[int, list[int]] = {}
    rss_kb: dict[int, int] = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 3 or not all(p.isdigit() for p in parts):
            continue
        pid, ppid, rss = (int(p) for p in parts)
        rss_kb[pid] = rss
        children.setdefault(ppid, []).append(pid)
    tree: list[tuple[int, int]] = []
    stack, seen = [root_pid], set()
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        if pid in rss_kb:
            tree.append((pid, rss_kb[pid]))
        stack.extend(children.get(pid, []))
    return tree


def _pss_kb(pid: int) -> int | None:
    path = pathlib.Path(f"/proc/{pid}/smaps_rollup")
    try:
        text = path.read_text()
    except (FileNotFoundError, ProcessLookupError):
        return 0  # exited between the two reads
    except PermissionError:
        text = _run(["sudo", "-n", "cat", str(path)])
        if not text:
            return None
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith("Pss:"):
            return int(line.split()[1])
    return 0


def tree_memory_mib(root_pid: int) -> tuple[float, float | None]:
    """(RSS, PSS) of the process tree. RSS counts pages shared between processes
    once per process; PSS splits them, so it is the fairer number for browsers
    with many processes. PSS is None where the kernel does not report it."""
    tree = process_tree(root_pid)
    rss = round(sum(kb for _, kb in tree) / 1024, 1)
    if not sys.platform.startswith("linux"):
        return rss, None
    pss = [_pss_kb(pid) for pid, _ in tree]
    if not pss or any(p is None for p in pss):
        return rss, None
    return rss, round(sum(p for p in pss if p is not None) / 1024, 1)
