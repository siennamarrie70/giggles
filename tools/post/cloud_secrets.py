"""
Copies keys from .env to the GitHub repository's secrets, so the cloud's runs (GitHub Actions, which post
the Shorts) use the same ones as this computer. The dashboard on this computer does it right after you
connect YouTube or Instagram again (dashboard/api.py), since the cloud has its own copy of the sign-in and
would otherwise keep the old one (seen 2026-10-29).

It uses GitHub's own command-line tool (gh), already signed in on this computer, and passes each
value on its standard input: never on a command line, in a file or in a log. The repository is this
folder's `origin` on GitHub. Only from this computer (Vercel has neither gh nor the right to change
secrets).

Usage:
    python tools/post/cloud_secrets.py INSTAGRAM_ACCESS_TOKEN INSTAGRAM_USER_ID INSTAGRAM_USERNAME
"""

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/: common.py there finds the rest

from common import ON_VERCEL, ROOT, env, program, redact  # noqa: E402

INSTAGRAM = ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID", "INSTAGRAM_USERNAME")
YOUTUBE = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")


class CloudSecretsError(RuntimeError):
    pass


def _gh() -> str:
    exe = program("gh")
    if not exe:
        raise CloudSecretsError("GitHub's tool (gh) isn't installed on this computer")
    return exe


def repository() -> str:
    """owner/name of this folder's GitHub repository (its `origin`)."""
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True,
                             timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        url = ""
    found = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url)
    if not found:
        raise CloudSecretsError("this folder has no GitHub repository (origin)")
    return f"{found[1]}/{found[2]}"


def copy(names=INSTAGRAM) -> dict:
    """Each key in `names` (as .env has it now) set as a secret of the GitHub repository. {"copied": [...],
    "repository": ...}; CloudSecretsError if it couldn't be done (what's copied by then stays copied)."""
    if ON_VERCEL:
        raise CloudSecretsError("only from the dashboard on your computer")
    gh, repo, copied = _gh(), repository(), []
    for name in names:
        value = env(name)
        if not value:
            raise CloudSecretsError(f"{name} is empty in .env")
        done = subprocess.run([gh, "secret", "set", name, "-R", repo], input=value, capture_output=True, text=True,
                              timeout=60)
        if done.returncode != 0:
            raise CloudSecretsError(f"GitHub didn't take {name}: {redact(done.stderr.strip())[-200:] or 'no answer'}"
                                    + (f" (copied before it: {', '.join(copied)})" if copied else ""))
        copied.append(name)
    return {"copied": copied, "repository": repo}


def main() -> int:
    try:
        print(copy(sys.argv[1:] or INSTAGRAM))
    except CloudSecretsError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
