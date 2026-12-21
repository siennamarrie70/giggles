"""
A Short's two covers, from one of its own frames:

  cover.jpg  1080x1920  the frame itself (Instagram shows this very moment of the video, the dashboard this picture)
  wide.jpg   1280x720   where YouTube shows a 16:9 picture: the question big on the look's own dark colour, the frame beside it

    frame(video, seconds, out)
    wide(picture, question, palette, out)
"""

import colorsys
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import media
from common import ASSETS_DIR

WIDE = (1280, 720)
SPLIT = 700            # the words' side; the frame takes the rest
FONT = ASSETS_DIR / "fonts" / "ArchivoBlack-Regular.ttf"
MARGIN = 56
INK = (14, 15, 18)
KEEP = "what if"


def frame(video: Path, seconds: float, out: Path) -> Path:
    """The video's picture at that moment, as a JPEG."""
    subprocess.run([media.ffmpeg_exe(), "-y", "-v", "error", "-ss", f"{max(0.0, seconds):.3f}", "-i", str(video), "-frames:v", "1", "-q:v", "3",
                    str(out)], check=True, capture_output=True, timeout=60)
    return out


def _rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))


def accent(palette: list[str]) -> tuple[int, int, int]:
    """The look's loudest colour: bright, full, and best a warm one."""
    def loud(c):
        h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c))
        return s * v * (1.25 if h < 0.2 or h > 0.93 else 1.0)
    colours = [_rgb(c) for c in palette if isinstance(c, str) and len(c) == 7 and c[0] == "#"]
    best = max(colours, key=loud, default=(255, 196, 60))
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in best))
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, s, max(v, 0.9)))


def ground(picture: Image.Image) -> tuple[int, int, int]:
    """A dark colour of the picture's own for the words to stand on."""
    small = picture.convert("RGB").resize((18, 32), Image.BOX)
    r, g, b = (sorted(small.getpixel((x, y))[k] for x in range(18) for y in range(32))[288] / 255 for k in range(3))  # (its usual colour)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, min(1, s * 1.05), min(v, 0.26))) if v > 0.05 else INK


def _wrapped(draw: ImageDraw.ImageDraw, words: list[str], font, width: int) -> list[str] | None:
    lines, line = [], ""
    for w in words:
        if draw.textlength(w, font=font) > width:
            return None
        trial = f"{line} {w}".strip()
        if line and draw.textlength(trial, font=font) > width:
            lines, line = lines + [line], w
        else:
            line = trial
    return lines + [line]


def wide(picture: Path, question: str, palette: list[str], out: Path) -> Path:
    """The 16:9 cover: "WHAT IF" in the look's loudest colour, the rest of the question under it as big as it fits."""
    with Image.open(picture) as image:
        shot = image.convert("RGB")
    back, hot = ground(shot), accent(palette)
    sheet = Image.new("RGB", WIDE, back)
    side = WIDE[0] - SPLIT
    tall = round(shot.height * side / shot.width)
    shot = shot.resize((side, tall), Image.LANCZOS)
    top = min(max(0, round(tall * 0.42 - WIDE[1] / 2)), tall - WIDE[1])  # (the middle of what the look shows, over the captions)
    sheet.paste(shot.crop((0, top, side, top + WIDE[1])), (SPLIT, 0))
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((SPLIT, 0, SPLIT + 7, WIDE[1]), fill=hot)
    text = question.strip().upper()
    rest = text[len(KEEP):].strip() if text.lower().startswith(KEEP) else text
    room, small = SPLIT - 2 * MARGIN, ImageFont.truetype(str(FONT), 62)
    best = None
    for size in range(116, 40, -2):  # (as big as it can be with its lines well filled)
        big = ImageFont.truetype(str(FONT), size)
        lines = _wrapped(draw, rest.split(), big, room)
        if lines and len(lines) * size * 1.08 <= WIDE[1] - 2 * MARGIN - 96:
            full = size * sum(draw.textlength(line, font=big) for line in lines) / len(lines) / room
            best = max(best or (0,), (full, size, lines, big), key=lambda x: x[0])
    _, size, lines, big = best
    height = 96 + len(lines) * size * 1.08
    y = (WIDE[1] - height) / 2
    draw.text((MARGIN, y), KEEP.upper(), font=small, fill=hot)
    for k, line in enumerate(lines):
        draw.text((MARGIN, y + 96 + k * size * 1.08), line, font=big, fill=(250, 250, 248))
    sheet.save(out, quality=90, optimize=True)
    return out
