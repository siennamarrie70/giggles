"""What each part of the project needs to start: the website and the cloud's run may import only the packages their own
requirements file installs, and nothing of tools/make (the website isn't even given that folder: .vercelignore).
`imports.py unused`: names imported or set and never used, in every Python file."""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]
PARTS = {"the website": ("requirements.txt", ("app",), True), "the cloud's run": ("requirements-post.txt", ("jobs", "alarm", "shelf"), False)}
SPARE = {"sniffio", "httpx", "httpcore", "h11"}  # (a helper others use only if it happens to be there)


def name_of(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def installed_by(file):
    """The packages `pip install -r file` brings, with everything they need themselves."""
    lines = [re.split(r"#|--hash", line)[0].strip(" \\") for line in (ROOT / file).read_text(encoding="utf-8").splitlines()]
    todo = [Requirement(line) for line in lines if line]
    seen = set()
    while todo:
        r = todo.pop()
        key = (name_of(r.name), tuple(sorted(r.extras)))
        if key in seen:
            continue
        seen.add(key)
        try:
            needs = metadata.requires(r.name) or []
        except metadata.PackageNotFoundError:
            continue
        for need in map(Requirement, needs):
            if not need.marker or any(need.marker.evaluate({"extra": e}) for e in ("", *r.extras)):
                todo.append(need)
    return {name for name, _ in seen}


def look(part):
    file, modules, vercel = PARTS[part]
    probe = f"""
import json, sys
sys.path[:0] = [{str(ROOT / "tools")!r}, {str(ROOT)!r}]
import common
{"; ".join(f"import {m}" for m in modules)}
print("MODS" + json.dumps([sorted({{m.split(".")[0] for m in sys.modules}}), [str(getattr(m, "__file__", "") or "") for m in list(sys.modules.values())]]))
"""
    env = {k: v for k, v in os.environ.items() if not re.search(r"DATABASE|POSTGRES|KEY|TOKEN|SECRET|PASSWORD", k)}
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, cwd=ROOT, timeout=100, env={**env, **({"VERCEL": "1"} if vercel else {})})
    line = next((x for x in out.stdout.splitlines() if x.startswith("MODS")), None)
    if not line:
        return part, [out.stderr[-1500:]]
    mods, files = json.loads(line[4:])
    ours, dists = installed_by(file), metadata.packages_distributions()
    outside = sorted({name_of(d) for m in mods for d in dists.get(m, [])} - ours - SPARE)
    making = sorted(Path(f).name for f in files if Path(f).parent == ROOT / "tools" / "make")
    listed = set(re.findall(r"^([\w.-]+)", (ROOT / file).read_text(encoding="utf-8"), re.M))
    loose = sorted(ours - {name_of(x) for x in listed} - {"colorama"})  # (colorama: only on Windows)
    return part, [f"{x} has no exact version in {file}" for x in loose] + [f"needs {x}, which {file} doesn't install" for x in outside] + [f"loads tools/make/{x}" for x in making]


def unused():
    files = [p for f in (".", "tools", "tools/make", "tools/post", "dashboard", "pages", "tests") for p in (ROOT / f).glob("*.py")]
    said = subprocess.run([sys.executable, "-m", "pyflakes", *map(str, files)], capture_output=True, text=True, encoding="utf-8").stdout.splitlines()
    wrong = []
    for line in said:
        at = re.match(r"(.+?):(\d+):", line)
        if not at or "noqa" not in Path(at[1]).read_text(encoding="utf-8").splitlines()[int(at[2]) - 1]:
            wrong.append(line)
    print("\n".join(wrong) or f"ok   {len(files)} files")
    return bool(wrong)


if __name__ == "__main__":
    if "unused" in sys.argv:
        sys.exit(unused())
    with ThreadPoolExecutor() as pool:
        found = dict(pool.map(look, PARTS))
    for part, wrong in found.items():
        print("ok  " if not wrong else "FAIL", part, *wrong, sep="\n     " if wrong else " ")
    sys.exit(any(found.values()))
