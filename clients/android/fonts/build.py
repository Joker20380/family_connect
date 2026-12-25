"""Makes the two dot fonts of the app from the fonts of the website.

    pip install fonttools brotli
    python clients/android/fonts/build.py

They are the same letters, drawn for Tact VPN in site/fonts/source. Android reads TTF, not WOFF2, and has no word
spacing for a single text, so the space is made narrower here: 400 units instead of 600, like word-spacing -.2em on the site.
"""
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[3]
FONTS = {'fc-matrix': 'fc_matrix', 'fc-matrix-solid': 'fc_matrix_solid'}
SPACE = 400


def build(source, target):
    font = TTFont(ROOT / 'site/fonts' / f'{source}.woff2', recalcTimestamp=False)
    names = font.getBestCmap()
    for char in (0x20, 0xA0):
        font['hmtx'][names[char]] = (SPACE, 0)
    font['post'].isFixedPitch = 0
    font.flavor = None
    font.save(target)


if __name__ == '__main__':
    for source, target in FONTS.items():
        build(source, ROOT / 'clients/android/app/src/main/res/font' / f'{target}.ttf')
