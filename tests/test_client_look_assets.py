"""Letters and maps that the applications for computers share with the Android application and the website."""
import re
import struct
from pathlib import Path

import pytest

from scripts.client_ci_scope import platforms

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'clients/assets'
ANDROID = ROOT / 'clients/android/app/src/main/assets/maps'


def characters(path):
    """The characters a TrueType file has a glyph for (cmap formats 4 and 12)."""
    data = path.read_bytes()
    tables = {data[at:at + 4]: struct.unpack('>II', data[at + 8:at + 16]) for at in range(12, 12 + 16 * struct.unpack('>H', data[4:6])[0], 16)}
    start = tables[b'cmap'][0]
    found = set()
    for number in range(struct.unpack('>H', data[start + 2:start + 4])[0]):
        at = start + struct.unpack('>I', data[start + 8 + 8 * number:start + 12 + 8 * number])[0]
        kind = struct.unpack('>H', data[at:at + 2])[0]
        if kind == 12:
            for group in range(struct.unpack('>I', data[at + 12:at + 16])[0]):
                first, last, glyph = struct.unpack('>III', data[at + 16 + 12 * group:at + 28 + 12 * group])
                found.update(code for code in range(first, last + 1) if glyph + code - first)
        elif kind == 4:
            count = struct.unpack('>H', data[at + 6:at + 8])[0] // 2
            row = lambda place: struct.unpack(f'>{count}H', data[place:place + 2 * count])
            ends, starts, deltas = row(at + 14), row(at + 16 + 2 * count), row(at + 16 + 4 * count)
            offsets_at = at + 16 + 6 * count
            for one, (last, first, delta, offset) in enumerate(zip(ends, starts, deltas, row(offsets_at))):
                for code in range(first, last + 1):
                    if code == 0xFFFF:
                        continue
                    glyph = code
                    if offset:
                        place = offsets_at + 2 * one + offset + 2 * (code - first)
                        glyph = struct.unpack('>H', data[place:place + 2])[0]
                        if not glyph:
                            continue
                    if (glyph + delta) & 0xFFFF:
                        found.add(code)
    return {chr(code) for code in found}


def words(path):
    """All text between quotes in a C# file."""
    text = re.sub(r'^\s*///?.*$', '', path.read_text(encoding='utf-8'), flags=re.M)
    pieces = re.findall(r'(?<![\\\'])"((?:[^"\\\n]|\\.)*)"', text)
    return ''.join(re.sub(r'\\u([0-9a-fA-F]{4})', lambda one: chr(int(one[1], 16)), piece) for piece in pieces)


def test_the_maps_are_those_of_android():
    for name in ('coast.bin', 'land-dots.bin'):
        assert (ASSETS / 'maps' / name).read_bytes() == (ANDROID / name).read_bytes(), name
    assert (ASSETS / 'maps/NOTICE.txt').read_text(encoding='utf-8') == (ANDROID / 'NOTICE.txt').read_text(encoding='utf-8')


def test_shared_letters_and_maps_are_checked_on_computers():
    for path in ('clients/assets/maps/coast.bin', 'clients/assets/fonts/Roboto-Regular.ttf'):
        assert platforms([path]) == {'android': False, 'windows': True, 'linux': True}


def test_the_license_of_roboto_lies_beside_it():
    assert (ASSETS / 'fonts/roboto-LICENSE.txt').read_bytes() == (ROOT / 'site/fonts/roboto-LICENSE.txt').read_bytes()


@pytest.mark.parametrize('name', ['Roboto-Light', 'Roboto-Regular', 'Roboto-Medium'])
def test_every_letter_of_the_windows_application_has_its_glyph(name):
    used = set().union(*(words(path) for path in (ROOT / 'clients/windows').glob('*.cs') if path.name != 'MainForm.Checks.cs'))
    used = {one for one in used if one.isprintable() or one == '\u00a0'}
    assert set('яёZ«…≈') <= used, 'the texts were not read'
    assert not used - characters(ASSETS / 'fonts' / f'{name}.ttf')


@pytest.mark.parametrize('name', ['FCMatrix-Regular', 'FCMatrixSolid-Regular'])
def test_the_dot_letters_are_whole(name):
    capitals = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    assert not set(capitals + 'act …/') - characters(ASSETS / 'fonts' / f'{name}.ttf')
