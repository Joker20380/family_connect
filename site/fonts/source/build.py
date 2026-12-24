"""Builds fc-matrix.woff2 (separate dots) and fc-matrix-solid.woff2 (joined dots) from glyphs.py.

    pip install fonttools brotli skia-pathops
    python site/fonts/source/build.py
"""
from pathlib import Path

import pathops
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from glyphs import G

DOT = 100  # font units; a cell is 6 dots wide, the capitals are 7 dots high
ADVANCE = 6 * DOT
NOTDEF = (0, ['#####', '#...#', '#...#', '#...#', '#...#', '#...#', '#####'])


def draw(top, rows, gap):
    path = pathops.Path()
    pen = path.getPen()
    for r, row in enumerate(rows):
        upper = (7 - top - r) * DOT
        for c, mark in enumerate(row[:5]):
            if mark != '#':
                continue
            left, right = c * DOT + gap, (c + 1) * DOT - gap
            low, high = upper - DOT + gap, upper - gap
            pen.moveTo((left, low))
            for point in ((left, high), (right, high), (right, low)):
                pen.lineTo(point)
            pen.closePath()
    if gap == 0:
        path.simplify(fix_winding=True)
    glyph = TTGlyphPen(None)
    path.draw(glyph)
    return glyph.glyph()


def build(family, gap, out):
    names = {char: 'u%04X' % ord(char) for char in G}
    glyphs = {'.notdef': draw(*NOTDEF, gap)}
    glyphs.update({names[char]: draw(top, rows, gap) for char, (top, rows) in G.items()})
    font = FontBuilder(1000, isTTF=True)
    font.setupGlyphOrder(list(glyphs))
    font.setupCharacterMap({ord(char): name for char, name in names.items()})
    font.setupGlyf(glyphs)
    table = font.font['glyf']
    font.setupHorizontalMetrics({name: (ADVANCE, getattr(table[name], 'xMin', 0) if table[name].numberOfContours else 0) for name in glyphs})
    font.setupHorizontalHeader(ascent=950, descent=-250)
    font.setupNameTable({'familyName': family, 'styleName': 'Regular'})
    font.setupOS2(sTypoAscender=950, sTypoDescender=-250, sTypoLineGap=0, usWinAscent=950, usWinDescent=250, sCapHeight=700, sxHeight=500)
    font.setupPost(isFixedPitch=1)
    font.font.flavor = 'woff2'
    font.font.save(out)


if __name__ == '__main__':
    fonts = Path(__file__).resolve().parents[1]
    build('FC Matrix', 7, fonts / 'fc-matrix.woff2')
    build('FC Matrix Solid', 0, fonts / 'fc-matrix-solid.woff2')
