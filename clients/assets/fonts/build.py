"""Makes the letters of the applications for Windows, Linux, iPhone and Mac.

    pip install fonttools brotli
    npm pack @fontsource/roboto@5.3.1 && tar xzf fontsource-roboto-5.3.1.tgz
    python clients/assets/fonts/build.py package/files

Roboto is the same release as on the website (site/fonts), Latin and Cyrillic in one file for each weight. The dot letters are
those of Tact VPN, made for the Android application by clients/android/fonts/build.py; here they only get the names that
computers and iPhone ask for.
"""
import sys
import tempfile
from pathlib import Path

from fontTools.merge import Merger
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
WEIGHTS = {300: 'Light', 400: 'Regular', 500: 'Medium'}
DOTS = {'fc_matrix': ('FC Matrix', 'FCMatrix-Regular'), 'fc_matrix_solid': ('FC Matrix Solid', 'FCMatrixSolid-Regular')}
# The load of a server can be an estimate, «≈ 34%», and this sign is not in the Latin part.
SIGNS = [0x2248]


def names(font, given):
    table = font['name']
    table.names = []
    for number, value in sorted(given.items()):
        table.setName(value, number, 3, 1, 0x409)
        table.setName(value, number, 1, 0, 0)


def roboto(files, weight, name):
    parts = []
    with tempfile.TemporaryDirectory() as folder:
        for script in ('latin', 'cyrillic', 'math'):
            font = TTFont(files / f'roboto-{script}-{weight}-normal.woff2', recalcTimestamp=False)
            font.flavor = None
            if script == 'math':
                options = Options()
                options.layout_features = []
                only = Subsetter(options)
                only.populate(unicodes=SIGNS)
                only.subset(font)
            for table in ('fpgm', 'prep', 'cvt ', 'cvar', 'gasp', 'hdmx', 'LTSH', 'VDMX', 'DSIG', 'meta', 'STAT'):
                if table in font:
                    del font[table]
            parts.append(Path(folder) / f'{script}.ttf')
            font.save(parts[-1])
        merged = Merger().merge([str(part) for part in parts])
    family = 'Roboto' if name == 'Regular' else f'Roboto {name}'
    keep = {record.nameID: record.toUnicode() for record in merged['name'].names if record.nameID in (0, 5, 13, 14)}
    keep.update({1: family, 2: 'Regular', 3: f'Roboto-{name}, Tact VPN', 4: f'Roboto {name}', 6: f'Roboto-{name}'})
    if name != 'Regular':
        keep.update({16: 'Roboto', 17: name})
    names(merged, keep)
    merged['OS/2'].usWeightClass = weight
    merged['OS/2'].fsSelection = 0x40
    merged['head'].macStyle = 0
    merged.recalcTimestamp = False
    merged.save(HERE / f'Roboto-{name}.ttf')


if __name__ == '__main__':
    source = Path(sys.argv[1])
    for weight, name in WEIGHTS.items():
        roboto(source, weight, name)
    for made, (family, name) in DOTS.items():
        dots = TTFont(ROOT / 'clients/android/app/src/main/res/font' / f'{made}.ttf', recalcTimestamp=False)
        names(dots, {1: family, 2: 'Regular', 3: f'{name}, Tact VPN', 4: family, 6: name})
        dots.save(HERE / f'{name}.ttf')
