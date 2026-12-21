"""Every check of the project, side by side (about two minutes on a 20-core laptop). Nothing real is touched: a pretend YouTube, Instagram and
GitHub, a sandbox database and a clock that jumps.

    python tests/run_all.py            all of it
    python tests/run_all.py posting    only the parts whose name has that word

  posting    a pretend week with things going wrong, and the posting code's awkward moments
  dashboard  every page and button of the dashboard
  gate       planted faults must be caught, the good Short must pass (it needs .tmp/shorts/earth-second)
  making     the script, the plan, the sound, the animation engine, Red Relief's maps
  code       what each part imports, unused code, the engine's types
To look at the dashboard with a pretend week: python tests/pretend_dashboard.py 8101 week
"""
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
AT_ONCE = max(2, (os.cpu_count() or 4) // 4)  # (more at once is slower: the listening model and ffmpeg fill the memory)
PY = sys.executable
GATE = ("voice1", "voice2", "picture", "words", "good", "glitchy")


def parts():
    yield from ((f"gate {g}", [PY, HERE / "gate.py", g]) for g in GATE)
    yield "making engine", [PY, HERE / "making_kit.py", "engine"]
    yield "posting week", [PY, HERE / "posting_week.py"]
    yield from ((f"posting faults {i}/3", [PY, HERE / "posting_faults.py", f"{i}/3"]) for i in (1, 2, 3))
    yield "dashboard", [PY, HERE / "dashboard_api.py"]
    yield "making logic", [PY, HERE / "making_kit.py", "logic"]
    yield "making sound", [PY, HERE / "making_kit.py", "sound"]
    yield "making maps", [PY, HERE / "maps.py"]
    yield "code imports", [PY, HERE / "imports.py"]
    yield "code unused", [PY, HERE / "imports.py", "unused"]
    yield "code engine types", [shutil.which("node") or "node", ROOT / "motion/node_modules/typescript/bin/tsc", "--noEmit", "-p", ROOT / "motion"]


def run(part):
    name, command = part
    if name.startswith("gate") and not (ROOT / ".tmp/shorts/earth-second/short.mp4").is_file():
        return name, None, 0, ""
    start = time.monotonic()
    out = subprocess.run([str(c) for c in command], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT,
                         env={**os.environ, "PYTHONUTF8": "1"}, timeout=900)
    return name, out.returncode == 0, time.monotonic() - start, out.stdout + out.stderr


if __name__ == "__main__":
    wanted = [p for p in parts() if not sys.argv[1:] or any(w in p[0] for w in sys.argv[1:])]
    bad = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for name, ok, seconds, said in pool.map(run, wanted):
            print(f"{'skip' if ok is None else 'ok  ' if ok else 'FAIL'}  {name:22} {seconds:4.0f} s", flush=True)
            if ok is False:
                bad.append(name)
                print("\n".join("        " + line for line in said.strip().splitlines()[-25:]), flush=True)
    print("\nAll fine." if not bad else f"\nFailed: {', '.join(bad)}")
    sys.exit(bool(bad))
