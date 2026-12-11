"""
The seven agents that make the channel's One Habit Away stories (a Short or a long story, each for its turn), in order:

  1 theme       the story's concept (Gemini's, shaped like your example) and its topic
  2 story       your script writer's script, and its moments: the shadow's part in each and the bubbles (speech,
                thoughts, the shadow's whispers)
  3 visuals     the pictures for the script: its storyboard, from your test clips' own places and actions, nothing else
                (agents/visuals.py, agents/storyboard.py)
  4 animator    the film drawn in code from the script and those pictures (a Short upright, a long story wide), the
                long story's thumbnail
  5 reviewer    watches every film; a failed one goes back to the Animator with notes
  6 publisher   uploads what passed to YouTube into its turn: a Short with its Reel, or a long story
  7 analyst     reads the numbers (watch time first) and writes the playbook and each agent's lessons

Every agent learns: the Reviewer's recurring problems become standing fixes and advice, and the Analyst's numbers become
lessons for each agent (agents/base.py lessons_for).

Agents hold the judgment (Gemini prompts and choices); the tools in tools/ do the work. tools/jobs.py runs them on the
posting schedule, and each agent's work is logged in `runs` under its name. Run one on its own with
`python -m agents.<name>` from the project folder.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _path in (ROOT / "tools", ROOT):  # the tools are plain modules in tools/
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

AGENTS = [
    {"key": "theme", "number": 1, "name": "Theme", "role": "The story's concept, and its topic"},
    {"key": "story", "number": 2, "name": "Story", "role": "The script of each Short or long story, the shadow's part and the bubbles"},
    {"key": "visuals", "number": 3, "name": "Visuals", "role": "The pictures for each script, from the test clips' places and actions"},
    {"key": "animator", "number": 4, "name": "Animator", "role": "The film drawn in code: a Short upright, a long story wide"},
    {"key": "reviewer", "number": 5, "name": "Reviewer", "role": "Watches every film; sends failures back to be fixed"},
    {"key": "publisher", "number": 6, "name": "Publisher", "role": "Each video in its slot: a Short with its Reel, or a long story"},
    {"key": "analyst", "number": 7, "name": "Analyst", "role": "Reads watch time, teaches every agent"},
]
