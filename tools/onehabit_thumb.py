"""
The long stories' thumbnail in the One Habit Away look (1280x720), laid out like your test thumbnails (2026-11-26) and
your reference ("ARE YOU BURNT OUT?": the left changes with the video, the words on the right are always written the same
way): him big on the left in the story's chosen moment, drawn as in the film (his shadow at his shoulder when it's there,
no bubbles, nobody else), the picture darker on the right, the white lead-in on one line, the yellow punch big on two, the
brush underline and the red arrow to him (tools/thumbnail.py's own lettering).

Usage:
    python tools/onehabit_thumb.py story.json 11 "WHY CAN'T" "I STOP?" out.jpg    # shot 11 (1 = the first)
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path[:0] = [str(Path(__file__).resolve().parent)]

import onehabit_board as OB  # noqa: E402

SIZE = (1280, 720)
HEAD_R = 0.182         # his head's radius, a share of the picture's height
HEAD_AT = (0.275, 0.47)  # ...and where it is
SUP = 2                # drawn at twice the size, then shrunk


def make(story: dict, times: list[dict], k: int, lead: str, punch: str, out: Path) -> Path:
    """The thumbnail of shot k (0 = the first) at its strongest moment."""
    import onehabit_film as FM
    import onehabit_rig as R

    plan = OB.plan(story, k, times[k])
    plan["people"] = [p for p in plan["people"] if p["who"] in ("him", "shadow")]
    plan["bubbles"] = []
    plan["still"] = True
    at = OB.best_moment(OB.plan(story, k, times[k]))
    w, h = SIZE
    size = (w * SUP, h * SUP)
    (hx, hy), S = FM.him_at(plan, at, size)
    s = HEAD_R * size[1] / S
    cx = hx + (0.5 - HEAD_AT[0]) * size[0] / s
    cy = hy + (0.5 - HEAD_AT[1]) * size[1] / s
    cy = min(max(cy, size[1] / (2 * s)), FM.H - size[1] / (2 * s))   # (never above the scene's top or below its floor)
    img = FM.frame(plan, at, size, cam=(cx, cy, s))
    xs = np.linspace(0, 1, size[0], dtype=np.float32)
    dim = 1 - 0.62 * np.clip((xs - 0.46) / 0.26, 0, 1)                # (a darker side for the words)
    img = np.clip(img.astype(np.float32) * 1.06 * dim[None, :, None], 0, 255).astype(np.uint8)
    img = cv2.resize(img, SIZE, interpolation=cv2.INTER_AREA)
    px = ((hx - cx) * s + size[0] / 2) / SUP
    py = ((hy - cy) * s + size[1] / 2) / SUP
    r = S * s / SUP
    lead, punch = (lead or "").strip(), (punch or "").strip()
    if not punch:   # (one line of words: all of it the punch)
        lead, punch = "", lead
    img = R.words(img, lead, punch, (px + 1.06 * r, py + 0.55 * r), seed=3)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).save(out, "JPEG", quality=92)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("story", help="a storyboarded story (JSON: the story, or {\"story\": ...})")
    parser.add_argument("shot", type=int, help="the shot (1 = the first)")
    parser.add_argument("lead")
    parser.add_argument("punch")
    parser.add_argument("out")
    args = parser.parse_args()
    import story_film

    data = json.loads(Path(args.story).read_text(encoding="utf-8"))
    story = data.get("story") or data
    k = max(0, min(len(story["shots"]) - 1, args.shot - 1))
    print(make(story, story_film.timeline(story), k, args.lead, args.punch, Path(args.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
