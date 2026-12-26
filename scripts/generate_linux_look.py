"""Pack the letters and the maps of the look into the one file of the Linux window.

The updater installs six files only, so the window cannot read letters from files of its own. Run this
again after a change in clients/assets/fonts or clients/assets/maps; tests/test_client_look_assets.py
compares both.
"""
import base64
from pathlib import Path
import re
import zlib

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'clients/assets'
LETTERS = ('Roboto-Regular.ttf', 'Roboto-Medium.ttf', 'Roboto-Light.ttf', 'FCMatrix-Regular.ttf', 'FCMatrixSolid-Regular.ttf')
MAPS = ('coast.bin', 'land-dots.bin')
BEGIN, END = '# ---------- packed by scripts/generate_linux_look.py ----------\n', '# ---------- end of the packed part ----------\n'


def pack(name, folder, files):
    lines = [f"    '{file}': '{base64.b64encode(zlib.compress((ASSETS / folder / file).read_bytes(), 9)).decode()}',\n" for file in files]
    return f'{name} = {{\n' + ''.join(lines) + '}\n'


def notice(name, file):
    words = (ASSETS / file).read_text(encoding='utf-8')
    assert "'''" not in words and '\\' not in words
    return f"{name} = '''{words}'''\n"


def packed():
    # Both licences ask for their text in every copy, and the window is one file.
    return ('# Roboto is distributed under this licence; the dotted letters belong to this project.\n' +
            notice('LETTERS_LICENSE', 'fonts/roboto-LICENSE.txt') + pack('LETTERS', 'fonts', LETTERS) +
            notice('MAPS_NOTICE', 'maps/NOTICE.txt') + pack('MAPS', 'maps', MAPS))


def main():
    path = ROOT / 'clients/desktop/app.py'
    text = path.read_text(encoding='utf-8')
    text, count = re.subn(re.escape(BEGIN) + '.*?' + re.escape(END), lambda _: BEGIN + packed() + END, text, flags=re.S)
    assert count == 1
    path.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
