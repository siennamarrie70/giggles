"""
Agent 3, Visuals (2026-11-24, your plan: an agent between the script writer and the Animator): each story's pictures.

Since 2026-12-01 (your decision: the films are made exactly like your test clips, "nothing less, nothing more") that is
its storyboard (agents/storyboard.py): a shot for every moment, from the clips' own places and actions
(tools/onehabit_words.py), his shadow's form in each, the people round him, the thumbnail. Nothing else is drawn and
nothing new is made; what a moment needed that the clips don't have is listed in story["missing"] (the Studio's Visuals
page adds them up), the closest drawn instead.

(Before, it also made new silhouettes for the silhouette library: tools/visual_recipes.py and git's history have that;
the ones it made stay in the database for the films drawn with them.)

Run it on a written script (the story as agents/story.py writes it):
    python -m agents.visuals script.json --out boarded.json
"""

import argparse
import json
import sys
from pathlib import Path

from agents import storyboard
from agents.base import act, log


def run(story: dict, progress=log) -> dict:
    """The story's pictures (its storyboard): the story, ready for the Animator."""
    what = f"Pictures for “{story.get('title') or story.get('theme') or 'a story'}”"
    return act("visuals", what, _run, story, progress=progress)["story"]


def _run(story: dict, progress=log) -> dict:
    boarded = storyboard.design(story, progress)
    return {"story": boarded, "places": len(boarded["places"]), "shots": len(boarded["shots"]),
            "shadow": sum(1 for s in boarded["shots"] if s.get("role")),
            "missing": [m for m in boarded.get("missing") or []][:12]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("story", help="the written story (JSON: the story, or {\"story\": ...})")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    data = json.loads(Path(args.story).read_text(encoding="utf-8"))
    try:
        boarded = run(data.get("story") or data, progress=print)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    Path(args.out).write_text(json.dumps(boarded, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(boarded['shots'])} shots; missing from the clips: {boarded.get('missing')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
