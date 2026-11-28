"""Convert selected TTF glyph sequences to Android VectorDrawable resources."""

from pathlib import Path
import argparse
import re

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont


def safe_name(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def glyph_path(font, cmap, text: str, size: int = 100, margin: int = 8) -> str:
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    tracking = -55
    glyphs = []
    cursor = 0
    for char in text:
        name = cmap[ord(char)]
        glyph = glyph_set[name]
        bounds = BoundsPen(glyph_set)
        glyph.draw(bounds)
        glyphs.append((glyph, cursor, bounds.bounds))
        cursor += hmtx[name][0]
        if char != text[-1]:
            cursor += tracking

    min_x = min(bounds[0] + offset for _, offset, bounds in glyphs)
    max_x = max(bounds[2] + offset for _, offset, bounds in glyphs)

    # Use the capital H as a common cap-height reference. Each icon then
    # shares one baseline and one typographic size; wide sequences are only
    # compressed horizontally so ch/gh/ng/tlh do not become tiny.
    reference = BoundsPen(glyph_set)
    glyph_set[cmap[ord("H")]].draw(reference)
    cap_height = reference.bounds[3] - reference.bounds[1]
    vertical_scale = (size - margin * 2) * 0.75 / cap_height
    horizontal_scale = min(vertical_scale, (size - margin * 2) / (max_x - min_x))
    tx = margin - min_x * horizontal_scale + (size - margin * 2 - (max_x - min_x) * horizontal_scale) / 2
    baseline = margin + reference.bounds[3] * vertical_scale

    chunks = []
    for glyph, offset, _ in glyphs:
        pen = SVGPathPen(glyph_set)
        transformed = TransformPen(pen, (horizontal_scale, 0, 0, -vertical_scale, tx + offset * horizontal_scale, baseline))
        glyph.draw(transformed)
        chunks.append(pen.getCommands())
    return " ".join(chunks)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("font", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    font = TTFont(args.font)
    cmap = font.getBestCmap()
    sequences = {
        "q": "q", "q_upper": "Q", "u": "u", "j": "j", "a": "a", "apostrophe": "'",
        "m": "m", "I": "I", "tlh": "tlh", "o": "o", "e": "e", "H": "H",
        "D": "D", "v": "v", "l": "l", "t": "t", "b": "b", "S": "S", "p": "p",
        "ch": "ch", "y": "y", "w": "w", "gh": "gh", "r": "r", "n": "n", "ng": "ng",
    }
    for name, text in sequences.items():
        missing = [char for char in text if ord(char) not in cmap]
        if missing:
            raise RuntimeError(f"Missing glyphs for {name}: {missing}")
        path = glyph_path(font, cmap, text)
        (args.output / f"glyph_{safe_name(name)}.xml").write_text(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
            '    android:width="32dp" android:height="32dp"\n'
            '    android:viewportWidth="100" android:viewportHeight="100">\n'
            f'    <path android:fillColor="#FFFFFFFF" android:pathData="{path}" />\n'
            '</vector>\n',
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
